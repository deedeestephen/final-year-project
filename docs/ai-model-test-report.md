# AI model test report (2026-12-01)

The five trained research models ([ADR-015](decisions/ADR-015-owner-trained-research-models.md)) were tested on 1 December 2026, after the last missing file (the Model 3 ANN without PI-RADS) was installed. This report says what was tested, how, and what was found.

**In short:** all five models are installed, load and run together through the AI service's real HTTP interface. Model 5 now receives all of its inputs. Models 3 and 5 reproduce the notebooks on the 1,500 PI-CAI exams. One problem was found: the saved Model 5 file stopped training too early, so its scores are squeezed and its 92% cut-offs do not fit it. Until it is re-saved, the app shows the score without a cut-off and says why. Models 1, 2 and 4 have not yet been checked on real images.

## 1. Summary

| Model | Files | Runs in the service | Checked against the notebook | Result |
|---|---|---|---|---|
| 1. U-Net (prostate and lesion outlines) | 6, pinned | Yes (synthetic exam) | Preprocessing (unit tests); not on real exams yet | Works; accuracy on real exams not yet checked |
| 2. ResNet-50 (MRI slices) | 5, pinned | Yes (synthetic exam), with Grad-CAM | Preprocessing (unit tests); not on real exams yet | Works; accuracy on real exams not yet checked |
| 3. ANN with PI-RADS | 2, pinned | Yes | 1,500 public PI-CAI exams: AUC 0.891 | Works |
| 3. ANN without PI-RADS (new) | 2, pinned | Yes | 1,500 exams: AUC 0.762; same output as the original files | Works |
| 4. MIL (biopsy slides) | 5, pinned | Yes (2 synthetic slides, de-identified by the backend) | Tiling and normalisation (unit tests); not on real slides yet | Works; accuracy on real slides not yet checked |
| 5. XGBoost fusion | 1, pinned | Yes, with all 9 inputs | Same output as XGBoost's own classifier; 1,500 exams: AUC 0.885 with MRI, 0.743 without | **Works, but its scores are squeezed: re-save needed** |

The models were trained on Dutch (PI-CAI) and Dutch and Swedish (PANDA) data. Nothing here shows how they perform on Zambian patients or scanners.

## 2. What was tested, and how

- **Installation.** `python -m app.research.install` read the owner's files, checked each against its pinned SHA-256 sum and installed 21 files. A second install gave byte-identical files, so the conversions (float32 ResNet-50, preprocessing pickle to JSON) are repeatable.
- **The new no-MRI ANN** (`ann_nomri_final.keras`, `ann_nomri_preprocessing.joblib`). The preprocessing pickle was opened only with the installer's allow-list unpickler, which accepts nothing but the known scikit-learn and NumPy classes. Its medians, means and scales equal the full ANN's for the four shared inputs, as expected, since both were fitted on the same exams.
- **Real data where it exists.** Models 3 and 5 were run through the service's own code on the 1,500 PI-CAI exams. The inputs came from the owner's `fusion_table.csv` and from the public PI-CAI clinical sheet (`marksheet.csv`, labels only, no images; kept outside git).
- **End to end.** A separate AI service process was started in research mode, with Claude switched off. It was sent the same multipart requests the backend sends. The inputs were synthetic: a made-up pelvis MRI exam (T2W, ADC, high b-value DWI) and two made-up H&E-like slides. The slides were first de-identified by the backend's own code, which removed the planted label picture, description and software tag. Synthetic inputs show that the models load, run and pass their outputs on. **They say nothing about accuracy.**

## 3. Results per model

### Model 3: clinical ANN

| Check | With PI-RADS | Without PI-RADS (new) |
|---|---|---|
| Notebook's cross-validation AUC (each exam scored by a model that never saw it) | 0.870 | 0.714 |
| Installed final model, same 1,500 exams | 0.891 | 0.762 |
| Correlation with the cross-validation scores | 0.92 | 0.76 |
| Scores across the exams | 0.001 to 0.989 | — |

