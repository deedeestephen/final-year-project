"""The interface every model module implements (proposal §3.3.3 modules 1-5).

A real research model and a development mock are interchangeable behind this
interface; the model router never needs to know which one it is talking to,
but every result says which it was (`ModelInfo.provenance`).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from app.contract import InferenceInputs, InferenceRequest, ModelInfo


@dataclass(frozen=True)
class ModuleOutput:
    probability: float | None = None
    gleason_grade_group: int | None = None
    segmentation_mask_key: str | None = None
    #: Named results the fusion model and the report use, e.g. a lesion volume.
    values: Mapping[str, float] = field(default_factory=dict)
    #: Plain-language notes for the report, e.g. which inputs were missing.
    notes: tuple[str, ...] = ()


class ModuleSkippedError(Exception):
    """A module found while running that it cannot give a result; the message is the
    reason shown in the report (for example: the prostate was not found)."""


@dataclass
class InferenceContext:
    """What one analysis carries besides the request: the uploaded files (MRI volumes,
    slides) saved on disk for the length of the analysis, by storage key, and work shared
    between modules (the prepared MRI exam)."""

    files: Mapping[str, Path] = field(default_factory=dict)
    shared: dict[str, Any] = field(default_factory=dict)


class ModelProvider(Protocol):
    #: Stable module name used in `modulesUsed`, `modulesSkipped` and `modelVersions`.
    module: str
    info: ModelInfo

    def unavailable_reason(self, inputs: InferenceInputs) -> str | None:
        """Why this module cannot run on these inputs, or None when it can."""
        ...

    def run(
        self,
        request: InferenceRequest,
        upstream: dict[str, ModuleOutput],
        context: InferenceContext,
    ) -> ModuleOutput:
        """Runs the module. `upstream` holds the outputs of modules that already ran.
        May raise ModuleSkippedError with the reason."""
        ...
