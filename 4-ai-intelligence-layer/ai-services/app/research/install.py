"""Installs the owner's trained models into models/research (ADR-015).

    python -m app.research.install ["C:/Users/<you>/Downloads/AI Models"]

Reads the zip files downloaded from the Kaggle notebooks, checks every file against
the SHA-256 sum pinned in `catalog.py`, and writes:

- the Keras models, as they are, except the ResNet-50 files, which are re-saved to
  compute in float32 (they were trained in mixed precision on a GPU; the weights are
  the same);
- the ANN preprocessing as plain JSON (medians and scaling), so the service never
  unpickles anything. The pickle is opened once, here, with an unpickler that only
  accepts the scikit-learn and NumPy classes it is known to contain.

Needs the research extra: pip install -e ".[research]".
"""

import hashlib
import io
import json
import shutil
import sys
import tempfile
import warnings
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Any

from app.research.catalog import INSTALLED, RESEARCH_DIR, SOURCES, Source

DEFAULT_SOURCE_DIR = Path.home() / "Downloads" / "AI Models"

#: A fixed time for every file inside a re-saved .keras file, so each install
#: writes the same bytes (and the same SHA-256 sum).
_ZIP_TIME = (2026, 1, 1, 0, 0, 0)


class InstallError(Exception):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


@contextmanager
def open_source(source_dir: Path, source: Source) -> Iterator[IO[bytes]]:
    """Opens a source file, inside its zip file or loose in the folder."""
    if not source.archive:
        with (source_dir / source.member).open("rb") as fh:
            yield fh
        return
    archive = source_dir / source.archive
    if not archive.is_file():
        raise InstallError(f"{archive} is missing")
    with zipfile.ZipFile(archive) as zf, zf.open(source.member) as fh:
        yield fh


def read_verified(source_dir: Path, source: Source, target: Path) -> None:
    """Copies a source file to `target`, refusing it when its SHA-256 sum differs."""
    digest = hashlib.sha256()
    with open_source(source_dir, source) as src, target.open("wb") as dst:
        for block in iter(lambda: src.read(1 << 20), b""):
            digest.update(block)
            dst.write(block)
    if digest.hexdigest() != source.sha256:
        target.unlink()
        raise InstallError(
            f"{source.archive or source_dir}/{source.member} is not the file this version "
            f"was built for (SHA-256 {digest.hexdigest()}, expected {source.sha256})"
        )


def source_bytes(source_dir: Path, source: Source) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "source"
        read_verified(source_dir, source, path)
        return path.read_bytes()


# --- conversions -----------------------------------------------------------------


