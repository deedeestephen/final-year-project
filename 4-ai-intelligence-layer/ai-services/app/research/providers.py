"""The research models behind the ModelProvider interface (ADR-015).

Each provider says why it cannot run (missing inputs or files) instead of guessing,
and every result carries plain notes for the report: which inputs were missing, how a
score was formed, and where it stands against the cut-off from cross-validation.
"""

import math
import threading
from typing import Any, cast

from app.contract import (
    Architecture,
    Explanation,
    ExplanationArtifact,
    InferenceInputs,
    InferenceRequest,
    ModelInfo,
)
from app.providers.base import InferenceContext, ModuleOutput, ModuleSkippedError
from app.research import catalog
from app.research.clinical import LABELS as CLINICAL_LABELS
from app.research.clinical import ClinicalAnn, Preprocessing, clinical_values
from app.research.fusion import (
    MRI_FEATURES,
    THRESHOLD_FULL,
    THRESHOLD_NO_MRI,
    Fusion,
)
from app.research.mri import SEQUENCES, ExamError, PreparedExam
from app.research.runtime import is_installed, keras_model, verified_path

NOT_USED_INPUTS = (
    "DRE, free PSA, biopsy history, family history and symptoms are not used: "
    "they are not in the PI-CAI data the model learnt from."
)
SEQUENCE_NAMES = {"T2W": "T2W", "ADC": "ADC", "DWI_HBV": "high b-value DWI"}


def _info(module: str, architecture: Architecture) -> ModelInfo:
    return ModelInfo(
        name=module,
        architecture=architecture,
        version=catalog.VERSIONS[module],
        provenance="RESEARCH_MODEL",
        # Accuracy figures are stored in the backend from the evaluation files, never sent here.
        evaluation=None,
    )


