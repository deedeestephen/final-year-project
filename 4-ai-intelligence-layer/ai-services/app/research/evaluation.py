"""Evaluation files for the research models, from the owner's stored results (ADR-015).

    python -m app.research.evaluation ["C:/Users/<you>/Downloads/AI Models"]

Writes one JSON file per model version into `4-ai-intelligence-layer/model-registry/
evaluations`, in the format of docs/ai-model-integration-guide.md section 3. Every
number comes from the owner's notebooks' files: the out-of-fold predictions (each
exam scored by a model that never saw it in 5-fold, patient-grouped cross-validation)
and the result tables. The AUC is recomputed from the predictions and must equal the
notebook's own figure; the 95% range is the notebooks' bootstrap (500 resamples,
seed 42); the cut-off is the notebook's (92% sensitivity). The backend stores these
files per model version with `npm run ai:evaluation` (audited).
"""

import csv
import io
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from app.research import catalog
from app.research.install import DEFAULT_SOURCE_DIR, source_bytes

REGISTRY_DIR = catalog.SERVICE_DIR.parent / "model-registry" / "evaluations"
AGE_BANDS = ("<50", "50-64", ">=65")
TEST_SET = {
    "name": "PI-CAI public training set: out-of-fold predictions, 5-fold patient-grouped "
    "cross-validation",
    "cases": 1500,
    "positives": 425,
    "source": "PI-CAI (Saha et al., 2024), three Dutch hospitals: PCNN, RUMC, ZGT",
}
NOTES = (
    "Internal validation: every exam was scored by a model that never saw it, but the "
    "settings were chosen on the same data, so the figures may be slightly optimistic. "
    "Trained and tested on Dutch hospitals only; not validated on Zambian patients or "
    "scanners."
)


def auc(y: np.ndarray, p: np.ndarray) -> float:
    """Area under the ROC curve (Mann-Whitney, ties counted as half)."""
    order = np.argsort(p, kind="mergesort")
    ranks = np.empty(len(p))
    sorted_p = p[order]
    i = 0
    while i < len(p):
        j = i
        while j + 1 < len(p) and sorted_p[j + 1] == sorted_p[i]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2 + 1
        i = j + 1
    positives = int(y.sum())
    negatives = len(y) - positives
    return float((ranks[y == 1].sum() - positives * (positives + 1) / 2) / (positives * negatives))


def auc_ci(y: np.ndarray, p: np.ndarray, n_boot: int = 500, seed: int = 42) -> list[float]:
    """The notebooks' bootstrap 95% range for the AUC (their `auc_ci`)."""
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y), len(y))
        if len(set(y[i].tolist())) > 1:
            scores.append(auc(y[i], p[i]))
    lo, hi = np.percentile(scores, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]


def at_threshold(y: np.ndarray, p: np.ndarray, threshold: float) -> dict[str, float]:
    predicted = p >= threshold
    tp = int((predicted & (y == 1)).sum())
    fn = int((~predicted & (y == 1)).sum())
    tn = int((~predicted & (y == 0)).sum())
    fp = int((predicted & (y == 0)).sum())
    return {
        "threshold": round(threshold, 4),
        "sensitivity": round(tp / (tp + fn), 4),
        "specificity": round(tn / (tn + fp), 4),
    }


def by_group(
    y: np.ndarray, p: np.ndarray, groups: np.ndarray, names: tuple[str, ...]
) -> dict[str, dict[str, float | int | None]]:
    out: dict[str, dict[str, float | int | None]] = {}
    for name in names:
        mask = groups == name
        both = len(set(y[mask].tolist())) > 1
        out[name] = {
            "auc": round(auc(y[mask], p[mask]), 4) if both else None,
            "cases": int(mask.sum()),
        }
    return out


def _csv(source_dir: Path, member: str) -> list[dict[str, str]]:
    source = next(s for s in catalog.SOURCES if s.member == member)
    return list(csv.DictReader(io.StringIO(source_bytes(source_dir, source).decode())))


def _json(source_dir: Path, member: str) -> Any:
    source = next(s for s in catalog.SOURCES if s.member == member)
    return json.loads(source_bytes(source_dir, source))


