"""The research models' code (ADR-015), tested with small stand-in models so it runs
anywhere in seconds. The tests at the end use the owner's installed models and skip
when they are not installed."""

import json
import math
import os
import pickle
import uuid
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.contract import ClinicalInputs, ImagingInput, InferenceInputs, InferenceRequest
from app.research import catalog
from app.research.clinical import ClinicalAnn, Preprocessing, clinical_values

TOKEN = "test-service-token-0123456789"  # noqa: S105 - test-only value
AUTH = {"Authorization": f"Bearer {TOKEN}"}
FEATURES5 = ("patient_age", "log_psa", "log_psad", "prostate_volume", "pirads_max")


class LinearModel:
    """Stands in for a Keras model: predict() returns a fixed linear function."""

    def __init__(self, weights: list[float], bias: float = 0.0) -> None:
        self.w, self.b = np.array(weights, np.float32), bias

    def predict(self, batch: Any, batch_size: int = 8, verbose: int = 0) -> np.ndarray:
        return (np.asarray(batch) @ self.w + self.b)[:, None]


def prep5() -> Preprocessing:
    return Preprocessing(
        FEATURES5,
        medians=(66.0, 2.24, 0.13, 57.0, 3.0),
        means=(65.0, 2.3, 0.18, 65.0, 3.2),
        scales=(7.0, 0.6, 0.17, 36.0, 1.4),
    )


# --- Model 3: cleaning, preprocessing, Shapley values --------------------------------


def test_the_notebooks_cleaning_rules_are_applied() -> None:
    v = clinical_values(
        ClinicalInputs(ageYears=70, psaNgMl=8.0, prostateVolumeMl=40.0, piradsScore=4)
    )
    assert v["log_psa"] == pytest.approx(math.log1p(8.0))
    assert v["log_psad"] == pytest.approx(math.log1p(0.2))
    assert v["prostate_volume"] == 40.0 and v["pirads_max"] == 4.0
    # PSA outside 0.01-1000 and volume outside 8-400 count as missing, as in training.
    odd = clinical_values(ClinicalInputs(ageYears=70, psaNgMl=2000.0, prostateVolumeMl=5.0))
    assert all(math.isnan(odd[k]) for k in ("log_psa", "log_psad", "prostate_volume"))
    assert math.isnan(odd["pirads_max"])


def test_missing_inputs_get_the_training_median_before_scaling() -> None:
    prep = prep5()
    values = {**dict(zip(FEATURES5, (70.0, 2.0, 0.1, math.nan, 4.0), strict=True))}
    raw = prep.raw(values)
    assert raw[3] == 57.0
    assert prep.filled(values) == ["prostate_volume"]
    assert prep.scale(raw)[0] == pytest.approx((70 - 65) / 7)


def test_shapley_values_add_up_to_the_prediction() -> None:
    prep = prep5()
    model = LinearModel([0.1, 0.2, -0.3, 0.05, 0.4], bias=0.5)
    ann = ClinicalAnn(model, prep)
    values = dict(zip(FEATURES5, (75.0, 2.8, 0.3, 40.0, 5.0), strict=True))
    shap = ann.shapley(values)
    baseline = ann.probability(dict(zip(FEATURES5, prep.medians, strict=True)))
    assert sum(shap.values()) + baseline == pytest.approx(ann.probability(values), abs=1e-3)
    # For a linear model each value is weight x (scaled input - scaled median).
    expected = 0.4 * ((5.0 - 3.2) / 1.4 - (3.0 - 3.2) / 1.4)
    assert shap["PI-RADS"] == pytest.approx(expected, abs=1e-3)


# --- installing: conversions and the pickle allow-list -------------------------------


def test_only_the_mixed_precision_policies_change(tmp_path: Path) -> None:
    from app.research.install import keras_float32

    config = {
        "class_name": "Functional",
        "config": {
            "layers": [
                {
                    "class_name": "Dense",
                    "config": {
                        "dtype": {"class_name": "DTypePolicy", "config": {"name": "mixed_float16"}}
                    },
                },
                {
                    "class_name": "Dense",
                    "config": {
                        "dtype": {"class_name": "DTypePolicy", "config": {"name": "float32"}}
                    },
                },
            ]
        },
    }
    original = tmp_path / "m.keras"
    with zipfile.ZipFile(original, "w") as zf:
        zf.writestr("config.json", json.dumps(config))
        zf.writestr("model.weights.h5", b"\x00weights\x01")
    first, second = tmp_path / "a.keras", tmp_path / "b.keras"
    keras_float32(original, first)
    keras_float32(original, second)
    assert first.read_bytes() == second.read_bytes()  # the same bytes every time
    with zipfile.ZipFile(first) as zf:
        assert zf.read("model.weights.h5") == b"\x00weights\x01"
        assert "mixed_float16" not in zf.read("config.json").decode()


