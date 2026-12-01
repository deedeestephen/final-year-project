"""Which files make up the research models, where they come from, and their SHA-256 sums.

`SOURCES` pins the owner's original files, as downloaded from Kaggle into one folder
(most of them inside the notebooks' zip files). `INSTALLED` pins what the installer
writes into `models/research`: copies, the ResNet-50 files re-saved to run in float32
on a processor, and the ANN preprocessing turned from a pickle into JSON. A file whose
sum differs is never loaded. When the owner retrains a model, both pins change here.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

SERVICE_DIR = Path(__file__).resolve().parents[2]
RESEARCH_DIR = SERVICE_DIR / "models" / "research"

#: How the installer turns a source file into the installed one.
Conversion = Literal["copy", "keras-float32", "preprocessing-json"]


@dataclass(frozen=True)
class Source:
    #: Zip file in the owner's download folder, or "" for a loose file.
    archive: str
    member: str
    sha256: str
    #: File name in models/research; "" for result files only read while installing.
    installed: str = ""
    conversion: Conversion = "copy"


_M1 = "model1_trained_models.zip"
_M1_RESULTS = "model1_experiment_results.zip"
_M2 = "model2_models_20261119_1316.zip"
_M2_RESULTS = "model2_results_20261119_1316.zip"
_M3 = "model3_results_20261118_1726.zip"
_M5 = "model5_results_20261119_1406.zip"
_M4 = "model4_results_20261201_1214.zip"

SOURCES: tuple[Source, ...] = (
    # Model 1: prostate outline (Medical Segmentation Decathlon) and five lesion folds (PI-CAI).
    Source(
        _M1,
        "gland_unet_final.keras",
        "0bd8938d36196b11501e30466ad57f42a91ac4eadb59ad11b842082c477743e3",
        "gland_unet.keras",
    ),
    Source(
        _M1,
        "lesion_unet_fold0.keras",
        "c589a7bec0aef8faa48a4188b570a5291e86fa34f0d5a9e6d6e2aefe58df2f1f",
        "lesion_unet_fold0.keras",
    ),
    Source(
        _M1,
        "lesion_unet_fold1.keras",
        "a4d463bb7e07937f71605458b2bd900b6a6080ab10427d53f4fba47b2145e41f",
        "lesion_unet_fold1.keras",
    ),
    Source(
        _M1,
        "lesion_unet_fold2.keras",
        "26a8eeb800193ec51baafbc7db10a023d9536169cbae69129af782bc69fa954d",
        "lesion_unet_fold2.keras",
    ),
    Source(
        _M1,
        "lesion_unet_fold3.keras",
        "f21038de165dc6ecb8cc5d6413f653e2dd3bbaa3c03f1cbfb068100aa1f770d5",
        "lesion_unet_fold3.keras",
    ),
    Source(
        _M1,
        "lesion_unet_fold4.keras",
        "44c25854c1fc024533f580314bed6457bb3890ac9a25943a3e24f1399f285aa2",
        "lesion_unet_fold4.keras",
    ),
    # Model 2: one ResNet-50 per fold, trained in mixed precision on a GPU.
    *(
        Source(
            _M2, f"resnet50_fold{fold}.keras", digest, f"resnet50_fold{fold}.keras", "keras-float32"
        )
        for fold, digest in enumerate(
            (
                "3deac9878958b9d501ed1b8d8552630c4fe4322dd0d87891490a157b6aa439f0",
                "81a8dec45879f85bd4c60c92b45df4d04c9390a7254f5232b013e2b3dee69295",
                "049148846c6405e35932b42d050321eb570d5a316255d16417ac4440b7fc4a87",
                "7762a19682c694cbb938dac1e2bcff2dd5ac32fb06ae05f430131e31a3087cd6",
                "7b9516a7707f0a51cf79a24288dc973151fd73dacb557745087e5c23a675065a",
            )
        )
    ),
    # Model 3: the ANN and its preprocessing (median imputer and scaler, saved by joblib).
    Source(
        _M3,
        "ann_final.keras",
        "989ccee2330439a0bb9afa97ecd713bb6d38f67c64238d33dc943b1e46c89550",
        "ann.keras",
    ),
    Source(
        _M3,
        "ann_preprocessing.joblib",
        "da793f26d6266441489a7120b3a4758bcb2bf4acf82675063bc092d546de7fac",
        "ann_preprocessing.json",
        "preprocessing-json",
    ),
    # Model 3 without PI-RADS (age, PSA, PSA density, volume), for patients without MRI and
    # as the fusion's `ann_prob_nomri`. Trained on the whole table with the same settings as
    # the full ANN by a cell added to the notebook, and downloaded loose on 2026-12-01.
    Source(
        "",
        "ann_nomri_final.keras",
        "f38a6c987c8497fc81ea15633aba37c2a25ecc1b1593b4900d3d79c1d2a60d29",
        "ann_nomri.keras",
    ),
    Source(
        "",
        "ann_nomri_preprocessing.joblib",
        "435757ad7002c1a39c3f5a55149ce4490461fe9c4a94816b5c63c9c03e84d3d8",
        "ann_nomri_preprocessing.json",
        "preprocessing-json",
    ),
    # Model 5: XGBoost's own JSON format (no pickle).
    Source(
        _M5,
        "xgb_fusion.json",
        "64a422db8391114d620191d42327792d7ad5f3ef02973ec18c1f73c5a6d7d068",
        "xgb_fusion.json",
    ),
    # Results, read only to write the evaluation files.
    Source(
        _M1_RESULTS,
        "model1_experiments.csv",
        "e9dedeebb59ae4b458036ad9acc037255b3f88738d8500ef99c67661ec50e79f",
    ),
    Source(
        _M2_RESULTS,
        "model2_results.json",
        "603280f63f01252961a7aa363d0750958308ae1825dab0a9cecc05df7ccf11ae",
    ),
    Source(
        _M2_RESULTS,
        "oof_resnet.csv",
        "c3b82a65dead5ffde234cce4cbec7e467fa607c6d415ed83972a678403f60ed7",
    ),
    Source(
        _M3,
        "model3_results.json",
        "0d253b048881f42775151e79cbd5f48ddf2825058b90d3ffa2837ffc1c2999b7",
    ),
    Source(_M3, "oof_ann.csv", "d646f25e1239aa2f0418f9635ae4e814b4e193f7ec6fad2f4e8bb584d36aee7d"),
    Source(
        _M5,
        "model5_results.json",
        "4fbb69d84a7e344f51c6085ceb38391b7aaf3ac6632681f61049755dbfec683f",
    ),
    Source(
        _M5,
        "model5_final_model.json",
        "67d9ffeb7aaad8d34822bab85d18f78361fa3452485a881868f5824b0895f3e9",
    ),
    Source(
        _M5, "oof_fusion.csv", "e9f59b84932c1656a7b9b6fc3c654d043ac8fa7883e024313a1f94702e7cb2ce"
    ),
    Source(
        _M5, "fusion_table.csv", "f651df97bc50de6e0a4273856853fec446e0c86e7d086ae27b2987a8b5b9d6f5"
    ),
    # Model 4: one attention-free MIL model per fold (EfficientNet-B0 tile encoder, mean
    # pooling, ordinal ISUP output), trained on the PANDA biopsy slides.
    *(
        Source(_M4, f"mil_fold{fold}.keras", digest, f"mil_fold{fold}.keras")
        for fold, digest in enumerate(
            (
                "9e2fd46154581b25e45dd60075e7a83a77112d0ece499aa91c433679e6381656",
                "8b485fca68ebee0e1a76d78860a4910ead8d6ed9806e66ff71b25c2c28be1c9c",
                "f7f2e9a12ae7392fa3bdb4f2a0b653e74c75bac781d12588f3e08695661cb36e",
                "4630fc5303b5c288900a54454f527da41ba2f60b410badb96bcb6681df9ddc8d",
                "75cd38855497fbbfcb3bd413d82730cdedfc64f16a955da7e4499cbec8a3d3dd",
            )
        )
    ),
    Source(
        _M4, "oof_panda.csv", "adf6c9c28efb63f0c5daefa590da1e959d13d25575c0f4eac0b90e38c55d0354"
    ),
    Source(
        _M4,
        "model4_results.json",
        "7876d5888efec9c1ee15881a35233d443deadfcac24a0527046dd394952aee0e",
    ),
    Source(
        _M4,
        "model4_experiments.csv",
        "da2f698e8539ffd41e3cff25cddb8ca6b1802d949531c2860bd2ec7e3bfe3382",
    ),
)

#: SHA-256 of every installed file. Filled in from a first install and checked on
#: every later one, so the conversions are known to give the same bytes each time.
INSTALLED: dict[str, str] = {
    "gland_unet.keras": "0bd8938d36196b11501e30466ad57f42a91ac4eadb59ad11b842082c477743e3",
    "lesion_unet_fold0.keras": "c589a7bec0aef8faa48a4188b570a5291e86fa34f0d5a9e6d6e2aefe58df2f1f",
    "lesion_unet_fold1.keras": "a4d463bb7e07937f71605458b2bd900b6a6080ab10427d53f4fba47b2145e41f",
    "lesion_unet_fold2.keras": "26a8eeb800193ec51baafbc7db10a023d9536169cbae69129af782bc69fa954d",
    "lesion_unet_fold3.keras": "f21038de165dc6ecb8cc5d6413f653e2dd3bbaa3c03f1cbfb068100aa1f770d5",
    "lesion_unet_fold4.keras": "44c25854c1fc024533f580314bed6457bb3890ac9a25943a3e24f1399f285aa2",
    "resnet50_fold0.keras": "69d43283a05f4ae6be36198338c96a956719bc0377caaea73048fbc561721ae6",
    "resnet50_fold1.keras": "60511549b047998cec96ab04f5178e7fe01359c20de7ce535e86498bd3b0b084",
    "resnet50_fold2.keras": "669a59be3554fedd4105fffabacbcba1c5fc79daa01796a208b629860255f298",
    "resnet50_fold3.keras": "6e14796771ce54f44eea51a0fd2f28edba306a7cfec33fd935bdc3f578babc85",
    "resnet50_fold4.keras": "bf07b2c093a40ce9f70d6c961e3f92e5778296152ccb9563f8d9a9f4728cc651",
    "ann.keras": "989ccee2330439a0bb9afa97ecd713bb6d38f67c64238d33dc943b1e46c89550",
    "ann_preprocessing.json": "e2cc98e6c38292a175c5101e3eca9e3641ecf42fe0c5614f72c2de1d34c0666c",
    "ann_nomri.keras": "f38a6c987c8497fc81ea15633aba37c2a25ecc1b1593b4900d3d79c1d2a60d29",
    "ann_nomri_preprocessing.json": (
        "138c36ece50952c2774dfb2544fc1970bb034723dc19308cac655f9a5e3301fa"
    ),
    "xgb_fusion.json": "64a422db8391114d620191d42327792d7ad5f3ef02973ec18c1f73c5a6d7d068",
    # Copied as they are, so the same sums as the sources.
    "mil_fold0.keras": "9e2fd46154581b25e45dd60075e7a83a77112d0ece499aa91c433679e6381656",
    "mil_fold1.keras": "8b485fca68ebee0e1a76d78860a4910ead8d6ed9806e66ff71b25c2c28be1c9c",
    "mil_fold2.keras": "f7f2e9a12ae7392fa3bdb4f2a0b653e74c75bac781d12588f3e08695661cb36e",
    "mil_fold3.keras": "4630fc5303b5c288900a54454f527da41ba2f60b410badb96bcb6681df9ddc8d",
    "mil_fold4.keras": "75cd38855497fbbfcb3bd413d82730cdedfc64f16a955da7e4499cbec8a3d3dd",
}

#: Version strings: training date and the experiment the owner chose.
VERSIONS: dict[str, str] = {
    "unet_segmentation": "picai-2026-11-18-e5",
    "resnet50_imaging": "picai-2026-11-19-e1",
    # The no-MRI ANN file was saved on 2026-12-01 from the same notebook and settings; its
    # cross-validation figures are already in this version's evaluation (`withoutMri`).
    "ann_clinical": "picai-2026-11-18-e5",
    "xgboost_fusion": "picai-2026-11-19-e2",
    "patch_cnn_mil_histopathology": "panda-2026-12-01-e2",
}

#: Whether the cross-validation cut-offs (fusion.THRESHOLD_*) fit the installed fusion
#: file. The file of 2026-11-19 stopped training at 18 trees, because the final fit
#: kept 15% of the exams aside for early stopping; the cross-validation folds used about
#: 183. Its scores are squeezed into the bands below (lowest and highest score of the
#: 1,500 training exams) and both cut-offs fall below every score, so a comparison with
#: them would call every patient "above". Re-check both whenever the file changes:
#: test_research recomputes them from fusion_table.csv.
FUSION_CUTOFFS_FIT = False
FUSION_TRAINING_BANDS = {"with_mri": (0.318, 0.626), "without_mri": (0.442, 0.570)}
FUSION_CV_TREES = 183

FOLDS = 5
GLAND_MODEL = "gland_unet.keras"
LESION_MODELS = tuple(f"lesion_unet_fold{f}.keras" for f in range(FOLDS))
RESNET_MODELS = tuple(f"resnet50_fold{f}.keras" for f in range(FOLDS))
ANN_MODEL = "ann.keras"
ANN_PREPROCESSING = "ann_preprocessing.json"
ANN_NOMRI_MODEL = "ann_nomri.keras"
ANN_NOMRI_PREPROCESSING = "ann_nomri_preprocessing.json"
FUSION_MODEL = "xgb_fusion.json"
MIL_MODELS = tuple(f"mil_fold{f}.keras" for f in range(FOLDS))