def quadratic_weighted_kappa(true: np.ndarray, pred: np.ndarray, classes: int = 6) -> float:
    """Agreement between two gradings on an ordered scale (here ISUP 0-5), as used by the
    PANDA challenge: 1 is perfect, 0 is chance."""
    observed = np.zeros((classes, classes))
    for t, q in zip(true, pred, strict=True):
        observed[t, q] += 1
    i, j = np.indices((classes, classes))
    weights = (i - j) ** 2 / (classes - 1) ** 2
    expected = np.outer(observed.sum(1), observed.sum(0)) / observed.sum()
    return float(1 - (weights * observed).sum() / (weights * expected).sum())


class EvaluationError(Exception):
    pass


PANDA_TEST_SET = {
    "name": "PANDA public training set: out-of-fold predictions, 5-fold cross-validation",
    "cases": 10614,
    "positives": 5057,
    "source": "PANDA challenge (Bulten et al., 2022): prostate biopsy slides from Radboud "
    "University Medical Center (Netherlands) and Karolinska Institutet (Sweden)",
    "notebook": "model 4 (results files)",
}
PANDA_NOTES = (
    "Internal validation: every slide was graded by a model that never saw it, but the "
    "settings were chosen on the same data. Positives are ISUP grade group 2 or higher "
    "(clinically significant). Trained and tested on two European laboratories only; not "
    "validated on Zambian slides, stains or scanners."
)


def histopathology(source_dir: Path) -> dict[str, Any]:
    """Model 4: grading agreement (quadratic weighted kappa) and finding ISUP 2 or higher."""
    rows = _csv(source_dir, "oof_panda.csv")
    results = _json(source_dir, "model4_results.json")
    true = np.array([int(r["isup_true"]) for r in rows])
    pred = np.array([int(r["isup_pred"]) for r in rows])
    prob = np.array([float(r["prob_csPCa"]) for r in rows])
    lab = np.array([r["provider"] for r in rows])
    y = (true >= 2).astype(int)
    if len(rows) != PANDA_TEST_SET["cases"] or int(y.sum()) != PANDA_TEST_SET["positives"]:
        raise EvaluationError("the PANDA predictions are not the 10,614 slides expected")
    value, kappa = auc(y, prob), quadratic_weighted_kappa(true, pred)
    if abs(value - results["AUC_ISUP>=2"]) > 1e-9:
        raise EvaluationError(f"AUC {value} differs from the notebook's {results['AUC_ISUP>=2']}")
    if abs(kappa - results["QWK"]) > 1e-9:
        raise EvaluationError(f"kappa {kappa} differs from the notebook's {results['QWK']}")
    return {
        "model": "patch_cnn_mil_histopathology",
        "architecture": "PATCH_CNN_MIL",
        "version": catalog.VERSIONS["patch_cnn_mil_histopathology"],
        "testSet": PANDA_TEST_SET,
        "overall": {
            "auc": round(value, 4),
            "auc95ci": auc_ci(y, prob),
            **at_threshold(y, prob, float(results["threshold_92_sensitivity"])),
            "measure": "Finding ISUP grade group 2 or higher",
        },
        "grading": {
            "quadraticWeightedKappa": round(kappa, 4),
            "exactGradeAccuracy": round(float((true == pred).mean()), 4),
            "withinOneGrade": round(float((abs(true - pred) <= 1).mean()), 4),
        },
        "byGroup": {"laboratory": by_group(y, prob, lab, ("radboud", "karolinska"))},
        "notes": PANDA_NOTES,
    }