class _RunsCode:
    def __reduce__(self) -> tuple[Any, tuple[str]]:
        return (os.system, ("echo this-must-never-run",))


def test_a_pickle_with_any_other_class_is_refused_without_running() -> None:
    pytest.importorskip("joblib")
    from app.research.install import InstallError, load_preprocessing_pickle

    with pytest.raises(InstallError, match="system"):
        load_preprocessing_pickle(pickle.dumps(_RunsCode()))


def test_a_source_file_with_another_sum_is_refused(tmp_path: Path) -> None:
    from app.research.install import InstallError, read_verified

    (tmp_path / "loose.bin").write_bytes(b"not the pinned file")
    source = catalog.Source("", "loose.bin", "0" * 64)
    with pytest.raises(InstallError, match="not the file"):
        read_verified(tmp_path, source, tmp_path / "out.bin")
    assert not (tmp_path / "out.bin").exists()


# --- MRI: reading volumes safely, and the exam geometry ------------------------------


def test_volume_types_are_recognised_from_their_bytes() -> None:
    from app.research.mri import ExamError, volume_suffix

    assert volume_suffix(b"ObjectType = Image\nNDims = 3\n") == ".mha"
    assert volume_suffix(b"\x1f\x8b\x08\x00rest") == ".nii.gz"
    assert volume_suffix(b"\x00" * 344 + b"n+1\x00" + b"\x00" * 8) == ".nii"
    with pytest.raises(ExamError):
        volume_suffix(b"DICM or anything else")


def test_an_mha_that_points_at_another_file_is_refused() -> None:
    pytest.importorskip("SimpleITK")
    from app.research.mri import ExamError, read_volume

    header = b"ObjectType = Image\nNDims = 3\nDimSize = 2 2 2\nElementType = MET_SHORT\n"
    with pytest.raises(ExamError, match="self-contained"):
        read_volume(header + b"ElementDataFile = C:\\Windows\\win.ini\n")


def write_volume(path: Path, array: np.ndarray, spacing: tuple[float, float, float]) -> bytes:
    import SimpleITK as sitk

    image = sitk.GetImageFromArray(array)
    image.SetSpacing(spacing)
    sitk.WriteImage(image, str(path))
    return path.read_bytes()


def test_a_synthetic_volume_is_read_and_resampled(tmp_path: Path) -> None:
    pytest.importorskip("SimpleITK")
    from app.research.mri import read_volume, standardised_volume

    data = write_volume(tmp_path / "t2.mha", np.ones((10, 64, 64), np.int16), (1.0, 1.0, 3.0))
    image = read_volume(data)
    volume = standardised_volume(image, image, image)
    # 64 x 64 at 1 mm becomes 128 x 128 at 0.5 mm; 10 slices of 3 mm stay 10.
    assert volume.shape == (10, 128, 128, 3)


class MaskModel:
    """Stands in for the prostate U-Net: a fixed probability map per slice."""

    def __init__(self, mask: np.ndarray) -> None:
        self.mask = mask

    def predict(self, batch: Any, batch_size: int = 8, verbose: int = 0) -> np.ndarray:
        return np.repeat(self.mask[None, ..., None], len(batch), 0).astype(np.float32)


def test_the_prostate_outline_lands_where_the_model_drew_it() -> None:
    pytest.importorskip("scipy")
    from app.research.mri import GLAND_SIZE, gland_mask

    a = np.zeros((3, 300, 400), np.float32)
    square = np.zeros((GLAND_SIZE, GLAND_SIZE), np.float32)
    square[100:140, 120:150] = 1.0  # inside the 256 x 256 middle square
    mask = gland_mask(a, MaskModel(square))
    cy, cx = 150 - GLAND_SIZE // 2, 200 - GLAND_SIZE // 2
    assert mask.sum() == 3 * 40 * 30
    assert mask[:, cy + 100 : cy + 140, cx + 120 : cx + 150].all()


def test_the_exam_keeps_the_prostate_slices_plus_one_either_side() -> None:
    from app.research.mri import CROP, ExamError, prepare

    volume = np.random.default_rng(0).normal(size=(12, 300, 300, 3)).astype(np.float32)
    gland = np.zeros((12, 300, 300), bool)
    gland[4:7, 140:160, 150:170] = True
    exam = prepare(volume, gland)
    assert exam.x.shape == (5, CROP, CROP, 3)  # slices 3 to 7
    assert exam.gland.sum() == gland.sum()
    assert exam.gland_ml == pytest.approx(gland.sum() * 0.00075)
    with pytest.raises(ExamError, match="prostate could not be found"):
        prepare(volume, np.zeros_like(gland))