def _float32_policies(node: Any) -> Any:
    """The same model configuration, with every mixed-precision policy made float32."""
    if isinstance(node, dict):
        if node.get("class_name") == "DTypePolicy" and isinstance(node.get("config"), dict):
            if node["config"].get("name") == "mixed_float16":
                return {**node, "config": {**node["config"], "name": "float32"}}
        return {key: _float32_policies(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_float32_policies(value) for value in node]
    return node


def keras_float32(original: Path, target: Path) -> None:
    """Re-saves a .keras file so every layer computes in float32. Only config.json
    changes; the weights file is copied byte for byte."""
    with zipfile.ZipFile(original) as src, zipfile.ZipFile(target, "w") as dst:
        for info in src.infolist():
            data = src.read(info)
            if info.filename == "config.json":
                config = _float32_policies(json.loads(data))
                data = json.dumps(config, sort_keys=True).encode()
            out = zipfile.ZipInfo(info.filename, date_time=_ZIP_TIME)
            out.compress_type = info.compress_type
            dst.writestr(out, data)


#: The only classes the ANN preprocessing pickle may contain.
_ALLOWED_CLASSES = {
    ("sklearn.impute._base", "SimpleImputer"),
    ("sklearn.preprocessing._data", "StandardScaler"),
    ("joblib.numpy_pickle", "NumpyArrayWrapper"),
    ("numpy", "ndarray"),
    ("numpy", "dtype"),
    ("numpy._core.multiarray", "_reconstruct"),
    ("numpy._core.multiarray", "scalar"),
    ("numpy.core.multiarray", "_reconstruct"),
    ("numpy.core.multiarray", "scalar"),
}


def load_preprocessing_pickle(data: bytes) -> dict[str, Any]:
    """Opens the joblib file with an unpickler that refuses every other class, so a
    tampered file cannot run code. Needs scikit-learn and joblib."""
    from joblib.numpy_pickle import NumpyUnpickler  # type: ignore[import-untyped]

    class AllowListUnpickler(NumpyUnpickler):  # type: ignore[misc]
        def find_class(self, module: str, name: str) -> Any:
            if (module, name) not in _ALLOWED_CLASSES:
                raise InstallError(f"the preprocessing file contains {module}.{name}")
            return super().find_class(module, name)

    unpickler = AllowListUnpickler("ann_preprocessing.joblib", io.BytesIO(data), True)
    with warnings.catch_warnings():
        # Saved by scikit-learn 1.6.1 on Kaggle. Only the fitted arrays are read
        # (medians, means, scales), and tests check them against a scikit-learn transform.
        warnings.simplefilter("ignore")
        obj = unpickler.load()
    if not isinstance(obj, dict):
        raise InstallError("the preprocessing file is not a dictionary")
    return obj


def preprocessing_json(data: bytes) -> bytes:
    """The median imputer and the scaler as plain numbers."""
    obj = load_preprocessing_pickle(data)
    imputer, scaler, features = obj["imputer"], obj["scaler"], list(obj["features"])
    if imputer.strategy != "median" or not (scaler.with_mean and scaler.with_std):
        raise InstallError("unexpected preprocessing settings")
    if list(imputer.feature_names_in_) != features:
        raise InstallError("the imputer's features differ from the feature list")
    medians = [float(v) for v in imputer.statistics_]
    means = [float(v) for v in scaler.mean_]
    scales = [float(v) for v in scaler.scale_]
    if not len(features) == len(medians) == len(means) == len(scales):
        raise InstallError("the preprocessing arrays have different lengths")
    doc = {"features": features, "medians": medians, "means": means, "scales": scales}
    return (json.dumps(doc, indent=2) + "\n").encode()


# --- install ---------------------------------------------------------------------


def install(
    source_dir: Path = DEFAULT_SOURCE_DIR, target_dir: Path = RESEARCH_DIR
) -> dict[str, str]:
    """Installs every model file; returns the SHA-256 sum of each installed file."""
    target_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}
    with tempfile.TemporaryDirectory(dir=target_dir) as tmp:
        for source in SOURCES:
            if not source.installed:
                continue
            final = target_dir / source.installed
            staged = Path(tmp) / source.installed
            original = Path(tmp) / f"original-{source.installed}"
            print(f"  {source.member} ...", flush=True)
            read_verified(source_dir, source, original)
            if source.conversion == "copy":
                original.replace(staged)
            elif source.conversion == "keras-float32":
                keras_float32(original, staged)
            else:
                staged.write_bytes(preprocessing_json(original.read_bytes()))
            digest = sha256_file(staged)
            pinned = INSTALLED.get(source.installed)
            if pinned is not None and pinned != digest:
                raise InstallError(
                    f"{source.installed} came out different from the pinned file "
                    f"(SHA-256 {digest}, expected {pinned})"
                )
            shutil.move(staged, final)
            written[source.installed] = digest
    return written


def main(argv: list[str]) -> int:
    source_dir = Path(argv[1]) if len(argv) > 1 else DEFAULT_SOURCE_DIR
    target_dir = Path(argv[2]) if len(argv) > 2 else RESEARCH_DIR
    print(f"Installing the research models from {source_dir} into {target_dir}")
    try:
        written = install(source_dir, target_dir)
    except InstallError as err:
        print(f"Not installed: {err}", file=sys.stderr)
        return 1
    unpinned = {name: d for name, d in written.items() if name not in INSTALLED}
    print(f"Installed {len(written)} files.")
    if unpinned:
        print("Not pinned yet (add to INSTALLED in catalog.py):")
        for name, digest in unpinned.items():
            print(f'    "{name}": "{digest}",')
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
