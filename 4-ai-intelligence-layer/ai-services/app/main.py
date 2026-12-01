import logging
import os
import tempfile
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.auth import require_service_token
from app.chat import embeddings
from app.chat.answer import (
    ChatAnswerRequest,
    ChatAnswerResult,
    LanguageNotAvailableError,
    answer,
)
from app.chat.generate import ClaudeWriter
from app.chat.kb import KnowledgeBase, KnowledgeBaseError, default_knowledge_base
from app.chat.meaning import MeaningIndex, MeaningLoader
from app.config import Settings, get_settings
from app.contract import InferenceRequest, InferenceResult, ModelInfo
from app.research.histopathology import MAX_SLIDE_BYTES, MAX_SLIDES
from app.research.mri import MAX_FILE_BYTES, SEQUENCES
from app.research.runtime import INFERENCE_LOCK
from app.router import InsufficientInputsError, ModelRouter, default_router

SERVICE_NAME = "pca-mhealth-ai-services"
log = logging.getLogger("uvicorn.error")

#: The meaning search's index, built in the background (ADR-013).
meaning_loader = MeaningLoader()


def start_meaning_search(settings: Settings) -> threading.Thread | None:
    """Starts building the meaning index, unless it is switched off or the
    models are not downloaded (then the chat uses keywords only)."""
    if settings.chat_retrieval == "keywords":
        return None
    base = Path(settings.chat_models_dir) if settings.chat_models_dir else embeddings.MODELS_DIR
    if not embeddings.is_installed(base):
        meaning_loader.state = "models not downloaded"
        if settings.chat_retrieval == "meaning":
            log.warning(
                "Meaning search is off: the MedCPT models are not in %s. "
                "Download them with: python -m app.chat.embeddings download",
                base,
            )
        return None
    slots = settings.chat_meaning_slots or max(1, (os.cpu_count() or 1) * 3 // 4)

    def build(kb: KnowledgeBase) -> MeaningIndex:
        index = MeaningIndex.build(
            kb, base, slots=slots, wait_s=settings.chat_meaning_wait_ms / 1000
        )
        # The index file is built with every thread; questions then use one each.
        embeddings.one_thread_per_question()
        return index

    return meaning_loader.start(default_knowledge_base, build)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    start_meaning_search(get_settings())
    yield


app = FastAPI(
    title="PCa mHealth AI Services",
    version="0.1.0",
    description=(
        "AI Intelligence Layer (L4). Research prototype. No output is a clinical diagnosis. "
        "Only the backend may call it (service token)."
    ),
    lifespan=lifespan,
)

_router = default_router()


def get_router() -> ModelRouter:
    return _router


Router = Annotated[ModelRouter, Depends(get_router)]


def get_knowledge_base() -> KnowledgeBase:
    try:
        return default_knowledge_base()
    except (KnowledgeBaseError, OSError, ValueError) as err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "CHAT_UNAVAILABLE", "message": "The knowledge base is not loaded"},
        ) from err


Knowledge = Annotated[KnowledgeBase, Depends(get_knowledge_base)]


@lru_cache
def _writer(api_key: str, model: str, timeout_s: float, daily_limit: int) -> ClaudeWriter:
    import anthropic  # only loaded when a key is configured

    # No automatic retries: a slow or failed call falls back to quoting at once.
    client = anthropic.Anthropic(api_key=api_key, timeout=timeout_s, max_retries=0)
    return ClaudeWriter(client.messages, model=model, daily_limit=daily_limit)


def get_writer(settings: Annotated[Settings, Depends(get_settings)]) -> ClaudeWriter | None:
    """Claude writes chat answers only when ANTHROPIC_API_KEY is set (ADR-010)."""
    if not settings.anthropic_api_key:
        return None
    return _writer(
        settings.anthropic_api_key,
        settings.chat_model,
        settings.chat_llm_timeout_s,
        settings.chat_llm_daily_limit,
    )


Writer = Annotated[ClaudeWriter | None, Depends(get_writer)]


def get_meaning(kb: Knowledge) -> MeaningIndex | None:
    """The meaning search when its index is ready for this knowledge base."""
    return meaning_loader.get(kb.version)


Meaning = Annotated[MeaningIndex | None, Depends(get_meaning)]


def retrieval_mode() -> str:
    if meaning_loader.state == "ready":
        return "keywords+meaning (MedCPT)"
    if meaning_loader.state == "off":
        return "keywords"
    return f"keywords (meaning search: {meaning_loader.state})"


@app.get("/v1/health")
def health(router: Router, writer: Writer) -> dict[str, object]:
    # Mock mode is reported honestly until the trained models are installed (ADR-015).
    real = router.mode == "research-model"
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "mode": router.mode,
        "clinical_models_loaded": real,
        # Who words chat answers: Claude (from the passages) or plain quotes.
        "chat_writer": f"claude:{writer.model}" if writer else "quotes",
        # How passages are found: keywords, and their order by meaning (ADR-013).
        "chat_retrieval": retrieval_mode(),
        # Questions since start-up answered with keywords only because every
        # slot of the meaning search was taken.
        "chat_meaning_busy": meaning_loader.busy,
    }


