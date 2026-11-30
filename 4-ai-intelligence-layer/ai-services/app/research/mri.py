"""MRI preparation for Models 1 and 2, the same way as the owner's notebooks.

`model-1.ipynb` cells 12, 31 and 55 (and the same cells in Model 2): each scan is
turned to one orientation (LPS); T2W is resampled to 0.5 x 0.5 x 3 mm; ADC and the
high b-value DWI are resampled onto the T2W grid; each is clipped to its 1st-99th
percentile and standardised; the slices that hold the prostate (plus one either
side) are kept and cut to 192 x 192 around the prostate's centre. The three scans
become the three channels the networks see.

In training the prostate outline came with the data (PI-CAI's AI outlines). For a
new exam it comes from the owner's prostate U-Net (`gland_unet.keras`), run as it
was trained: on a 256 x 256 square in the middle of each T2W slice.
"""

import math
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

SPACING = (0.5, 0.5, 3.0)
CROP = 192
GLAND_SIZE = 256
#: One voxel after resampling, in mL (0.5 x 0.5 x 3 mm).
VOXEL_ML = SPACING[0] * SPACING[1] * SPACING[2] / 1000

#: The MRI sequences an exam needs, in channel order.
SEQUENCES = ("T2W", "ADC", "DWI_HBV")

MAX_FILE_BYTES = 256 * 1024 * 1024
MAX_VOXELS = 150_000_000
MAX_SIDE = 2048


class ExamError(Exception):
    """The volumes cannot be analysed; the message says why, in plain words."""


# --- reading uploaded volumes safely ---------------------------------------------

_MHA_HEADER = re.compile(rb"^(ObjectType|NDims)\s*=", re.MULTILINE)


def volume_suffix(data: bytes) -> str:
    """The file type from its first bytes: MetaImage (.mha) or NIfTI (.nii / .nii.gz)."""
    if data[:2] == b"\x1f\x8b":
        return ".nii.gz"
    if len(data) >= 348 and data[344:348] in (b"n+1\x00", b"n+2\x00"):
        return ".nii"
    if _MHA_HEADER.search(data[:4096]):
        return ".mha"
    raise ExamError("The file is not a MetaImage (.mha) or NIfTI (.nii, .nii.gz) volume")


def _check_mha_header(data: bytes) -> None:
    """A .mha header may point at another file on disk (ElementDataFile); only
    self-contained files are accepted."""
    match = re.search(rb"^ElementDataFile\s*=\s*(\S+)", data[:65536], re.MULTILINE)
    if match is None or match.group(1) != b"LOCAL":
        raise ExamError("Only self-contained .mha files are accepted (ElementDataFile = LOCAL)")


def read_volume(data: bytes) -> Any:
    """A SimpleITK image from the bytes of one uploaded volume."""
    import SimpleITK as sitk

    if len(data) > MAX_FILE_BYTES:
        raise ExamError("The volume is larger than 256 MB")
    suffix = volume_suffix(data)
    if suffix == ".mha":
        _check_mha_header(data)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"volume{suffix}"
        path.write_bytes(data)
        reader = sitk.ImageFileReader()
        reader.SetFileName(str(path))
        try:
            reader.ReadImageInformation()
        except RuntimeError as err:
            raise ExamError("The volume could not be read") from err
        size = reader.GetSize()
        if len(size) not in (3, 4) or any(s < 1 or s > MAX_SIDE for s in size[:3]):
            raise ExamError("The volume must be 3-D (or 4-D), at most 2048 voxels per side")
        if math.prod(size) > MAX_VOXELS:
            raise ExamError("The volume has too many voxels")
        if any(not (0 < s < 50) for s in reader.GetSpacing()[:3]):
            raise ExamError("The volume's voxel size is not plausible")
        try:
            return reader.Execute()
        except RuntimeError as err:
            raise ExamError("The volume could not be read") from err


# --- the notebooks' functions (model-1.ipynb cell 12, model 1 cells 55 and 79) ---


def read_mri(img: Any, channel: int = 0) -> Any:
    """Turn a scan to one fixed orientation. 4-D files: keep one channel."""
    import SimpleITK as sitk

    if img.GetDimension() == 4:
        size = list(img.GetSize())
        size[3] = 0
        img = sitk.Extract(img, size, [0, 0, 0, channel])
    return sitk.DICOMOrient(img, "LPS")


def resample(
    img: Any,
    spacing: tuple[float | None, ...] = SPACING,
    ref: Any = None,
    is_mask: bool = False,
) -> Any:
    """Resize to a fixed voxel size, or copy the grid of another scan (ref)."""
    import SimpleITK as sitk

    interp = sitk.sitkNearestNeighbor if is_mask else sitk.sitkLinear
    if ref is not None:
        return sitk.Resample(img, ref, sitk.Transform(), interp, 0)
    spacing = tuple(s if s else img.GetSpacing()[i] for i, s in enumerate(spacing))
    size = [
        int(round(n * s / t))
        for n, s, t in zip(img.GetSize(), img.GetSpacing(), spacing, strict=True)
    ]
    return sitk.Resample(
        img,
        size,
        sitk.Transform(),
        interp,
        img.GetOrigin(),
        spacing,
        img.GetDirection(),
        0,
        img.GetPixelID(),
    )


