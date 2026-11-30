"""Grad-CAM for Model 2 (ResNet-50), as in the owner's notebook (model2 cell 48).

The gradient of the slice score with respect to the last convolution block
(`conv5_block3_out`) weights its feature maps; their positive sum is the heatmap. It is
computed on the exam's most suspicious slice for each fold model, normalised, and
averaged, then drawn over the T2W image as a PNG. It shows where the network looked,
not where cancer is.
"""

import base64
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

LAYER = "conv5_block3_out"
#: Width and height of the picture sent to the app.
SIZE = 384


def _heatmap(model: Any, image: np.ndarray, cache: dict[int, Any]) -> np.ndarray:
    """One fold model's Grad-CAM for one slice (height x width x 3), from 0 to 1."""
    import torch
    import torch.nn.functional as functional

    from app.research.runtime import _keras

    keras = _keras()
    key = id(model)
    if key not in cache:
        cache[key] = keras.Model(model.inputs, [model.get_layer(LAYER).output, model.outputs[0]])
    sub = cache[key]
    x = torch.from_numpy(image[None].astype(np.float32))
    with torch.enable_grad():
        conv, pred = sub(x, training=False)
        conv = conv[0] if isinstance(conv, (list, tuple)) else conv
        pred = pred[0] if isinstance(pred, (list, tuple)) else pred
        (grads,) = torch.autograd.grad(pred[:, 0].sum(), conv)
    weights = grads.float().mean(dim=(1, 2))  # one weight per feature map
    cam = torch.relu((conv[0].float() * weights[0]).sum(dim=-1)).detach()
    cam = functional.interpolate(
        cam[None, None], size=image.shape[:2], mode="bilinear", align_corners=False
    )[0, 0]
    peak = float(cam.max())
    return np.asarray(cam.detach().numpy() / (peak + 1e-8), dtype=np.float32)


def heatmap(models: list[Any], image: np.ndarray) -> np.ndarray:
    """The mean of the fold models' heatmaps for one slice, scaled so its strongest
    area is 1 (each fold model's map is, before averaging)."""
    cache: dict[int, Any] = {}
    mean = np.mean([_heatmap(m, image, cache) for m in models], axis=0)
    return np.asarray(mean / (float(mean.max()) + 1e-8), dtype=np.float32)


def _colour(heat: np.ndarray) -> np.ndarray:
    """A dark-red-to-yellow scale (0 to 1 becomes RGB)."""
    r = np.clip(heat * 2.0, 0, 1)
    g = np.clip(heat * 2.0 - 1.0, 0, 1)
    b = np.zeros_like(heat)
    return np.stack([r, g, b], -1)


def overlay_png(t2: np.ndarray, heat: np.ndarray) -> bytes:
    """The T2W slice in grey with the heatmap over it, as PNG bytes."""
    import SimpleITK as sitk

    grey = np.clip((t2 + 2.5) / 5.0, 0, 1)  # standardised values to 0..1
    alpha = np.clip(heat, 0, 1)[..., None] * 0.55
    rgb = grey[..., None] * (1 - alpha) + _colour(heat) * alpha
    scale = max(1, SIZE // rgb.shape[0])
    rgb = np.repeat(np.repeat(rgb, scale, axis=0), scale, axis=1)
    pixels = (rgb * 255).round().astype(np.uint8)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "gradcam.png"
        sitk.WriteImage(sitk.GetImageFromArray(pixels, isVector=True), str(path))
        return path.read_bytes()


def gradcam_png_base64(models: list[Any], image: np.ndarray) -> str:
    """The heatmap picture for one slice of the prepared exam (192 x 192 x 3)."""
    return base64.b64encode(overlay_png(image[..., 0], heatmap(models, image))).decode()