@app.get("/v1/models", dependencies=[Depends(require_service_token)])
def models(router: Router) -> list[ModelInfo]:
    return router.models()


#: One part per MRI sequence and per slide, plus the JSON request (contract v0.7).
MAX_INFER_BYTES = len(SEQUENCES) * MAX_FILE_BYTES + MAX_SLIDES * MAX_SLIDE_BYTES + 1_000_000

_INFER_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {"schema": {"$ref": "#/components/schemas/InferenceRequest"}},
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["request"],
                    "properties": {
                        "request": {"type": "string", "description": "InferenceRequest JSON"}
                    },
                    "additionalProperties": {"type": "string", "format": "binary"},
                    "description": "Each MRI volume as a file part named by its storageKey.",
                }
            },
        },
    }
}


def _parse_request(raw: str | bytes) -> InferenceRequest:
    try:
        return InferenceRequest.model_validate_json(raw)
    except ValidationError as err:
        raise RequestValidationError(err.errors()) from err


def _save_part(upload: UploadFile, target: Path, limit: int) -> None:
    """Copies one uploaded file to disk, refusing it past its size limit."""
    size = 0
    with target.open("wb") as out:
        while chunk := upload.file.read(1 << 20):
            size += len(chunk)
            if size > limit:
                raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "A file is too large")
            out.write(chunk)


async def _read_infer_request(
    http: Request, folder: Path
) -> tuple[InferenceRequest, dict[str, Path]]:
    """The request as JSON, or as multipart with the MRI volumes and slides attached;
    each file is saved in `folder` for the length of the analysis."""
    if int(http.headers.get("content-length") or 0) > MAX_INFER_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The request is too large")
    if not http.headers.get("content-type", "").startswith("multipart/form-data"):
        return _parse_request(await http.body()), {}
    files: dict[str, Path] = {}
    async with http.form(
        max_files=len(SEQUENCES) + MAX_SLIDES, max_fields=1, max_part_size=1_000_000
    ) as form:
        field = form.get("request")
        if not isinstance(field, str):
            raise RequestValidationError([{"loc": ("body", "request"), "msg": "missing"}])
        request = _parse_request(field)
        limits = {i.storageKey: MAX_FILE_BYTES for i in request.inputs.imaging}
        limits |= {s.storageKey: MAX_SLIDE_BYTES for s in request.inputs.histopathology}
        for number, (key, value) in enumerate(form.multi_items()):
            if key == "request":
                continue
            if not isinstance(value, UploadFile):
                raise RequestValidationError([{"loc": ("body", key), "msg": "not a file"}])
            if key not in limits:
                raise RequestValidationError(
                    [{"loc": ("body", key), "msg": "file not listed in the request's inputs"}]
                )
            files[key] = folder / f"part-{number}"
            await run_in_threadpool(_save_part, value, files[key], limits[key])
    return request, files


def _infer_one_at_a_time(
    router: ModelRouter, request: InferenceRequest, files: dict[str, Path]
) -> InferenceResult:
    with INFERENCE_LOCK:
        return router.infer(request, files)


@app.post(
    "/v1/infer",
    dependencies=[Depends(require_service_token)],
    response_model=InferenceResult,
    openapi_extra=_INFER_BODY,
)
async def infer(http: Request, router: Router) -> InferenceResult:
    with tempfile.TemporaryDirectory(prefix="infer-") as folder:
        request, files = await _read_infer_request(http, Path(folder))
        return await _run(router, request, files)


async def _run(
    router: ModelRouter, request: InferenceRequest, files: dict[str, Path]
) -> InferenceResult:
    try:
        # An exam keeps several cores busy for about a minute: off the event loop.
        return await run_in_threadpool(_infer_one_at_a_time, router, request, files)
    except InsufficientInputsError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": str(err),
                "modulesSkipped": [s.model_dump() for s in err.skipped],
            },
        ) from err


@app.post("/v1/chat/answer", dependencies=[Depends(require_service_token)])
def chat_answer(
    request: ChatAnswerRequest, kb: Knowledge, writer: Writer, meaning: Meaning
) -> ChatAnswerResult:
    """Answers from the best-matching reviewed passages, found by their words and
    ordered by meaning when the meaning search is on (ADR-013): written by Claude
    from them when configured, else quoted (Phase 13). Safety checks, storage
    and the disclaimer are the backend's job."""
    try:
        return answer(kb, request, writer, meaning)
    except LanguageNotAvailableError as err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "LANGUAGE_NOT_AVAILABLE",
                "message": "There is no verified content in this language yet",
            },
        ) from err
