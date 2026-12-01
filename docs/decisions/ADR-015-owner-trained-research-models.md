# ADR-015: The owner's trained models replace the mocks

- **Status:** Accepted (owner request, 2026-11-30: "i have 4 AI finished models in my pc model1,2,3 and 5 and i want you to integrate them with my mobile application"). It replaces the development mocks with real research models, following the [AI model integration guide](../ai-model-integration-guide.md). Model 4 (histopathology) was not trained and stays unavailable.
- **Context:** The owner trained four models in Kaggle notebooks on the public PI-CAI data: 1,500 prostate MRI exams from three Dutch hospitals (PCNN, RUMC, ZGT), with 5-fold patient-grouped cross-validation. The files are in `Downloads\AI Models`: Keras models, an XGBoost model, a scikit-learn preprocessing pickle, out-of-fold predictions and result tables.

| Model | Files | What it does | Cross-validation (owner's results) |
|---|---|---|---|
| 1 `unet_segmentation` | `gland_unet_final.keras`, `lesion_unet_fold0-4.keras` | outlines the prostate (trained on the Medical Segmentation Decathlon) and suspicious lesions (PI-CAI) | prostate Dice 0.884 (3-fold, 32 scans); lesion detection AUC 0.688 |
| 2 `resnet50_imaging` | `resnet50_fold0-4.keras` | scores each MRI slice; exam score = mean of the 3 highest | AUC 0.793 |
| 3 `ann_clinical` | `ann_final.keras`, `ann_preprocessing.joblib` | age, PSA, PSA density, prostate volume, highest PI-RADS | AUC 0.870 (0.714 without PI-RADS) |
| 5 `xgboost_fusion` | `xgb_fusion.json` | combines the clinical values and the other models | AUC 0.866 with MRI, 0.738 without |

## Decision

1. **The models run in the AI service; the app and backend only send inputs and show results.** The provider interface (`app/providers/base.py`) and the router stay; four research providers (`app/research/providers.py`) replace the mocks when the models are installed (`AI_MODELS=auto`, the default). Tests keep the mocks (`AI_MODELS=mock`).
2. **Installation, checked file by file.**
   - `python -m app.research.install` copies the files from the downloaded zips into `ai-services/models/research` (git-ignored, about 1.2 GB).
   - Every source file and every installed file has a pinned SHA-256 sum (`app/research/catalog.py`). A file that differs is refused, at install and again before it is loaded.
   - The ResNet-50 files are re-saved to compute in float32 (they were trained in mixed precision on a GPU; only `config.json` changes, the weights are copied byte for byte).
   - The preprocessing pickle is opened once, by the installer, with an unpickler that accepts only the scikit-learn and NumPy classes it contains, and is written as JSON (medians, means, scales). The service never unpickles anything. A test proves a pickle with any other class is refused without running.
3. **Runtime.** Keras 3 on PyTorch, on the processor (no GPU needed). Models load on first use with Keras safe mode (no saved Python code runs). One analysis runs at a time (`INFERENCE_LOCK`); an MRI exam takes about a minute.
4. **Each model as its notebook used it.**
   - Model 3: PSA outside 0.01–1000 and volume outside 8–400 count as missing; PSA density = PSA / volume; log1p; training medians fill gaps; then scaling. It needs a PI-RADS score: the training data never lacked one. Without PI-RADS, the no-MRI ANN is used.
   - Models 1 and 2: LPS orientation, T2W at 0.5 × 0.5 × 3 mm, ADC and DWI on the T2W grid, 1st–99th percentile clipping and standardisation, prostate slices ± 1, 192 × 192 crop round the prostate. For a new exam the prostate outline comes from the prostate U-Net (256 × 256 middle square, as trained). The five fold models are averaged.
   - Model 5: only its first 18 trees (`best_iteration` 17, as XGBoost's own classifier does). The four MRI inputs are used all together or not at all, as in training ("modality dropout"); MRI results without a PI-RADS score are therefore not mixed into the fusion, and the report says so.
5. **MRI input (owner's choice): three volume files per exam**, MetaImage (`.mha`) or NIfTI, one each for T2W, ADC and high b-value DWI, as in PI-CAI. A `.mha` that points at another file on disk is refused. The backend sends the volumes with the request as multipart parts (AI contract v0.7).
6. **Honest results.**
   - A result made by research models carries the research disclaimer.
   - No uncertainty interval is invented (the mock's ±0.1 band stays only on mock results).
   - Each module's own score, values and plain notes go in `outputs.moduleResults`. The notes say which inputs were missing, that DRE, free PSA, biopsy history, family history and symptoms are not used (they are not in PI-CAI), and where the result stands against the cut-off that caught 92% of cancers in cross-validation.
   - Explanations are computed, never invented: exact Shapley values for the ANN (every combination of its inputs against the median training patient), TreeSHAP for the fusion, and Grad-CAM for the ResNet-50 as in the owner's notebook (`conv5_block3_out`, on the exam's most suspicious slice, averaged over the five fold models, drawn over the T2W image). A heatmap shows where the network looked, not where cancer is.
7. **Accuracy figures** come only from the owner's stored out-of-fold predictions and result files. They are stored in the backend per model version by an audited step, never copied from the service.
8. **Missing pieces.** Model 4 (histopathology) arrived on 2026-12-01: five MIL fold models (EfficientNet-B0 tile encoder, mean pooling over 16 tiles of 256 × 256, ordinal ISUP output) trained on the PANDA slides (Radboud and Karolinska). It is installed and checked: SHA-256 pins, safe-mode load, and an evaluation (AUC 0.903 for ISUP 2 or higher, quadratic weighted kappa 0.802) equal to the owner's results. The AI service grades slides as the notebook (`model4-cnn.ipynb`) does: level 1, white padding, 256 × 256 tiles, tissue where the darkest channel is below 220, the 16 tiles with the most tissue, the notebook's Macenko normalisation for tiles with more than 10% tissue, and the same JPEG (quality 90) round trip as the training mosaics. The five fold models are averaged; the grade group is the number of outputs above 0.5, and the second output is the chance of grade group 2 or higher. Up to 2 slides are graded per analysis (about 43 s each on this laptop), and the highest grade is reported. Slides reach the AI only as de-identified copies: at upload the label and macro pictures are blanked and every tag not needed to decode the picture is removed (`deidentify-slides.ts`, R-1). The 2 newest slides are sent, streamed from disk, and `AI_TIMEOUT_MS` is 300,000. The no-MRI ANN was not saved by the Model 3 notebook: the owner runs one extra cell on Kaggle to save it; until then the fusion says it is not installed.

## Consequences

- The app shows real research output for the first time. The models were trained and tested only on Dutch hospitals' data. They are **not validated for Zambian patients or scanners**, and their figures are internal cross-validation, where the settings were also chosen, so they may be slightly optimistic. Results stay decision support for a clinician, labelled as research.
- Before real patients: an external validation on local data, a data-protection review and ethics approval (as for ADR-010).
- An MRI exam must be uploaded as three volumes. Hospitals usually export DICOM; converting a DICOM series to `.mha` or NIfTI is a step outside the app for now.
- The AI service needs the `research` extra (about 1 GB with PyTorch) and the model files (about 1.2 GB). Without them it falls back to the labelled mocks.
- Verification (2026-11-30): the converted preprocessing equals a scikit-learn refit on the notebook's training split (largest difference 3 × 10⁻¹⁴); the clinical cleaning reproduces the notebook's features on 1,438 exams (difference 4 × 10⁻¹⁶); the fusion equals XGBoost's own classifier on all 1,500 exams (difference 0). The MRI path is checked against the owner's out-of-fold results on public PI-CAI exams when the owner provides them.
