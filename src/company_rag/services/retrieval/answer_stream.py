"""Stream provisional answer text, then publish only a validated final result."""

import asyncio
from collections.abc import AsyncIterator, Callable
from concurrent.futures import TimeoutError as FutureTimeout
from threading import Event

from company_rag.core.database import session_factory
from company_rag.repositories import pdf_storage
from company_rag.repositories.vector_repository import IndexCompatibilityError
from company_rag.schemas.retrieval import AnswerStreamEvent, RRFSearchRequest
from company_rag.services.policy_service import AnswerGenerationError
from company_rag.services.retrieval.chat_answer import answer_chat_documents_with_rrf


def _retrieval_status_message(body: RRFSearchRequest) -> str:
    """Summarize which search strategies are active for the initial stream status."""
    labels = [
        label
        for label, enabled in (
            ("rewrite", body.include_rewrite),
            ("step-back", body.include_step_back),
            ("subquestions", body.include_subquestions),
            ("HyDE", body.include_hyde),
        )
        if enabled
    ]
    if not labels:
        return "Retrieving sources…"
    return f"Retrieving with {', '.join(labels)}…"


async def stream_chat_answer(
    owner_id: str,
    chat_id: str,
    body: RRFSearchRequest,
    schedule_ltm: Callable[..., None],
) -> AsyncIterator[str]:
    """Bridge a synchronous model stream to bounded asynchronous HTTP delivery."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[AnswerStreamEvent] = asyncio.Queue(maxsize=16)
    stopped = Event()

    def publish(event: AnswerStreamEvent) -> None:
        """Apply backpressure and stop the worker when the HTTP reader disconnects."""
        if stopped.is_set():
            raise RuntimeError("Stream closed")
        future = asyncio.run_coroutine_threadsafe(queue.put(event), loop)
        while True:
            try:
                future.result(timeout=0.2)
                return
            except FutureTimeout:
                if stopped.is_set():
                    future.cancel()
                    raise RuntimeError("Stream closed") from None

    def run_answer() -> None:
        """Own the SQL session and send preview callbacks from the worker thread."""
        previous = ""

        def preview(text: str) -> None:
            nonlocal previous
            if stopped.is_set():
                raise RuntimeError("Stream closed")
            if text != previous:
                publish(AnswerStreamEvent(type="preview", text=text))
                previous = text

        def validated() -> None:
            publish(AnswerStreamEvent(type="status", message="Validation passed · saving answer…"))

        try:
            with session_factory()() as db:
                result = answer_chat_documents_with_rrf(
                    db,
                    owner_id,
                    chat_id,
                    **body.model_dump(),
                    schedule_ltm=schedule_ltm,
                    on_answer_preview=preview,
                    on_validation=validated,
                )
            publish(AnswerStreamEvent(type="complete", result=result))
        except Exception as exc:
            if stopped.is_set():
                return
            if isinstance(exc, pdf_storage.DocumentError):
                status, message = 404, "Chat was not found."
            elif isinstance(exc, ValueError):
                status, message = 422, "The answer failed validation. Provisional text was removed."
            elif isinstance(exc, (IndexCompatibilityError, AnswerGenerationError)):
                status, message = (
                    503,
                    "The answer could not be validated. Provisional text was removed.",
                )
            else:
                status, message = (
                    500,
                    "The answer could not be completed. Provisional text was removed.",
                )
            if not stopped.is_set():
                try:
                    publish(AnswerStreamEvent(type="error", message=message, status=status))
                except RuntimeError:
                    pass

    yield (
        AnswerStreamEvent(type="status", message=_retrieval_status_message(body)).model_dump_json(
            exclude_none=True
        )
        + "\n"
    )
    worker = asyncio.create_task(asyncio.to_thread(run_answer))
    try:
        while True:
            event = await queue.get()
            yield event.model_dump_json(exclude_none=True) + "\n"
            if event.type in {"complete", "error"}:
                break
    finally:
        stopped.set()
        worker.cancel()
