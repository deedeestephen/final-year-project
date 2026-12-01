"""The Model Router (proposal §3.3.3): runs every module the inputs allow,
records why the others were skipped, and fuses the module probabilities."""

import os
from collections.abc import Mapping, Sequence
from pathlib import Path

from app.contract import (
    MOCK_DISCLAIMER,
    RESEARCH_DISCLAIMER,
    Explanation,
    InferenceOutputs,
    InferenceRequest,
    InferenceResult,
    ModelInfo,
    ModuleResult,
    SkippedModule,
)
from app.explain.base import KIND_FOR_MODULE, ComputedExplainer, Explainer, UnavailableExplainer
from app.providers.base import InferenceContext, ModelProvider, ModuleOutput, ModuleSkippedError
from app.providers.mock import MockXgboostFusion, mock_modules


class InsufficientInputsError(Exception):
    """No module could run on the inputs (HTTP 422)."""

    def __init__(self, skipped: list[SkippedModule]) -> None:
        super().__init__("No module could run on these inputs")
        self.skipped = skipped


class ModelRouter:
    def __init__(
        self,
        modules: Sequence[ModelProvider],
        fusion: ModelProvider,
        explainers: dict[str, Explainer] | None = None,
    ) -> None:
        self._modules = list(modules)
        self._fusion = fusion
        self._explainers = explainers or {}

    @property
    def mode(self) -> str:
        """research-model when every listed model is a research model, else development-mock."""
        real = all(m.provenance == "RESEARCH_MODEL" for m in self.models())
        return "research-model" if real else "development-mock"

    def models(self) -> list[ModelInfo]:
        # A module that cannot run yet ("not-connected") is not a model version.
        return [m.info for m in [*self._modules, self._fusion] if m.info.version != "not-connected"]

    def infer(
        self, request: InferenceRequest, files: Mapping[str, Path] | None = None
    ) -> InferenceResult:
        context = InferenceContext(files=files or {})
        used: list[ModelProvider] = []
        skipped: list[SkippedModule] = []
        outputs: dict[str, ModuleOutput] = {}

        for module in self._modules:
            reason = module.unavailable_reason(request.inputs)
            if reason:
                skipped.append(SkippedModule(module=module.module, reason=reason))
                continue
            try:
                outputs[module.module] = module.run(request, dict(outputs), context)
            except ModuleSkippedError as err:
                skipped.append(SkippedModule(module=module.module, reason=str(err)))
                continue
            used.append(module)

        if not used:
            raise InsufficientInputsError(skipped)

        probability: float | None = None
        interval: tuple[float, float] | None = None
        if any(o.probability is not None for o in outputs.values()):
            try:
                fused = self._fusion.run(request, dict(outputs), context)
            except ModuleSkippedError as err:
                skipped.append(SkippedModule(module=self._fusion.module, reason=str(err)))
            else:
                outputs[self._fusion.module] = fused
                used.append(self._fusion)
                probability = fused.probability
                # The development mock shows a fixed band; a research model gives an
                # interval only if it computes one, and none of the trained ones does.
                if probability is not None and self._fusion.info.provenance == "MOCK":
                    interval = (
                        max(0.0, round(probability - 0.1, 2)),
                        min(1.0, round(probability + 0.1, 2)),
                    )
        else:
            skipped.append(
                SkippedModule(
                    module=self._fusion.module,
                    reason="No module produced a probability to combine",
                )
            )

        gleason = next(
            (o.gleason_grade_group for o in outputs.values() if o.gleason_grade_group is not None),
            None,
        )
        mask = next(
            (o.segmentation_mask_key for o in outputs.values() if o.segmentation_mask_key),
            None,
        )
        explanations: list[Explanation] = []
        for module in used:
            explainer = self._explainers.get(module.module)
            if explainer is not None:
                output = outputs.get(module.module) or ModuleOutput(probability=probability)
                explanations.append(explainer.explain(module.module, request, output, context))

        # One mock module is enough to make the whole result a mock.
        is_mock = any(m.info.provenance == "MOCK" for m in used)

        return InferenceResult(
            jobId=request.jobId,
            provenance="MOCK" if is_mock else "RESEARCH_MODEL",
            disclaimer=MOCK_DISCLAIMER if is_mock else RESEARCH_DISCLAIMER,
            modelVersions={m.module: m.info.version for m in used},
            outputs=InferenceOutputs(
                pcaProbability=probability,
                probabilityInterval=interval,
                gleasonGradeGroup=gleason,
                segmentationMaskKey=mask,
                modulesUsed=[m.module for m in used],
                modulesSkipped=skipped,
                moduleResults=[
                    ModuleResult(
                        module=m.module,
                        probability=outputs[m.module].probability,
                        values=dict(outputs[m.module].values),
                        notes=list(outputs[m.module].notes),
                    )
                    for m in used
                    if m.module in outputs
                ],
            ),
            explanations=explanations,
        )


def mock_router() -> ModelRouter:
    """Development: every module is a labelled mock, and a mock module never gets an
    invented explanation."""
    explainers: dict[str, Explainer] = {
        module: UnavailableExplainer(kind) for module, kind in KIND_FOR_MODULE.items()
    }
    return ModelRouter(mock_modules(), MockXgboostFusion(), explainers)


def research_router() -> ModelRouter:
    """The owner's trained models (ADR-015). Model 4 (histopathology) was not trained."""
    from app.research.providers import (
        ResearchAnnClinical,
        ResearchHistopathology,
        ResearchModels,
        ResearchResNet50Imaging,
        ResearchUNetSegmentation,
        ResearchXgboostFusion,
        UnavailableHistopathology,
    )

    models = ResearchModels()
    resnet = ResearchResNet50Imaging(models)
    ann, fusion = ResearchAnnClinical(models), ResearchXgboostFusion(models)
    explainers: dict[str, Explainer] = {
        "resnet50_imaging": ComputedExplainer("GRADCAM", resnet.explain),
        "ann_clinical": ComputedExplainer("SHAP", ann.explain),
        "xgboost_fusion": ComputedExplainer("SHAP", fusion.explain),
        # The owner's best Model 4 (E2) averages its tiles: there are no attention weights.
        "patch_cnn_mil_histopathology": UnavailableExplainer(
            "MIL_ATTENTION",
            "This model gives all 16 tiles the same weight (mean pooling, the best of the "
            "notebook's experiments), so it has no attention weights to show.",
        ),
    }
    return ModelRouter(
        [
            ResearchUNetSegmentation(models),
            resnet,
            ann,
            ResearchHistopathology(models) if models.has_mil() else UnavailableHistopathology(),
        ],
        fusion,
        explainers,
    )


def default_router() -> ModelRouter:
    """AI_MODELS=research uses the trained models (and fails if they are missing),
    mock uses the labelled mocks, and auto (the default) uses the trained models when
    they are installed."""
    choice = os.environ.get("AI_MODELS", "auto").strip().lower()
    if choice == "mock":
        return mock_router()
    from app.research.providers import research_installed

    if choice == "research" or research_installed():
        if not research_installed():
            raise RuntimeError("AI_MODELS=research, but the research models are not installed")
        return research_router()
    return mock_router()