The final models were trained on all 1,500 exams, so they score a little higher there than in cross-validation, as expected. For the no-MRI ANN, the service gives exactly the same output as the original `.keras` file run with the pickle's own fitted numbers: 0.47197 for a 66-year-old with PSA 7.2 and volume 48 mL, and 0.55244 when the volume is missing and the training median fills it in.

### Model 5: XGBoost fusion

The service reproduces the saved model exactly; a test checks it against `XGBClassifier.predict_proba`. On the 1,500 exams:

| | With MRI | Without MRI |
|---|---|---|
| Notebook's cross-validation AUC | 0.866 | 0.738 |
| Installed file, same exams | 0.885 | 0.743 |
| Lowest to highest score | **0.318 to 0.626** | **0.442 to 0.570** |
| Cut-off that caught 92% of cancers in cross-validation | 0.292 | 0.330 |
| Patients called "above" that cut-off by the installed file | **all 1,500** | **all 1,500** |

**The problem.** The final model (notebook cell 25) was trained with early stopping on 15% of the exams held aside. On that small hold-out the best point came after only 18 trees, while the five cross-validation folds used 183 on average. At a learning rate of 0.03, 18 trees can hardly move a score away from the middle. The model still ranks patients well (AUC 0.885), but every score sits in a narrow band. The cut-offs were measured on the cross-validation models, whose scores spread from 0.004 to 0.962, so they fall below every score of the installed file.

**What the app does now.** Model 5's score is still shown as the result. Instead of the cut-off sentence, its note says the file stopped training early, gives the band (for example "the 1,500 training exams scored between 0.44 and 0.57"), and says to compare patients by the score and not read it as a percentage risk. No cut-off is applied. This is controlled by `FUSION_CUTOFFS_FIT` in `app/research/catalog.py`, and a test recomputes the bands and the flag from the owner's table, so the flag cannot go stale when the file changes.

**The fix.** Re-save the final model with the cross-validation tree count and no early stopping. This was checked on the owner's table with the notebook's own settings (E2, seed 42, modality dropout, class weighting):

| Fixed 183 trees | With MRI | Without MRI |
|---|---|---|
| Cross-validation AUC (notebook: 0.866 and 0.738) | 0.870 | 0.737 |
| Final model's scores on the 1,500 exams | 0.016 to 0.927 | 0.087 to 0.805 |
| At the notebook's cut-off (exams the model was trained on) | sensitivity 0.955, specificity 0.666 | sensitivity 0.934, specificity 0.353 |

The owner runs one extra cell at the end of `model5_xgboost_kaggle.ipynb` (section 6). The new file replaces `xgb_fusion.json` with a new version string. The cut-offs then apply again.

### Models 1 and 2: MRI

On the synthetic exam, the prostate U-Net outlined a 9.5 mL gland on 14 slices. The five lesion U-Nets gave a highest probability of 0.31. The five ResNet-50s gave 0.90, and Grad-CAM drew a heatmap. These numbers mean nothing for a made-up scan. They show only that the volumes are read, resampled, standardised, outlined, cropped and scored, and that the results reach Model 5. The owner's cross-validation figures, stored per version, are an exam-level AUC of 0.688 for the U-Net and 0.793 for the ResNet-50.

### Model 4: biopsy slides

Both synthetic slides were read at level 1. Each had 16 of 16 tiles with tissue, and they were graded ISUP 2 and ISUP 1; the higher grade was reported, about 43 s per slide. Again, the grades mean nothing for made-up pixels. The owner's cross-validation figures are AUC 0.903 for ISUP 2 or higher and a quadratic weighted kappa of 0.802.

## 4. All five together

| Request | Models used | Time |
|---|---|---|
| A. Clinical values with PI-RADS, a whole MRI exam and two slides | all five | 137.7 s (first request; includes loading the networks) |
| B. Age, PSA and volume only (a clinic without MRI) | ANN without PI-RADS, fusion without MRI | under 0.1 s |
| C. Clinical values with PI-RADS, no MRI files | both ANNs, fusion without MRI | under 0.1 s |
| D. Two slides only | Model 4 (the fusion says it needs the clinical ANN) | 86.7 s |

