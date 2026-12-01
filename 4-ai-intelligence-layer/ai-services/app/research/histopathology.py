"""Model 4: grading a biopsy slide, the same way as the owner's notebook.

`model4-cnn.ipynb` cells 16-18, 26 and 27: the slide is read at level 1 (the 4x smaller
copy every PANDA slide stores), padded with white to whole 256 x 256 tiles and cut up;
a pixel is tissue when its darkest channel is below 220, and the 16 tiles with the most
tissue are kept (white tiles fill up a very small biopsy). Tiles with more than 10%
tissue are colour-normalised with Macenko's method to the notebook's reference. The 16
tiles were stored as one 1024 x 1024 JPEG (quality 90) before training, so they go
through the same compression here. The five sigmoid outputs are an ordinal grade: the
ISUP grade group is how many are above 0.5, and the second is the chance of grade group
2 or higher.
"""

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

LEVEL, TILE, N_TILES = 1, 256, 16
#: Slides graded per analysis, and the largest slide file accepted.
MAX_SLIDES = 2
MAX_SLIDE_BYTES = 2 * 1024 * 1024 * 1024
SIDE = 4  # the 16 tiles as a 4 x 4 mosaic
TISSUE_BELOW = 220
NORMALISE_ABOVE = 0.1
JPEG_QUALITY = 90
#: The level read must fit in memory (about 1 GB of RGB).
MAX_LEVEL_PIXELS = 350_000_000

HE_REF = np.array([[0.5626, 0.2159], [0.7201, 0.8012], [0.4062, 0.5581]])
MAXC_REF = np.array([1.9705, 1.0308])


class SlideError(Exception):
    """The slide cannot be graded; the message says why, in plain words."""


def read_level(path: Path) -> np.ndarray:
    """The slide's level-1 image as RGB (the smallest level when it has fewer)."""
    import tifffile

    try:
        with tifffile.TiffFile(path) as tif:
            levels = tif.series[0].levels
            level = levels[min(LEVEL, len(levels) - 1)]
            shape = level.shape
            if len(shape) != 3 or shape[-1] not in (3, 4):
                raise SlideError("The slide is not an RGB image")
            if shape[0] * shape[1] > MAX_LEVEL_PIXELS:
                raise SlideError("The slide is too large at the resolution the model needs")
            image = level.asarray()[..., :3]
    except SlideError:
        raise
    except Exception as err:  # noqa: BLE001 - any decoding failure means "cannot read"
        raise SlideError("The slide file could not be read") from err
    return np.ascontiguousarray(image, dtype=np.uint8)


def get_tiles(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The notebook's get_tiles, from an image already read: the 16 tiles with the most
    tissue, and the share of tissue in each."""
    h, w = img.shape[:2]
    img = np.pad(img, [[0, (-h) % TILE], [0, (-w) % TILE], [0, 0]], constant_values=255)
    t = (
        img.reshape(img.shape[0] // TILE, TILE, img.shape[1] // TILE, TILE, 3)
        .swapaxes(1, 2)
        .reshape(-1, TILE, TILE, 3)
    )
    tissue = (t.min(axis=-1) < TISSUE_BELOW).mean(axis=(1, 2))
    order = np.argsort(-tissue)[:N_TILES]
    tiles, frac = t[order], tissue[order]
    if len(tiles) < N_TILES:
        tiles = np.concatenate(
            [tiles, np.full((N_TILES - len(tiles), TILE, TILE, 3), 255, np.uint8)]
        )
        frac = np.concatenate([frac, np.zeros(N_TILES - len(frac))])
    return tiles, frac


def macenko(img: np.ndarray, io_: float = 240, alpha: float = 1, beta: float = 0.15) -> np.ndarray:
    """The notebook's Macenko stain normalisation, unchanged."""
    try:
        od = -np.log((img.reshape(-1, 3).astype(np.float64) + 1) / io_)
        tissue = od[(od > beta).all(axis=1)]
        if len(tissue) < 500:
            return img
        _, vecs = np.linalg.eigh(np.cov(tissue.T))
        e = vecs[:, [1, 2]]
        phi = np.arctan2((tissue @ e)[:, 1], (tissue @ e)[:, 0])
        a, b = np.percentile(phi, alpha), np.percentile(phi, 100 - alpha)
        v1, v2 = e @ [np.cos(a), np.sin(a)], e @ [np.cos(b), np.sin(b)]
        he = np.array([v1, v2]).T if v1[0] > v2[0] else np.array([v2, v1]).T
        c = np.linalg.lstsq(he, od.T, rcond=None)[0]
        c *= (MAXC_REF / np.maximum(np.percentile(c, 99, axis=1), 1e-6))[:, None]
        out = np.clip((io_ * np.exp(-HE_REF @ c)).T.reshape(img.shape), 0, 255)
        return np.asarray(out, dtype=np.uint8)
    except Exception:  # noqa: BLE001 - as in the notebook: keep the tile as it is
        return img


def through_jpeg(tiles: np.ndarray) -> np.ndarray:
    """The 16 tiles as the notebook stored them: a 4 x 4 mosaic saved as JPEG (quality
    90) and read back, so the model sees the same compression it was trained on."""
    from PIL import Image

    mosaic = (
        tiles.reshape(SIDE, SIDE, TILE, TILE, 3).swapaxes(1, 2).reshape(SIDE * TILE, SIDE * TILE, 3)
    )
    buffer = io.BytesIO()
    Image.fromarray(mosaic).save(buffer, format="JPEG", quality=JPEG_QUALITY)
    buffer.seek(0)
    m = np.asarray(Image.open(buffer).convert("RGB"))
    return m.reshape(SIDE, TILE, SIDE, TILE, 3).swapaxes(1, 2).reshape(-1, TILE, TILE, 3)


@dataclass(frozen=True)
class PreparedSlide:
    #: (16, 256, 256, 3) float32 pixels from 0 to 255 (the encoder scales them itself).
    tiles: np.ndarray
    tissue_tiles: int
    mean_tissue: float


def prepare_slide(path: Path) -> PreparedSlide:
    tiles, frac = get_tiles(read_level(path))
    if int((frac > NORMALISE_ABOVE).sum()) < 2:
        # The notebook left out slides with fewer than 2 tissue tiles.
        raise SlideError("The slide has too little tissue to grade")
    tiles = np.stack(
        [macenko(t) if f > NORMALISE_ABOVE else t for t, f in zip(tiles, frac, strict=True)]
    )
    return PreparedSlide(
        tiles=through_jpeg(tiles).astype(np.float32),
        tissue_tiles=int((frac > NORMALISE_ABOVE).sum()),
        mean_tissue=float(frac.mean()),
    )


@dataclass(frozen=True)
class SlideGrade:
    isup: int
    #: Chance of ISUP grade group 2 or higher (clinically significant cancer).
    p_significant: float
    outputs: tuple[float, ...]


def grade(models: list[Any], slide: PreparedSlide) -> SlideGrade:
    """The five fold models' outputs averaged, then decoded as the notebook's decode()."""
    from app.research.runtime import predict

    outputs = np.mean([predict(m, slide.tiles[None], batch_size=1)[0] for m in models], axis=0)
    return SlideGrade(
        isup=int((outputs > 0.5).sum()),
        p_significant=float(outputs[1]),
        outputs=tuple(round(float(o), 4) for o in outputs),
    )