class ResearchModels:
    """The loaded models, each loaded on first use and kept."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: dict[str, Any] = {}

    def _get(self, key: str, load: Any) -> Any:
        with self._lock:
            if key not in self._cache:
                self._cache[key] = load()
            return self._cache[key]

    def gland(self) -> Any:
        return self._get("gland", lambda: keras_model(catalog.GLAND_MODEL))

    def lesion(self) -> list[Any]:
        return cast(
            list[Any], self._get("lesion", lambda: [keras_model(n) for n in catalog.LESION_MODELS])
        )

    def resnet(self) -> list[Any]:
        return cast(
            list[Any], self._get("resnet", lambda: [keras_model(n) for n in catalog.RESNET_MODELS])
        )

    def ann(self) -> ClinicalAnn:
        return self._get(  # type: ignore[no-any-return]
            "ann",
            lambda: ClinicalAnn(
                keras_model(catalog.ANN_MODEL),
                Preprocessing.load(verified_path(catalog.ANN_PREPROCESSING)),
            ),
        )

    def has_ann_nomri(self) -> bool:
        return is_installed(catalog.ANN_NOMRI_MODEL, catalog.ANN_NOMRI_PREPROCESSING) and (
            catalog.ANN_NOMRI_MODEL in catalog.INSTALLED
        )

    def ann_nomri(self) -> ClinicalAnn:
        return self._get(  # type: ignore[no-any-return]
            "ann_nomri",
            lambda: ClinicalAnn(
                keras_model(catalog.ANN_NOMRI_MODEL),
                Preprocessing.load(verified_path(catalog.ANN_NOMRI_PREPROCESSING)),
            ),
        )

    def fusion(self) -> Fusion:
        return self._get(  # type: ignore[no-any-return]
            "fusion", lambda: Fusion(verified_path(catalog.FUSION_MODEL))
        )


# --- MRI ----------------------------------------------------------------------------


def _mri_keys(inputs: InferenceInputs) -> dict[str, str]:
    """Storage key of the volume for each sequence (the last one sent wins)."""
    keys: dict[str, str] = {}
    for item in inputs.imaging:
        if item.modality == "MRI" and item.sequence is not None:
            keys[item.sequence] = item.storageKey
    return keys


def _missing_sequences(inputs: InferenceInputs) -> str | None:
    keys = _mri_keys(inputs)
    missing = [SEQUENCE_NAMES[s] for s in SEQUENCES if s not in keys]
    if not missing:
        return None
    return (
        "Needs a whole MRI exam as three volume files: T2W, ADC and high b-value DWI "
        f"(missing: {', '.join(missing)})"
    )


def prepared_exam(
    request: InferenceRequest, context: InferenceContext, models: ResearchModels
) -> PreparedExam:
    """The MRI exam prepared once per analysis and shared by Models 1 and 2."""
    from app.research.mri import gland_mask, prepare, read_volume, standardised_volume

    if "exam" in context.shared:
        cached = context.shared["exam"]
        if isinstance(cached, ExamError):
            raise ModuleSkippedError(str(cached))
        return cached  # type: ignore[no-any-return]
    try:
        keys = _mri_keys(request.inputs)
        data = {}
        for sequence in SEQUENCES:
            if keys[sequence] not in context.files:
                raise ExamError(
                    f"The {SEQUENCE_NAMES[sequence]} file was not sent with the request"
                )
            data[sequence] = read_volume(context.files[keys[sequence]])
        volume = standardised_volume(data["T2W"], data["ADC"], data["DWI_HBV"])
        exam = prepare(volume, gland_mask(volume[..., 0], models.gland()))
    except ExamError as err:
        context.shared["exam"] = err
        raise ModuleSkippedError(str(err)) from err
    context.shared["exam"] = exam
    return exam


class ResearchUNetSegmentation:
    module = "unet_segmentation"
    info = _info(module, "UNET")

    def __init__(self, models: ResearchModels) -> None:
        self._models = models

    def unavailable_reason(self, inputs: InferenceInputs) -> str | None:
        return _missing_sequences(inputs)

    def run(
        self,
        request: InferenceRequest,
        upstream: dict[str, ModuleOutput],
        context: InferenceContext,
    ) -> ModuleOutput:
        from app.research.mri import lesion_scores

        exam = prepared_exam(request, context, self._models)
        maxprob, ml, _ = lesion_scores(exam, self._models.lesion())
        slices = int(exam.x.shape[0])
        return ModuleOutput(
            values={
                "unet_lesion_maxprob": round(maxprob, 4),
                "unet_lesion_ml": round(ml, 4),
                "gland_ml": round(exam.gland_ml, 1),
                "slices": float(slices),
            },
            notes=(
                f"Prostate outlined on {slices} slices: about {exam.gland_ml:.0f} mL.",
                f"Lesion outline (average of 5 fold models): highest probability {maxprob:.2f}; "
                f"{ml:.2f} mL above 0.5.",
            ),
        )


class ResearchResNet50Imaging:
    module = "resnet50_imaging"
    info = _info(module, "RESNET50")

    def __init__(self, models: ResearchModels) -> None:
        self._models = models

    def unavailable_reason(self, inputs: InferenceInputs) -> str | None:
        return _missing_sequences(inputs)

    def run(
        self,
        request: InferenceRequest,
        upstream: dict[str, ModuleOutput],
        context: InferenceContext,
    ) -> ModuleOutput:
        from app.research.mri import image_scores

        exam = prepared_exam(request, context, self._models)
        img_prob, top_slice = image_scores(exam, self._models.resnet())
        context.shared["top_slice"] = top_slice
        return ModuleOutput(
            probability=round(img_prob, 4),
            values={"img_prob": round(img_prob, 4)},
            notes=(
                "Each fold model scores every slice; the exam score is the mean of its three "
                "most suspicious slices, averaged over the 5 fold models.",
            ),
        )

    def explain(self, context: InferenceContext) -> Explanation:
        """Grad-CAM on the most suspicious slice, averaged over the fold models."""
        from app.research.gradcam import gradcam_png_base64

        exam, top = context.shared.get("exam"), context.shared.get("top_slice")
        if not isinstance(exam, PreparedExam) or not isinstance(top, int):
            return Explanation(kind="GRADCAM", module=self.module, unavailableReason="Not computed")
        try:
            data = gradcam_png_base64(self._models.resnet(), exam.x[top])
        except (RuntimeError, ValueError):
            return Explanation(
                kind="GRADCAM",
                module=self.module,
                unavailableReason="The heatmap could not be computed for this exam.",
            )
        return Explanation(
            kind="GRADCAM",
            module=self.module,
            artifact=ExplanationArtifact(contentType="image/png", dataBase64=data),
        )


# --- clinical -----------------------------------------------------------------------


class ResearchAnnClinical:
    module = "ann_clinical"
    info = _info(module, "ANN")

    def __init__(self, models: ResearchModels) -> None:
        self._models = models

    def unavailable_reason(self, inputs: InferenceInputs) -> str | None:
        clinical = inputs.clinical
        if clinical is None or clinical.ageYears is None or clinical.psaNgMl is None:
            return "Needs the patient's age and a PSA value"
        if clinical.piradsScore is None and not self._models.has_ann_nomri():
            return (
                "Needs a PI-RADS score: the version of the ANN for patients without MRI "
                "is not installed yet"
            )
        return None

    def run(
        self,
        request: InferenceRequest,
        upstream: dict[str, ModuleOutput],
        context: InferenceContext,
    ) -> ModuleOutput:
        clinical = request.inputs.clinical
        if clinical is None:  # unavailable_reason already refuses this
            raise ModuleSkippedError("Needs the patient's age and a PSA value")
        values = clinical_values(clinical)
        context.shared["clinical_values"] = values
        out: dict[str, float] = {}
        notes: list[str] = []
        used: ClinicalAnn | None = None
        if clinical.piradsScore is not None:
            used = self._models.ann()
            out["ann_prob"] = round(used.probability(values), 4)
        if self._models.has_ann_nomri():
            nomri = self._models.ann_nomri()
            out["ann_prob_nomri"] = round(nomri.probability(values), 4)
            if used is None:
                used = nomri
                notes.append("No PI-RADS score, so the version without MRI was used.")
        if used is None:  # unavailable_reason already refuses this
            raise ModuleSkippedError("Needs a PI-RADS score")
        context.shared["ann_used"] = used
        prep = used.preprocessing
        for feature in prep.filled(values):
            median = prep.medians[prep.features.index(feature)]
            shown = math.expm1(median) if feature.startswith("log_") else median
            notes.append(
                f"{CLINICAL_LABELS[feature]} was missing or outside the trained range, so the "
                f"training median was used ({shown:.3g})."
            )
        notes.append(NOT_USED_INPUTS)
        probability = out.get("ann_prob", out.get("ann_prob_nomri"))
        return ModuleOutput(probability=probability, values=out, notes=tuple(notes))

    def explain(self, context: InferenceContext) -> Explanation:
        used = context.shared.get("ann_used")
        values = context.shared.get("clinical_values")
        if not isinstance(used, ClinicalAnn) or values is None:
            return Explanation(kind="SHAP", module=self.module, unavailableReason="Not computed")
        return Explanation(kind="SHAP", module=self.module, values=used.shapley(values))


# --- fusion -------------------------------------------------------------------------


class ResearchXgboostFusion:
    module = "xgboost_fusion"
    info = _info(module, "XGBOOST_FUSION")

    def __init__(self, models: ResearchModels) -> None:
        self._models = models

    def unavailable_reason(self, inputs: InferenceInputs) -> str | None:
        return None  # decided while running, from what the other modules produced

    def run(
        self,
        request: InferenceRequest,
        upstream: dict[str, ModuleOutput],
        context: InferenceContext,
    ) -> ModuleOutput:
        ann = upstream.get("ann_clinical")
        if ann is None or "ann_prob_nomri" not in ann.values:
            raise ModuleSkippedError(
                "Needs the clinical ANN without MRI, which is not installed yet"
                if not self._models.has_ann_nomri()
                else "Needs the clinical ANN's result"
            )
        clinical: dict[str, float] = context.shared["clinical_values"]
        features: dict[str, float] = {
            "patient_age": clinical["patient_age"],
            "log_psa": clinical["log_psa"],
            "log_psad": clinical["log_psad"],
            "prostate_volume": clinical["prostate_volume"],
            "ann_prob_nomri": ann.values["ann_prob_nomri"],
        }
        unet, resnet = upstream.get("unet_segmentation"), upstream.get("resnet50_imaging")
        mri = {
            "ann_prob": ann.values.get("ann_prob", math.nan),
            "img_prob": resnet.values["img_prob"] if resnet else math.nan,
            "unet_lesion_maxprob": unet.values["unet_lesion_maxprob"] if unet else math.nan,
            "unet_lesion_ml": unet.values["unet_lesion_ml"] if unet else math.nan,
        }
        with_mri = not any(math.isnan(mri[f]) for f in MRI_FEATURES)
        notes: list[str] = []
        if with_mri:
            features.update(mri)
        elif unet or resnet:
            notes.append(
                "The MRI models ran, but the fusion model learnt to use them only together "
                "with a PI-RADS score, so this result uses the clinical values only."
            )
        context.shared["fusion_features"] = features
        probability = self._models.fusion().probability(features)
        threshold = THRESHOLD_FULL if with_mri else THRESHOLD_NO_MRI
        side = "above" if probability >= threshold else "below"
        notes.append(
            f"{'With' if with_mri else 'Without'} MRI. In cross-validation the cut-off "
            f"{threshold:.2f} caught 92% of cancers; this result is {side} it."
        )
        return ModuleOutput(
            probability=round(probability, 4),
            values={
                "fusion_prob": round(probability, 4),
                "with_mri": 1.0 if with_mri else 0.0,
                "threshold_92_sensitivity": round(threshold, 4),
            },
            notes=tuple(notes),
        )

    def explain(self, context: InferenceContext) -> Explanation:
        features = context.shared.get("fusion_features")
        if features is None:
            return Explanation(kind="SHAP", module=self.module, unavailableReason="Not computed")
        return Explanation(
            kind="SHAP", module=self.module, values=self._models.fusion().contributions(features)
        )


#: Why slides are not analysed yet, although Model 4 is trained and installed.
HISTOPATHOLOGY_NOT_CONNECTED = (
    "Model 4 (histopathology) is installed but not connected yet: slides are not sent to the "
    "AI until their label images can be removed, and the slide preparation (tiles and stain "
    "normalisation) needs the Model 4 notebook"
)


class UnavailableHistopathology:
    """Model 4 is trained, but slides are not analysed yet (and never sent)."""

    module = "patch_cnn_mil_histopathology"
    info = ModelInfo(
        name=module,
        architecture="PATCH_CNN_MIL",
        version="not-connected",
        provenance="RESEARCH_MODEL",
        evaluation=None,
    )

    def unavailable_reason(self, inputs: InferenceInputs) -> str | None:
        return HISTOPATHOLOGY_NOT_CONNECTED

    def run(
        self,
        request: InferenceRequest,
        upstream: dict[str, ModuleOutput],
        context: InferenceContext,
    ) -> ModuleOutput:
        raise ModuleSkippedError(HISTOPATHOLOGY_NOT_CONNECTED)


CORE_FILES = (
    catalog.GLAND_MODEL,
    *catalog.LESION_MODELS,
    *catalog.RESNET_MODELS,
    catalog.ANN_MODEL,
    catalog.ANN_PREPROCESSING,
    catalog.FUSION_MODEL,
)


def research_installed() -> bool:
    return is_installed(*CORE_FILES)