def build(source_dir: Path = DEFAULT_SOURCE_DIR) -> dict[str, dict[str, Any]]:
    table = {r["study_id"]: r for r in _csv(source_dir, "fusion_table.csv")}
    studies = sorted(table)
    y = np.array([int(table[s]["y"]) for s in studies])
    hospital = np.array([table[s]["center"] for s in studies])
    age = np.array([table[s]["age_band"] for s in studies])
    if len(y) != TEST_SET["cases"] or int(y.sum()) != TEST_SET["positives"]:
        raise EvaluationError("the fusion table is not the 1,500 exams expected")

    def column(rows: list[dict[str, str]], name: str) -> np.ndarray:
        values = {r["study_id"]: float(r[name]) for r in rows}
        return np.array([values[s] for s in studies])

    def figures(p: np.ndarray, expected_auc: float, threshold: float) -> dict[str, Any]:
        value = auc(y, p)
        if abs(value - expected_auc) > 1e-9:
            raise EvaluationError(f"AUC {value} differs from the notebook's {expected_auc}")
        return {
            "auc": round(value, 4),
            "auc95ci": auc_ci(y, p),
            **at_threshold(y, p, threshold),
        }

    def groups(p: np.ndarray) -> dict[str, Any]:
        return {
            "hospital": by_group(y, p, hospital, ("PCNN", "RUMC", "ZGT")),
            "age": by_group(y, p, age, AGE_BANDS),
        }

    m2 = _json(source_dir, "model2_results.json")
    m3 = _json(source_dir, "model3_results.json")
    m5 = _json(source_dir, "model5_results.json")
    final5 = _json(source_dir, "model5_final_model.json")
    ann_rows = _csv(source_dir, "oof_ann.csv")
    fusion_rows = _csv(source_dir, "oof_fusion.csv")
    ann, ann_nomri = column(ann_rows, "ann_prob"), column(ann_rows, "ann_prob_nomri")
    img = column(_csv(source_dir, "oof_resnet.csv"), "img_prob")
    lesion = np.array([float(table[s]["unet_lesion_maxprob"]) for s in studies])
    fusion, fusion_nomri = (
        column(fusion_rows, "fusion_prob"),
        column(fusion_rows, "fusion_prob_nomri"),
    )
    gland = next(
        r for r in _csv(source_dir, "model1_experiments.csv") if r["experiment"].startswith("E5 ")
    )

    def doc(module: str, architecture: str, source: str, **body: Any) -> dict[str, Any]:
        return {
            "model": module,
            "architecture": architecture,
            "version": catalog.VERSIONS[module],
            "testSet": {**TEST_SET, "notebook": source},
            **body,
            "notes": NOTES,
        }

    return {
        "ann_clinical": doc(
            "ann_clinical",
            "ANN",
            "model3_ann_kaggle.ipynb",
            overall=figures(ann, m3["AUC"], m3["threshold_92_sensitivity"]),
            byGroup=groups(ann),
            withoutMri={"auc": round(auc(y, ann_nomri), 4), "auc95ci": auc_ci(y, ann_nomri)},
            external=m3["external"],
        ),
        "resnet50_imaging": doc(
            "resnet50_imaging",
            "RESNET50",
            "model2_resnet50_kaggle.ipynb",
            overall=figures(img, m2["AUC"], m2["threshold_92_sensitivity"]),
            byGroup=groups(img),
            method="Each exam scored by the fold model that never saw it; the app averages "
            "the five fold models.",
        ),
        "unet_segmentation": doc(
            "unet_segmentation",
            "UNET",
            "model-1.ipynb",
            overall={
                "auc": round(auc(y, lesion), 4),
                "auc95ci": auc_ci(y, lesion),
                "measure": "Exam-level detection: the highest lesion probability inside the "
                "prostate",
            },
            byGroup=groups(lesion),
            segmentation={
                "prostate": {
                    "data": "Medical Segmentation Decathlon prostate, 32 scans, 3-fold "
                    "cross-validation (experiment E5)",
                    **{
                        k: round(float(gland[f"{k}_mean"]), 4)
                        for k in ("dice", "iou", "sensitivity", "precision", "specificity")
                    },
                },
            },
        ),
        "xgboost_fusion": doc(
            "xgboost_fusion",
            "XGBOOST_FUSION",
            "model 5 (results files)",
            overall=figures(
                fusion, m5["report"]["full"]["AUC"], final5["threshold_92_sensitivity"]["full"]
            ),
            byGroup=groups(fusion),
            withoutMri=figures(
                fusion_nomri,
                m5["report"]["no MRI"]["AUC"],
                final5["threshold_92_sensitivity"]["no MRI"],
            ),
            external=m5["external"],
        ),
        "patch_cnn_mil_histopathology": histopathology(source_dir),
    }


def main(argv: list[str]) -> int:
    source_dir = Path(argv[1]) if len(argv) > 1 else DEFAULT_SOURCE_DIR
    out_dir = Path(argv[2]) if len(argv) > 2 else REGISTRY_DIR
    try:
        docs = build(source_dir)
    except EvaluationError as err:
        print(f"Not written: {err}", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    for module, body in docs.items():
        path = out_dir / f"{module}@{body['version']}.json"
        path.write_bytes((json.dumps(body, indent=2) + "\n").encode())
        print(f"  {path.name}: AUC {body['overall']['auc']} {body['overall']['auc95ci']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