def test_the_scores_follow_the_notebooks() -> None:
    from app.research.mri import PreparedExam, image_scores, lesion_scores

    exam = PreparedExam(
        x=np.zeros((4, 192, 192, 3), np.float32),
        gland=np.ones((4, 192, 192), np.uint8),
        gland_ml=10.0,
    )

    class SliceScores:
        def __init__(self, scores: list[float]) -> None:
            self.scores = np.array(scores, np.float32)[:, None]

        def predict(self, batch: Any, batch_size: int = 8, verbose: int = 0) -> np.ndarray:
            return self.scores

    # Exam score per fold = mean of its 3 highest slices; then the mean over folds.
    img, top = image_scores(exam, [SliceScores([0.1, 0.9, 0.5, 0.7]), SliceScores([0.2] * 4)])
    assert img == pytest.approx(((0.9 + 0.7 + 0.5) / 3 + 0.2) / 2)
    assert top == 1
    lesion = np.zeros((192, 192), np.float32)
    lesion[:10, :10] = 0.8
    maxprob, ml, _ = lesion_scores(exam, [MaskModel(lesion), MaskModel(lesion * 0.5)])
    assert maxprob == pytest.approx(0.6)
    assert ml == pytest.approx(4 * 100 * 0.00075)  # 0.6 > 0.5 on 100 pixels x 4 slices


# --- the router with stand-in research models -----------------------------------------


class FakeFusion:
    def __init__(self, cutoffs_fit: bool = True) -> None:
        self.cutoffs_fit = cutoffs_fit

    def probability(self, values: dict[str, float]) -> float:
        return 0.75 if not math.isnan(values.get("img_prob", math.nan)) else 0.40

    def contributions(self, values: dict[str, float]) -> dict[str, float]:
        return {"Age": 0.1}


def fake_models(nomri: bool = True, prostate: bool = True, cutoffs_fit: bool = True) -> Any:
    from app.research.providers import ResearchModels

    lesion = np.zeros((256, 256), np.float32)
    lesion[100:150, 100:150] = 0.9 if prostate else 0.0

    class Fakes(ResearchModels):
        def gland(self) -> Any:
            return MaskModel(lesion)

        def lesion(self) -> list[Any]:
            return [MaskModel(lesion[:192, :192])]

        def resnet(self) -> list[Any]:
            return [LinearModel([0.0, 0.0, 0.0], bias=0.6)]

        def ann(self) -> ClinicalAnn:
            return ClinicalAnn(LinearModel([0.0] * 5, bias=0.7), prep5())

        def has_ann_nomri(self) -> bool:
            return nomri

        def ann_nomri(self) -> ClinicalAnn:
            prep = prep5()
            four = Preprocessing(
                prep.features[:4], prep.medians[:4], prep.means[:4], prep.scales[:4]
            )
            return ClinicalAnn(LinearModel([0.0] * 4, bias=0.3), four)

        def fusion(self) -> Any:
            return FakeFusion(cutoffs_fit)

    return Fakes()


def research_router(models: Any) -> Any:
    from app.explain.base import ComputedExplainer
    from app.research.providers import (
        ResearchAnnClinical,
        ResearchResNet50Imaging,
        ResearchUNetSegmentation,
        ResearchXgboostFusion,
        UnavailableHistopathology,
    )
    from app.router import ModelRouter

    ann, fusion = ResearchAnnClinical(models), ResearchXgboostFusion(models)
    return ModelRouter(
        [
            ResearchUNetSegmentation(models),
            ResearchResNet50Imaging(models),
            ann,
            UnavailableHistopathology(),
        ],
        fusion,
        {
            "ann_clinical": ComputedExplainer("SHAP", ann.explain),
            "xgboost_fusion": ComputedExplainer("SHAP", fusion.explain),
        },
    )


def clinical(pirads: int | None = 4) -> ClinicalInputs:
    return ClinicalInputs(ageYears=66, psaNgMl=7.2, prostateVolumeMl=48.0, piradsScore=pirads)


def request(inputs: InferenceInputs) -> InferenceRequest:
    return InferenceRequest(jobId=uuid.uuid4(), patientRef="p_test_research_01", inputs=inputs)


MRI = [
    ImagingInput(storageKey=f"imaging-deid/{s.lower()}.mha", modality="MRI", sequence=s)
    for s in ("T2W", "ADC", "DWI_HBV")
]