In request A the fusion received all nine of its inputs: age, PSA, PSA density, volume, both ANN scores, the ResNet-50 score and both U-Net values. Its TreeSHAP explanation lists each one. All four requests stay within the backend's 300-second timeout (`AI_TIMEOUT_MS`).

## 5. Not yet checked

- **Models 1 and 2 on real MRI**: needs the two public PI-CAI exams chosen earlier (10005_1000005 and 10002_1000002) in `Downloads\AI Models\picai-check`.
- **Model 4 on real slides**: needs one or two public PANDA slides.
- **Any model on Zambian data**: needs an external validation, ethics approval and a data-protection review before any real patient.

## 6. The Model 5 fix: cell for the notebook

Run the whole `model5_xgboost_kaggle.ipynb` on Kaggle (*Run All*), then add this cell at the end and run it. Download both files into `Downloads\AI Models`.

```python
# Re-save the final fusion model with the number of trees cross-validation used.
# Cell 25 trained it with early stopping on a 15% hold-out, which stopped at 18 trees;
# the 5 cross-validation folds used about 183. With 18 trees every score is squeezed
# into 0.32-0.63, so the 92% cut-offs (0.29 and 0.33) fall below every patient.
import os, json
import pandas as pd, xgboost as xgb
from IPython.display import FileLink, display

for name in ["F", "BEST", "FEATURES", "RESULTS", "blank_mri", "SEED", "WORK"]:
    assert name in globals(), f"Run the whole notebook first: '{name}' is missing"

row = next(r for r in RESULTS if r["experiment"] == BEST["name"])
n_trees = int(row["trees_used"])          # mean of the 5 folds' best tree counts
tr = pd.concat([F, blank_mri(F)], ignore_index=True) if BEST["modality_dropout"] else F
params = {k: v for k, v in BEST.items() if k not in ("name", "modality_dropout")}
final = xgb.XGBClassifier(**params, n_estimators=n_trees,
                          scale_pos_weight=(tr.y == 0).sum() / max((tr.y == 1).sum(), 1),
                          tree_method="hist", random_state=SEED)
final.fit(tr[FEATURES], tr.y, verbose=False)      # no early stopping: all n_trees are kept
final.save_model(f"{WORK}/xgb_fusion_fixed.json")

p_full = final.predict_proba(F[FEATURES])[:, 1]
p_nomri = final.predict_proba(blank_mri(F)[FEATURES])[:, 1]
info = {"best_experiment": BEST["name"], "trees": n_trees, "trained_on": len(F),
        "xgboost": xgb.__version__,
        "scores_with_mri": [round(float(p_full.min()), 3), round(float(p_full.max()), 3)],
        "scores_without_mri": [round(float(p_nomri.min()), 3), round(float(p_nomri.max()), 3)]}
json.dump(info, open(f"{WORK}/xgb_fusion_fixed_info.json", "w"), indent=2)
print(info)   # expect about 183 trees and scores from about 0.02 to 0.93 with MRI

os.chdir(WORK)
display(FileLink("xgb_fusion_fixed.json"))
display(FileLink("xgb_fusion_fixed_info.json"))
```

## 7. How to repeat these checks

| Check | Command (in `4-ai-intelligence-layer/ai-services`) |
|---|---|
| Install and pin check | `.venv\Scripts\python -m app.research.install` |
| All AI tests, including the ones on the installed models and the owner's tables | `.venv\Scripts\python -m pytest` |
| The service with the trained models | Restart with `dev-down.ps1` and `dev-up.ps1` (installed models are used by default); `GET http://127.0.0.1:8000/v1/health` says `"mode": "research-model"` |
| By hand | the AI service section of [2-api-gateway/api-endpoints.txt](../2-api-gateway/api-endpoints.txt) |
