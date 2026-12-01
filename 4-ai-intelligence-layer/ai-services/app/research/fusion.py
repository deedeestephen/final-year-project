"""Model 5: XGBoost fusion of the clinical values and the other models' outputs.

From `model5_results.json` and `model5_final_model.json`: nine inputs; the four MRI
inputs (the full ANN, the ResNet-50 and the two U-Net values) were dropped together
during training ("modality dropout"), so the model knows two situations: all four
present, or none. XGBoost handles a missing value itself. A file saved after early
stopping keeps its `best_iteration` and only trees up to it are used, as
`XGBClassifier.predict_proba` does; a file trained for a fixed number of trees uses all.

The cut-offs below come from cross-validation, whose fold models used about 183 trees.
They only mean something for a final model whose scores spread the same way, which
`catalog.FUSION_CUTOFFS_FIT` records for the installed file (checked in test_research).
"""

import math
from pathlib import Path
from typing import Any

import numpy as np

FEATURES = (
    "patient_age",
    "log_psa",
    "log_psad",
    "prostate_volume",
    "ann_prob",
    "img_prob",
    "unet_lesion_maxprob",
    "unet_lesion_ml",
    "ann_prob_nomri",
)
MRI_FEATURES = ("ann_prob", "img_prob", "unet_lesion_maxprob", "unet_lesion_ml")

#: Cut-offs that caught 92% of cancers in cross-validation (model5_final_model.json).
THRESHOLD_FULL = 0.2915209233760834
THRESHOLD_NO_MRI = 0.3301662504673004

LABELS = {
    "patient_age": "Age",
    "log_psa": "PSA",
    "log_psad": "PSA density",
    "prostate_volume": "Prostate volume",
    "ann_prob": "Clinical ANN with PI-RADS",
    "img_prob": "MRI classifier (ResNet-50)",
    "unet_lesion_maxprob": "Lesion outline: highest probability",
    "unet_lesion_ml": "Lesion outline: volume",
    "ann_prob_nomri": "Clinical ANN without MRI",
}


class Fusion:
    def __init__(self, path: Path, cutoffs_fit: bool = True) -> None:
        import xgboost as xgb

        booster = xgb.Booster()
        booster.load_model(str(path))
        if tuple(booster.feature_names or ()) != FEATURES:
            raise ValueError(f"unexpected fusion inputs: {booster.feature_names}")
        best = booster.attr("best_iteration")
        self._booster: Any = booster
        self._trees = (0, int(best) + 1 if best is not None else booster.num_boosted_rounds())
        #: Whether the cross-validation cut-offs apply to this file's scores.
        self.cutoffs_fit = cutoffs_fit

    @property
    def trees(self) -> int:
        return self._trees[1]

    def _matrix(self, values: dict[str, float]) -> Any:
        import xgboost as xgb

        row = np.array([[values.get(f, math.nan) for f in FEATURES]], dtype=np.float32)
        return xgb.DMatrix(row, feature_names=list(FEATURES), missing=math.nan)

    def probability(self, values: dict[str, float]) -> float:
        return float(self._booster.predict(self._matrix(values), iteration_range=self._trees)[0])

    def contributions(self, values: dict[str, float]) -> dict[str, float]:
        """TreeSHAP contributions (exact for trees), in log-odds, for the inputs that
        were present. With the overall average they add up to the model's output."""
        shap = self._booster.predict(
            self._matrix(values), pred_contribs=True, iteration_range=self._trees
        )[0]
        return {
            LABELS[f]: round(float(v), 4)
            for f, v in zip(FEATURES, shap[: len(FEATURES)], strict=True)
            if not math.isnan(values.get(f, math.nan))
        }