@pytest.fixture(scope="module")
def volumes(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """The three MRI volumes saved on disk, as the endpoint saves uploaded parts."""
    pytest.importorskip("SimpleITK")
    pytest.importorskip("scipy")
    folder = tmp_path_factory.mktemp("mri")
    rng = np.random.default_rng(1)
    data = rng.normal(100, 10, (8, 128, 128)).astype(np.int16)
    write_volume(folder / "v.mha", data, (1.0, 1.0, 3.0))
    return {i.storageKey: folder / "v.mha" for i in MRI}


def test_without_the_no_mri_ann_the_fusion_says_why() -> None:
    result = research_router(fake_models(nomri=False)).infer(
        request(InferenceInputs(clinical=clinical()))
    )
    assert result.provenance == "RESEARCH_MODEL"
    assert result.outputs.pcaProbability is None
    assert result.outputs.probabilityInterval is None
    reasons = {s.module: s.reason for s in result.outputs.modulesSkipped}
    assert "not installed yet" in reasons["xgboost_fusion"]
    assert "missing: T2W, ADC, high b-value DWI" in reasons["unet_segmentation"]
    assert "Model 4" in reasons["patch_cnn_mil_histopathology"]
    ann = result.outputs.moduleResults[0]
    assert ann.module == "ann_clinical" and ann.probability == pytest.approx(0.7)
    assert any("not in the PI-CAI data" in n for n in ann.notes)


def test_clinical_values_only_use_the_fusion_without_mri() -> None:
    result = research_router(fake_models()).infer(request(InferenceInputs(clinical=clinical())))
    assert result.outputs.pcaProbability == pytest.approx(0.40)
    assert result.outputs.probabilityInterval is None  # never invented for a research model
    fused = {r.module: r for r in result.outputs.moduleResults}["xgboost_fusion"]
    assert fused.values["with_mri"] == 0.0
    assert any("0.33 caught 92% of cancers" in n for n in fused.notes)
    assert {e.module for e in result.explanations} == {"ann_clinical", "xgboost_fusion"}


def test_a_fusion_file_whose_scores_do_not_fit_the_cut_offs_gets_no_cut_off() -> None:
    result = research_router(fake_models(cutoffs_fit=False)).infer(
        request(InferenceInputs(clinical=clinical()))
    )
    fused = {r.module: r for r in result.outputs.moduleResults}["xgboost_fusion"]
    # The squeezed score is not a probability, so neither the headline nor the module
    # gives it as one; the score itself is in the values and the note.
    assert result.outputs.pcaProbability is None
    assert fused.probability is None
    assert fused.values["fusion_prob"] == pytest.approx(0.40)
    assert any("Combined score 0.40." in n for n in fused.notes)
    assert "xgboost_fusion" in result.outputs.modulesUsed
    assert "threshold_92_sensitivity" not in fused.values
    assert not any("caught 92% of cancers;" in n for n in fused.notes)
    low, high = catalog.FUSION_TRAINING_BANDS["without_mri"]
    assert any(f"between {low:.2f} and {high:.2f}" in n for n in fused.notes)
    assert any("do not read it as a percentage risk" in n for n in fused.notes)


def test_a_fusion_file_trained_for_a_fixed_number_of_trees_uses_them_all(
    tmp_path: Path,
) -> None:
    """What the notebook's fixed final cell saves: no early stopping, no best_iteration."""
    xgb = pytest.importorskip("xgboost")
    from app.research.fusion import FEATURES, Fusion

    rng = np.random.default_rng(0)
    x = rng.normal(size=(200, len(FEATURES)))
    y = (x[:, 1] + rng.normal(scale=0.5, size=200) > 0).astype(int)
    booster = xgb.train(
        {"objective": "binary:logistic", "max_depth": 2},
        xgb.DMatrix(x, label=y, feature_names=list(FEATURES)),
        num_boost_round=7,
    )
    assert booster.attr("best_iteration") is None
    booster.save_model(tmp_path / "fusion.json")
    fusion = Fusion(tmp_path / "fusion.json")
    assert fusion.trees == 7
    row = dict(zip(FEATURES, x[0].tolist(), strict=True))
    expected = booster.predict(xgb.DMatrix(x[:1], feature_names=list(FEATURES)))[0]
    assert fusion.probability(row) == pytest.approx(float(expected), abs=1e-6)


def test_no_pirads_uses_the_ann_without_mri() -> None:
    result = research_router(fake_models()).infer(
        request(InferenceInputs(clinical=clinical(pirads=None)))
    )
    ann = {r.module: r for r in result.outputs.moduleResults}["ann_clinical"]
    assert ann.probability == pytest.approx(0.3) and "ann_prob" not in ann.values
    assert any("version without MRI" in n for n in ann.notes)


def test_a_whole_exam_runs_every_model(volumes: dict[str, Path]) -> None:
    result = research_router(fake_models()).infer(
        request(InferenceInputs(clinical=clinical(), imaging=MRI)), volumes
    )
    assert result.outputs.modulesUsed == [
        "unet_segmentation",
        "resnet50_imaging",
        "ann_clinical",
        "xgboost_fusion",
    ]
    by = {r.module: r for r in result.outputs.moduleResults}
    assert by["unet_segmentation"].values["unet_lesion_maxprob"] > 0
    assert by["resnet50_imaging"].probability == pytest.approx(0.6)
    assert by["xgboost_fusion"].values["with_mri"] == 1.0
    assert result.outputs.pcaProbability == pytest.approx(0.75)


def test_mri_without_pirads_is_not_mixed_into_the_fusion(volumes: dict[str, Path]) -> None:
    result = research_router(fake_models()).infer(
        request(InferenceInputs(clinical=clinical(pirads=None), imaging=MRI)), volumes
    )
    fused = {r.module: r for r in result.outputs.moduleResults}["xgboost_fusion"]
    assert fused.values["with_mri"] == 0.0
    assert any("only together with a PI-RADS score" in n for n in fused.notes)


def test_when_the_prostate_is_not_found_both_mri_models_say_so(
    volumes: dict[str, Path],
) -> None:
    result = research_router(fake_models(prostate=False)).infer(
        request(InferenceInputs(clinical=clinical(), imaging=MRI)), volumes
    )
    reasons = {s.module: s.reason for s in result.outputs.modulesSkipped}
    assert reasons["unet_segmentation"] == "The prostate could not be found on the T2W scan"
    assert reasons["resnet50_imaging"] == reasons["unet_segmentation"]


def test_a_volume_that_was_not_sent_is_reported() -> None:
    result = research_router(fake_models()).infer(
        request(InferenceInputs(clinical=clinical(), imaging=MRI)), {}
    )
    reasons = {s.module: s.reason for s in result.outputs.modulesSkipped}
    assert "was not sent with the request" in reasons["unet_segmentation"]


# --- the endpoint: JSON or multipart with the volumes --------------------------------


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app, get_router

    app.dependency_overrides[get_settings] = lambda: Settings(service_token=TOKEN)
    app.dependency_overrides[get_router] = lambda: research_router(fake_models())
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_volumes_are_sent_as_multipart_parts(client: TestClient, volumes: dict[str, Path]) -> None:
    body = request(InferenceInputs(clinical=clinical(), imaging=MRI)).model_dump_json()
    files = [(key, (key.rsplit("/", 1)[1], path.read_bytes())) for key, path in volumes.items()]
    res = client.post("/v1/infer", data={"request": body}, files=files, headers=AUTH)
    assert res.status_code == 200, res.text
    assert res.json()["outputs"]["modulesUsed"][0] == "unet_segmentation"


def test_a_part_that_is_not_listed_is_refused(client: TestClient) -> None:
    body = request(InferenceInputs(clinical=clinical())).model_dump_json()
    files = [("imaging-deid/other.mha", ("other.mha", b"ObjectType = Image\n"))]
    res = client.post("/v1/infer", data={"request": body}, files=files, headers=AUTH)
    assert res.status_code == 422


def test_an_oversized_request_is_refused(client: TestClient) -> None:
    from app.main import MAX_INFER_BYTES

    res = client.post(
        "/v1/infer",
        content=b"{}",
        headers={
            **AUTH,
            "content-type": "application/json",
            "content-length": str(MAX_INFER_BYTES + 1),
        },
    )
    assert res.status_code == 413


def test_json_requests_still_work(client: TestClient) -> None:
    body = json.loads(request(InferenceInputs(clinical=clinical())).model_dump_json())
    res = client.post("/v1/infer", json=body, headers=AUTH)
    assert res.status_code == 200
    assert res.json()["provenance"] == "RESEARCH_MODEL"


# --- the owner's installed models (skipped when they are not installed) -------------

installed = pytest.mark.skipif(
    not (catalog.RESEARCH_DIR / catalog.ANN_MODEL).is_file(),
    reason="the research models are not installed (python -m app.research.install)",
)


@installed
def test_the_installed_ann_gives_the_verified_numbers() -> None:
    from app.research.providers import ResearchModels

    ann = ResearchModels().ann()
    values = clinical_values(clinical())
    # Checked on 2026-11-30 against the notebook's preprocessing (refit to 1e-15).
    assert ann.probability(values) == pytest.approx(0.7198, abs=1e-3)
    shap = ann.shapley(values)
    assert shap["PI-RADS"] == pytest.approx(0.3873, abs=1e-3)


@installed
def test_the_installed_fusion_uses_only_its_best_trees() -> None:
    from app.research.fusion import FEATURES
    from app.research.providers import ResearchModels

    fusion = ResearchModels().fusion()
    row = (
        73,
        2.1633230256605382,
        0.1310282624064041,
        55.0,
        0.7244570851325989,
        0.958091914653778,
        1.1619287079156493e-06,
        0.0,
        0.5564297437667847,
    )
    exam = dict(zip(FEATURES, row, strict=True))
    # PI-CAI exam 10000_1000000 from fusion_table.csv; same as XGBClassifier.predict_proba.
    assert fusion.probability(exam) == pytest.approx(0.5686, abs=1e-3)


@installed
def test_every_installed_file_matches_its_pin() -> None:
    from app.research.runtime import verified_path

    for name in catalog.INSTALLED:
        assert verified_path(name).is_file()


def test_the_catalog_pins_every_installed_file() -> None:
    names = {s.installed for s in catalog.SOURCES if s.installed}
    assert names == set(catalog.INSTALLED)
    assert all(len(d) == 64 for d in catalog.INSTALLED.values())


# --- evaluation files from the owner's stored results ---------------------------------


def test_the_auc_counts_ties_as_half_and_the_range_is_reproducible() -> None:
    from app.research.evaluation import at_threshold, auc, auc_ci, by_group

    y = np.array([0, 0, 1, 1, 0, 1])
    p = np.array([0.1, 0.5, 0.5, 0.9, 0.2, 0.7])
    assert auc(y, p) == pytest.approx(8.5 / 9)  # one tied pair counts as half
    assert auc_ci(y, p) == auc_ci(y, p)  # seed 42, as in the notebooks
    figures = at_threshold(y, p, 0.5)
    assert figures == {"threshold": 0.5, "sensitivity": 1.0, "specificity": pytest.approx(0.6667)}
    groups = by_group(y, p, np.array(["A", "A", "A", "B", "B", "B"]), ("A", "B", "C"))
    assert groups["C"] == {"auc": None, "cases": 0}
    assert groups["A"]["cases"] == 3


SOURCES_PRESENT = (
    Path.home() / "Downloads" / "AI Models" / "model5_results_20261119_1406.zip"
).is_file()


def training_exams() -> tuple[np.ndarray, list[dict[str, float]], list[dict[str, float]]]:
    """The 1,500 PI-CAI exams of fusion_table.csv: label, clinical values (cleaned by the
    service's own code) and the nine fusion inputs as the notebook stored them."""
    from app.research.evaluation import _csv
    from app.research.fusion import FEATURES
    from app.research.install import DEFAULT_SOURCE_DIR

    def num(v: str) -> float:
        return math.nan if v in ("", "nan") else float(v)

    def given(v: float) -> float | None:
        return None if math.isnan(v) else v

    rows = _csv(DEFAULT_SOURCE_DIR, "fusion_table.csv")
    y = np.array([int(r["y"]) for r in rows])
    values = []
    for r in rows:
        age = given(num(r["patient_age"]))
        values.append(
            clinical_values(
                ClinicalInputs(
                    ageYears=None if age is None else int(age),
                    psaNgMl=given(num(r["psa"])),
                    prostateVolumeMl=given(num(r["prostate_volume"])),
                )
            )
        )
    stored = [{f: num(r[f]) for f in FEATURES} for r in rows]
    return y, values, stored


needs_sources = pytest.mark.skipif(
    not SOURCES_PRESENT, reason="the owner's result files are not on this machine"
)


@installed
@needs_sources
def test_the_installed_no_mri_ann_ranks_the_training_exams_as_measured() -> None:
    from app.research.evaluation import auc
    from app.research.providers import ResearchModels

    nomri = ResearchModels().ann_nomri()
    # Checked on 2026-12-01 against the original .keras file with the pickle's own fitted
    # medians, means and scales: same features and scaling as the full ANN, without PI-RADS.
    assert nomri.preprocessing.features == FEATURES5[:4]
    assert nomri.probability(clinical_values(clinical(pirads=None))) == pytest.approx(
        0.4720, abs=1e-3
    )
    y, values, _ = training_exams()
    prep = nomri.preprocessing
    p = nomri._predict(np.stack([prep.raw(v) for v in values]))
    # Trained on these exams, so above its cross-validation AUC (0.714), as measured.
    assert auc(y, p) == pytest.approx(0.7624, abs=1e-3)


@installed
@needs_sources
def test_the_fusion_cut_off_flag_and_bands_match_the_installed_file() -> None:
    from app.research.fusion import MRI_FEATURES, THRESHOLD_FULL, THRESHOLD_NO_MRI
    from app.research.providers import ResearchModels

    fusion = ResearchModels().fusion()
    _, _, stored = training_exams()
    with_mri = np.array([fusion.probability(s) for s in stored])
    without = np.array(
        [fusion.probability({**s, **dict.fromkeys(MRI_FEATURES, math.nan)}) for s in stored]
    )
    measured = {
        "with_mri": (round(float(with_mri.min()), 3), round(float(with_mri.max()), 3)),
        "without_mri": (round(float(without.min()), 3), round(float(without.max()), 3)),
    }
    assert measured == catalog.FUSION_TRAINING_BANDS
    fits = with_mri.min() < THRESHOLD_FULL < with_mri.max() and (
        without.min() < THRESHOLD_NO_MRI < without.max()
    )
    assert catalog.FUSION_CUTOFFS_FIT == fits
    assert fusion.cutoffs_fit == fits


@needs_sources
def test_the_committed_evaluation_files_are_what_the_results_give() -> None:
    from app.research.evaluation import REGISTRY_DIR, build

    for module, body in build().items():
        committed = json.loads((REGISTRY_DIR / f"{module}@{body['version']}.json").read_text())
        assert committed == json.loads(json.dumps(body))


# --- Grad-CAM for the ResNet-50 --------------------------------------------------------


def tiny_resnet_stand_in() -> Any:
    """A small Keras network with the layer name Grad-CAM reads (conv5_block3_out)."""
    pytest.importorskip("torch")
    keras = pytest.importorskip("keras")
    from app.research.runtime import _keras

    assert _keras() is keras
    inp = keras.Input((32, 32, 3))
    x = keras.layers.Conv2D(4, 3, padding="same", activation="relu", name="conv5_block3_out")(inp)
    x = keras.layers.GlobalAveragePooling2D()(x)
    return keras.Model(inp, keras.layers.Dense(1, activation="sigmoid")(x))


def test_gradcam_gives_a_heatmap_and_a_png() -> None:
    pytest.importorskip("SimpleITK")
    from app.research.gradcam import heatmap, overlay_png

    models = [tiny_resnet_stand_in(), tiny_resnet_stand_in()]
    image = np.random.default_rng(3).normal(size=(32, 32, 3)).astype(np.float32)
    heat = heatmap(models, image)
    assert heat.shape == (32, 32)
    assert 0.0 <= float(heat.min()) and float(heat.max()) == pytest.approx(1.0, abs=1e-4)
    png = overlay_png(image[..., 0], heat)
    assert png.startswith(b"\x89PNG")


def test_the_resnet_explanation_is_an_image_of_the_top_slice() -> None:
    pytest.importorskip("SimpleITK")
    from app.providers.base import InferenceContext
    from app.research.mri import PreparedExam
    from app.research.providers import ResearchModels, ResearchResNet50Imaging

    stand_in = tiny_resnet_stand_in()

    class Models(ResearchModels):
        def resnet(self) -> list[Any]:
            return [stand_in]

    provider = ResearchResNet50Imaging(Models())
    exam = PreparedExam(
        x=np.random.default_rng(4).normal(size=(3, 32, 32, 3)).astype(np.float32),
        gland=np.ones((3, 32, 32), np.uint8),
        gland_ml=1.0,
    )
    explanation = provider.explain(InferenceContext(shared={"exam": exam, "top_slice": 1}))
    assert explanation.kind == "GRADCAM" and explanation.artifact is not None
    assert provider.explain(InferenceContext()).unavailableReason == "Not computed"


# --- Model 4 (histopathology) ------------------------------------------------------------


def test_the_kappa_is_one_for_perfect_grading_and_lower_otherwise() -> None:
    from app.research.evaluation import quadratic_weighted_kappa

    grades = np.array([0, 1, 2, 3, 4, 5, 2, 3])
    assert quadratic_weighted_kappa(grades, grades) == pytest.approx(1.0)
    off_by_one = np.clip(grades + 1, 0, 5)
    assert 0.5 < quadratic_weighted_kappa(grades, off_by_one) < 1.0


def test_without_its_files_model_4_says_so_and_is_not_listed() -> None:
    from app.research.providers import UnavailableHistopathology

    router = research_router(fake_models())
    assert "patch_cnn_mil_histopathology" not in {m.name for m in router.models()}
    reason = UnavailableHistopathology().unavailable_reason(InferenceInputs())
    assert reason is not None and "not installed" in reason


def write_slide(path: Path, tissue: bool = True) -> Path:
    """A small pyramidal TIFF like a PANDA slide: level 0 and a 4x smaller level 1, white
    background, and (if tissue) a pink-and-purple block of stained tissue."""
    tifffile = pytest.importorskip("tifffile")
    rng = np.random.default_rng(5)
    level1 = np.full((900, 1100, 3), 255, np.uint8)
    if tissue:
        block = np.stack(
            [
                rng.integers(150, 230, (700, 800)),
                rng.integers(60, 140, (700, 800)),
                rng.integers(150, 220, (700, 800)),
            ],
            -1,
        ).astype(np.uint8)
        level1[100:800, 150:950] = block
    level0 = np.repeat(np.repeat(level1, 4, 0), 4, 1)
    with tifffile.TiffWriter(path) as tif:
        tif.write(level0, tile=(256, 256), subifds=1, photometric="rgb")
        tif.write(level1, tile=(256, 256), subfiletype=1, photometric="rgb")
    return path


def test_a_slide_is_tiled_normalised_and_compressed_as_in_the_notebook(tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    from app.research.histopathology import N_TILES, TILE, get_tiles, prepare_slide, read_level

    path = write_slide(tmp_path / "slide.tiff")
    level = read_level(path)
    assert level.shape == (900, 1100, 3)  # level 1, not the full resolution
    tiles, frac = get_tiles(level)
    assert tiles.shape == (N_TILES, TILE, TILE, 3)
    assert list(frac) == sorted(frac, reverse=True)  # most tissue first
    prepared = prepare_slide(path)
    assert prepared.tiles.shape == (N_TILES, TILE, TILE, 3)
    assert prepared.tiles.dtype == np.float32 and prepared.tiles.max() <= 255
    assert prepared.tissue_tiles >= 2


def test_a_slide_without_tissue_or_that_is_not_a_slide_is_refused(tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    from app.research.histopathology import SlideError, prepare_slide

    with pytest.raises(SlideError, match="too little tissue"):
        prepare_slide(write_slide(tmp_path / "blank.tiff", tissue=False))
    (tmp_path / "text.tiff").write_text("not a slide")
    with pytest.raises(SlideError, match="could not be read"):
        prepare_slide(tmp_path / "text.tiff")


class OrdinalOutputs:
    """Stands in for a MIL fold model: fixed ordinal outputs for any slide."""

    def __init__(self, outputs: list[float]) -> None:
        self.outputs = np.array([outputs], np.float32)

    def predict(self, batch: Any, batch_size: int = 1, verbose: int = 0) -> np.ndarray:
        return np.repeat(self.outputs, len(batch), 0)


def test_the_grade_is_the_number_of_outputs_above_one_half_after_averaging() -> None:
    from app.research.histopathology import PreparedSlide, grade

    slide = PreparedSlide(
        tiles=np.zeros((16, 256, 256, 3), np.float32), tissue_tiles=9, mean_tissue=0.5
    )
    result = grade(
        [OrdinalOutputs([0.9, 0.8, 0.6, 0.2, 0.1]), OrdinalOutputs([0.9, 0.6, 0.3, 0.1, 0.0])],
        slide,
    )
    assert result.isup == 2  # mean [0.9, 0.7, 0.45, 0.15, 0.05]: two above 0.5
    assert result.p_significant == pytest.approx(0.7)


def test_model_4_grades_every_slide_and_reports_the_highest(tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    from app.contract import SlideInput
    from app.providers.base import InferenceContext
    from app.research.providers import ResearchHistopathology, ResearchModels

    class Models(ResearchModels):
        def mil(self) -> list[Any]:
            return [OrdinalOutputs([0.95, 0.9, 0.8, 0.3, 0.1])]

    slides = [SlideInput(storageKey=f"slides-deid/s{i}.tiff") for i in (1, 2)]
    files = {
        slides[0].storageKey: write_slide(tmp_path / "s1.tiff"),
        slides[1].storageKey: write_slide(tmp_path / "s2.tiff", tissue=False),
    }
    provider = ResearchHistopathology(Models())
    out = provider.run(
        request(InferenceInputs(histopathology=slides)), {}, InferenceContext(files=files)
    )
    assert out.gleason_grade_group == 3
    assert out.values["slides_graded"] == 1.0
    assert any("Slide 2: The slide has too little tissue" in n for n in out.notes)
    assert any("caught 92% of slides" in n for n in out.notes)
    assert provider.unavailable_reason(InferenceInputs()) == "No histopathology slide was sent"


def test_slides_are_sent_as_multipart_parts_too(tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    from app.contract import SlideInput
    from app.main import app, get_router
    from app.research.providers import ResearchHistopathology, ResearchModels
    from app.router import ModelRouter

    class Models(ResearchModels):
        def mil(self) -> list[Any]:
            return [OrdinalOutputs([0.2, 0.1, 0.0, 0.0, 0.0])]

    app.dependency_overrides[get_settings] = lambda: Settings(service_token=TOKEN)
    app.dependency_overrides[get_router] = lambda: ModelRouter(
        [ResearchHistopathology(Models())], ResearchXgboostFusionStandIn()
    )
    try:
        key = "slides-deid/biopsy.tiff"
        body = request(InferenceInputs(histopathology=[SlideInput(storageKey=key)]))
        res = TestClient(app).post(
            "/v1/infer",
            data={"request": body.model_dump_json()},
            files=[(key, ("biopsy.tiff", write_slide(tmp_path / "b.tiff").read_bytes()))],
            headers=AUTH,
        )
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 200, res.text
    result = res.json()["outputs"]
    assert result["gleasonGradeGroup"] is None  # ISUP 0: no cancer on the graded tiles
    assert "no cancer found" in result["moduleResults"][0]["notes"][0]


class ResearchXgboostFusionStandIn:
    """A fusion that has nothing to combine (Model 4 is not one of its inputs)."""

    module = "xgboost_fusion"

    @property
    def info(self) -> Any:
        from app.research.providers import ResearchXgboostFusion

        return ResearchXgboostFusion.info

    def unavailable_reason(self, inputs: InferenceInputs) -> str | None:
        return None

    def run(self, request: Any, upstream: Any, context: Any) -> Any:
        from app.providers.base import ModuleSkippedError

        raise ModuleSkippedError("Needs the clinical ANN without MRI, which is not installed yet")


@installed
def test_the_installed_mil_models_take_sixteen_tiles_and_give_five_ordinal_outputs() -> None:
    from app.research.runtime import keras_model, predict

    for name in catalog.MIL_MODELS:
        model = keras_model(name)
        out = predict(model, np.zeros((1, 16, 256, 256, 3), np.float32), batch_size=1)
        assert out.shape == (1, 5)
        assert ((out >= 0) & (out <= 1)).all()
