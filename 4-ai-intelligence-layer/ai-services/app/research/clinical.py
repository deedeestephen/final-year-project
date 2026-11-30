"""Model 3: the clinical ANN, with the same cleaning as the owner's notebook.

`model3_ann_kaggle.ipynb`, cells 18-21 and 29: a PSA outside 0.01-1000 ng/mL or a
volume outside 8-400 mL counts as missing; PSA density is PSA / volume; PSA and PSA
density go on a log scale (log1p); missing values get the training median; then
every input is standardised. The full model also uses the highest PI-RADS score; the
no-MRI model (for clinics without MRI) does not.
"""

import itertools
import json
import math
from dataclasses import dataclass
from math import factorial
from pathlib import Path
from typing import Any

import numpy as np

from app.contract import ClinicalInputs

PSA_RANGE = (0.01, 1000.0)
VOLUME_RANGE = (8.0, 400.0)

#: How each input is named in explanations and notes.
LABELS = {
    "patient_age": "Age",
    "log_psa": "PSA",
    "log_psad": "PSA density",
    "prostate_volume": "Prostate volume",
    "pirads_max": "PI-RADS",
}


def _in_range(value: float | None, bounds: tuple[float, float]) -> float:
    if value is None or not bounds[0] <= value <= bounds[1]:
        return math.nan
    return float(value)


def clinical_values(clinical: ClinicalInputs) -> dict[str, float]:
    """The model inputs from the screening record; NaN marks a missing value."""
    psa = _in_range(clinical.psaNgMl, PSA_RANGE)
    volume = _in_range(clinical.prostateVolumeMl, VOLUME_RANGE)
    psad = psa / volume  # NaN when either is missing
    return {
        "patient_age": math.nan if clinical.ageYears is None else float(clinical.ageYears),
        "log_psa": math.log1p(psa),
        "log_psad": math.log1p(psad),
        "prostate_volume": volume,
        "pirads_max": math.nan if clinical.piradsScore is None else float(clinical.piradsScore),
    }


@dataclass(frozen=True)
class Preprocessing:
    """The notebook's median imputer and standard scaler, as numbers."""

    features: tuple[str, ...]
    medians: tuple[float, ...]
    means: tuple[float, ...]
    scales: tuple[float, ...]

    @classmethod
    def load(cls, path: Path) -> "Preprocessing":
        doc = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            tuple(doc["features"]),
            tuple(float(v) for v in doc["medians"]),
            tuple(float(v) for v in doc["means"]),
            tuple(float(v) for v in doc["scales"]),
        )

    def raw(self, values: dict[str, float]) -> np.ndarray:
        """The inputs in model order, with missing ones replaced by the median."""
        row = [values[f] for f in self.features]
        return np.array(
            [m if math.isnan(v) else v for v, m in zip(row, self.medians, strict=True)],
            dtype=np.float64,
        )

    def scale(self, raw: np.ndarray) -> np.ndarray:
        means, scales = np.array(self.means), np.array(self.scales)
        scaled: np.ndarray = ((raw - means) / scales).astype(np.float32)
        return scaled

    def filled(self, values: dict[str, float]) -> list[str]:
        """Inputs that were missing and got the training median."""
        return [f for f in self.features if math.isnan(values[f])]


class ClinicalAnn:
    """One ANN (full or no-MRI) with its preprocessing."""

    def __init__(self, model: Any, preprocessing: Preprocessing) -> None:
        self._model = model
        self.preprocessing = preprocessing

    def _predict(self, raw_rows: np.ndarray) -> np.ndarray:
        from app.research.runtime import predict

        scaled = np.stack([self.preprocessing.scale(r) for r in raw_rows])
        out: np.ndarray = np.asarray(predict(self._model, scaled, batch_size=64), np.float32)
        return out.reshape(-1)

    def probability(self, values: dict[str, float]) -> float:
        return float(self._predict(self.preprocessing.raw(values)[None])[0])

    def shapley(self, values: dict[str, float]) -> dict[str, float]:
        """Exact Shapley values: how far each input moves the probability away from
        the training-median patient. With at most five inputs every combination
        (2^5 = 32 rows) is computed; nothing is sampled or estimated."""
        prep = self.preprocessing
        patient, baseline = prep.raw(values), np.array(prep.medians)
        n = len(prep.features)
        masks = list(itertools.product((0, 1), repeat=n))
        rows = np.array([np.where(np.array(m) == 1, patient, baseline) for m in masks])
        out = dict(zip(masks, self._predict(rows).tolist(), strict=True))
        weight = [factorial(k) * factorial(n - k - 1) / factorial(n) for k in range(n)]
        result: dict[str, float] = {}
        for i, feature in enumerate(prep.features):
            total = 0.0
            for mask in masks:
                if mask[i]:
                    continue
                with_i = mask[:i] + (1,) + mask[i + 1 :]
                total += weight[sum(mask)] * (out[with_i] - out[mask])
            result[LABELS.get(feature, feature)] = round(total, 4)
        return result
