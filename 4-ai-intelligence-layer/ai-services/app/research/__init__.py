"""The owner's trained research models (ADR-015).

Four models trained on the public PI-CAI data (1,500 prostate MRI exams from three
Dutch hospitals) in the owner's Kaggle notebooks:

- Model 1, `unet_segmentation`: a ResNet-50 U-Net that outlines the prostate, and
  five more (one per cross-validation fold) that outline suspicious lesions.
- Model 2, `resnet50_imaging`: five ResNet-50 classifiers that score MRI slices.
- Model 3, `ann_clinical`: a small neural network on age, PSA, PSA density,
  prostate volume and PI-RADS, plus a no-MRI version without PI-RADS.
- Model 5, `xgboost_fusion`: an XGBoost model that combines the others.

The files are installed into `ai-services/models/research` (git-ignored) with
`python -m app.research.install`, and each one is checked against a pinned SHA-256
sum before it is loaded. Without them the service keeps the labelled mocks.
"""