def zscore(a: np.ndarray) -> np.ndarray:
    """Cut extreme brightness (1st to 99th percentile), then mean 0 and spread 1."""
    a = a.astype(np.float32)
    lo, hi = np.percentile(a, [1, 99])
    a = np.clip(a, lo, hi)
    return (a - a.mean()) / (a.std() + 1e-8)


def crop_xy(arr: np.ndarray, cy: int, cx: int, size: int, fill: float = 0) -> np.ndarray:
    """Cut a size x size square around (cy, cx) from every slice; pads at the edge."""
    h = size // 2
    pad = [(0, 0), (h, h), (h, h)] + [(0, 0)] * (arr.ndim - 3)
    return np.pad(arr, pad, constant_values=fill)[:, cy : cy + size, cx : cx + size]


def as3(x: np.ndarray) -> np.ndarray:
    """One channel becomes three (the U-Nets were built on ImageNet's RGB ResNet)."""
    x = np.asarray(x, np.float32)
    return np.repeat(x[..., None], 3, -1) if x.ndim == 3 else x


def largest_component(mask: np.ndarray) -> np.ndarray:
    from scipy import ndimage  # type: ignore[import-untyped]

    lab, n = ndimage.label(mask)
    if n <= 1:
        return mask.astype(bool)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    return np.asarray(lab == (int(np.argmax(sizes)) + 1))


# --- one exam --------------------------------------------------------------------


@dataclass(frozen=True)
class PreparedExam:
    #: The network input: (slices, 192, 192, 3), rounded through float16 as in training.
    x: np.ndarray
    #: The prostate outline on the same slices: (slices, 192, 192), 0 or 1.
    gland: np.ndarray
    gland_ml: float


def standardised_volume(t2w: Any, adc: Any, hbv: Any) -> np.ndarray:
    """(slices, rows, columns, 3): T2W, ADC and DWI on the T2W grid, standardised."""
    import SimpleITK as sitk

    t2 = resample(read_mri(t2w))
    channels = [t2, resample(read_mri(adc), ref=t2), resample(read_mri(hbv), ref=t2)]
    return np.stack([zscore(sitk.GetArrayFromImage(c)) for c in channels], -1)


def gland_mask(t2_standardised: np.ndarray, gland_model: Any) -> np.ndarray:
    """The prostate outline from the T2W channel: the 256 x 256 square in the middle of
    each slice, as the prostate U-Net was trained, then the largest connected part."""
    from app.research.runtime import predict

    a = t2_standardised
    cy, cx = a.shape[1] // 2, a.shape[2] // 2
    square = crop_xy(a, cy, cx, GLAND_SIZE, fill=float(a.min()))
    prob = predict(gland_model, as3(square))[..., 0]
    padded = np.zeros((a.shape[0], a.shape[1] + GLAND_SIZE, a.shape[2] + GLAND_SIZE), bool)
    h = GLAND_SIZE // 2
    padded[:, cy : cy + GLAND_SIZE, cx : cx + GLAND_SIZE] = prob > 0.5
    mask = padded[:, h : h + a.shape[1], h : h + a.shape[2]]
    return largest_component(mask)


def prepare(volume: np.ndarray, gland: np.ndarray) -> PreparedExam:
    """Slices with prostate (plus one either side), cut to 192 x 192 round its centre."""
    if not gland.any():
        raise ExamError("The prostate could not be found on the T2W scan")
    zs = np.where(gland.any((1, 2)))[0]
    z0, z1 = max(int(zs[0]) - 1, 0), min(int(zs[-1]) + 2, len(gland))
    cy, cx = (int(round(float(c))) for c in np.argwhere(gland).mean(0)[1:])
    x = crop_xy(volume[z0:z1], cy, cx, CROP).astype(np.float16).astype(np.float32)
    g = crop_xy(gland[z0:z1].astype(np.uint8), cy, cx, CROP)
    return PreparedExam(x=x, gland=g, gland_ml=float(gland.sum() * VOXEL_ML))


# --- the two models on a prepared exam ---------------------------------------------


def lesion_scores(exam: PreparedExam, lesion_models: list[Any]) -> tuple[float, float, np.ndarray]:
    """Model 1: the lesion probability inside the prostate, averaged over the fold
    models. Returns the highest probability, the volume above 0.5 in mL, and the map."""
    from app.research.runtime import predict

    maps = [predict(m, exam.x)[..., 0] for m in lesion_models]
    prob = np.mean(maps, axis=0) * exam.gland
    return float(prob.max()), float((prob > 0.5).sum() * VOXEL_ML), prob


def image_scores(exam: PreparedExam, resnet_models: list[Any], top_k: int = 3) -> tuple[float, int]:
    """Model 2: per fold model, the exam score is the mean of its 3 most suspicious
    slices; the result is the mean over the fold models. Also returns the slice that
    scored highest on average (for Grad-CAM)."""
    from app.research.runtime import predict

    per_slice = np.stack([predict(m, exam.x).reshape(-1) for m in resnet_models])
    exam_scores = [float(np.sort(p)[-top_k:].mean()) for p in per_slice]
    return float(np.mean(exam_scores)), int(np.argmax(per_slice.mean(0)))
