"""Run a separate BullMQ worker that indexes saved PDF uploads."""

import asyncio
import signal
import sys

from bullmq import Job, Worker

from company_rag.core.config import QueueSettings
from company_rag.schemas.job import IngestionJobPayload
from company_rag.services.pdf_indexing_service import index_uploaded_pdf


async def process_document(job: Job, token: str | None = None) -> dict[str, str | int]:
    """Validate queue data and index the saved upload without blocking heartbeats."""
    try:
        if job.name != "index-document":
            raise ValueError("Unsupported job type.")
        payload = IngestionJobPayload.model_validate(job.data)
        result = await asyncio.to_thread(
            index_uploaded_pdf,
            str(payload.document_id),
            str(payload.owner_id),
            str(payload.chat_id),
        )
    except Exception:
        # BullMQ persists failures. Keep file contents and backend errors out of them.
        raise RuntimeError("Document indexing failed.") from None
    return {
        "document_id": result.document_id,
        "pages": result.text_page_count,
        "chunks": result.chunk_count,
    }


async def run_indexing_worker(settings: QueueSettings | None = None) -> None:
    """Listen for jobs until shutdown, allowing active indexing to finish."""
    settings = settings or QueueSettings()
    shutdown_requested = asyncio.Event()
    previous_handlers = {}
    worker = Worker(
        settings.ingestion_queue_name,
        process_document,
        {
            "connection": settings.redis_url.get_secret_value(),
            "concurrency": 1,
            "autorun": False,
            "maxStalledCount": 1,
        },
    )
    # Event callbacks intentionally omit exception text and document data.
    worker.on("error", lambda *args: print("Worker queue operation failed.", file=sys.stderr))
    worker.on("completed", lambda *args: print("Document indexing completed.", flush=True))
    worker.on("failed", lambda *args: print("Document indexing failed.", file=sys.stderr))
    worker_task = None
    shutdown_task = None
    try:
        for stop_signal in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[stop_signal] = signal.getsignal(stop_signal)
            signal.signal(stop_signal, lambda *_: shutdown_requested.set())

        worker_task = asyncio.create_task(worker.run())
        shutdown_task = asyncio.create_task(shutdown_requested.wait())
        print("Starting PDF indexing worker. Press Ctrl+C to stop.", flush=True)
        finished, _ = await asyncio.wait(
            {worker_task, shutdown_task}, return_when=asyncio.FIRST_COMPLETED
        )
        if worker_task in finished:
            await worker_task
            raise RuntimeError("Indexing worker stopped unexpectedly.")
    finally:
        print("Stopping worker and waiting for active indexing to finish.", flush=True)
        try:
            await worker.close()
        finally:
            tasks = [task for task in (worker_task, shutdown_task) if task is not None]
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            for stop_signal, handler in previous_handlers.items():
                signal.signal(stop_signal, handler)
