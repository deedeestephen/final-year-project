"""Loading the research models: each file is checked against its pinned SHA-256 sum
first, Keras runs on PyTorch (processor only), and only one analysis runs at a time
so the models never compete for memory or processor threads."""

import hashlib
import os
import threading
from functools import cache
from pathlib import Path
from typing import Any

from app.research.catalog import INSTALLED, RESEARCH_DIR

#: Analyses are serialised: one exam already keeps several cores busy for a minute.
INFERENCE_LOCK = threading.Lock()


class ModelFileError(Exception):
    """A model file is missing or is not the pinned file."""


def research_dir() -> Path:
    configured = os.environ.get("AI_RESEARCH_MODELS_DIR", "").strip()
    return Path(configured) if configured else RESEARCH_DIR


def is_installed(*names: str, base: Path | None = None) -> bool:
    folder = base or research_dir()
    return all((folder / name).is_file() for name in names)


_verified: dict[Path, str] = {}
_verify_lock = threading.Lock()


def verified_path(name: str, base: Path | None = None) -> Path:
    """The path of an installed file, after checking its SHA-256 sum (once per process)."""
    path = (base or research_dir()) / name
    expected = INSTALLED.get(name)
    if expected is None:
        raise ModelFileError(f"{name} has no pinned SHA-256 sum")
    with _verify_lock:
        if _verified.get(path) == expected:
            return path
        if not path.is_file():
            raise ModelFileError(f"{name} is not installed")
        digest = hashlib.sha256()
        with path.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise ModelFileError(f"{name} is not the pinned file; run the installer again")
        _verified[path] = expected
        return path


@cache
def _keras() -> Any:
    """Keras on PyTorch, imported only when a research model is first needed."""
    os.environ.setdefault("KERAS_BACKEND", "torch")
    import keras  # type: ignore[import-untyped]
    import torch

    # Half the processor for the models; the rest stays free for the chat and the API.
    torch.set_num_threads(max(1, (os.cpu_count() or 2) // 2))
    if keras.backend.backend() != "torch":
        raise ModelFileError(f"Keras uses {keras.backend.backend()}, expected torch")
    return keras


_models: dict[Path, Any] = {}
_load_lock = threading.Lock()


def keras_model(name: str, base: Path | None = None) -> Any:
    """A Keras model, loaded once. Safe mode refuses any saved Python code."""
    path = verified_path(name, base)
    with _load_lock:
        if path not in _models:
            _models[path] = _keras().saving.load_model(str(path), compile=False, safe_mode=True)
        return _models[path]


def predict(model: Any, batch: Any, batch_size: int = 8) -> Any:
    """Runs a model on a NumPy batch, a few slices at a time to bound memory."""
    import numpy as np

    return np.asarray(model.predict(batch, batch_size=batch_size, verbose=0), dtype=np.float32)
