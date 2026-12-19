"""Submit ingestion jobs and run a separate queue connection diagnostic."""

import asyncio
from uuid import uuid4

from company_rag.core.config import QueueSettings
from company_rag.integrations.ingestion_queue import open_queue
from company_rag.schemas.job import IngestionJobPayload


class EnqueueError(RuntimeError):
    """Enqueue was not confirmed; a job may exist after a timeout or close failure."""


async def enqueue_document(
    payload: IngestionJobPayload, settings: QueueSettings | None = None
) -> str:
    """Queue a stored document and return its job ID after closing the connection.

    The caller must establish storage and ownership first. Failures do not prove
    that Redis rejected the job, so callers must retain the document for recovery.
    """
    settings = settings or QueueSettings()
    data = payload.model_dump(mode="json")
    try:
        async with open_queue(settings) as queue:
            async with asyncio.timeout(settings.queue_operation_timeout_seconds):
                expected_job_id = f"index-{payload.document_id}"
                job = await queue.add(
                    "index-document",
                    data,
                    {
                        "jobId": expected_job_id,
                        "attempts": 1,
                        "removeOnComplete": False,
                        "removeOnFail": False,
                    },
                )
                job_id = job.id
                if job_id != expected_job_id:
                    raise ValueError("Queue returned an unexpected job ID.")
    except Exception:
        raise EnqueueError("Document enqueue could not be confirmed.") from None
    return job_id


async def check_queue(settings: QueueSettings | None = None) -> str:
    settings = settings or QueueSettings()
    async with open_queue(settings, diagnostic=True) as queue:
        async with asyncio.timeout(settings.queue_operation_timeout_seconds):
            job = await queue.add("connection-check", {"diagnostic": True}, {"jobId": str(uuid4())})
        try:
            async with asyncio.timeout(settings.queue_operation_timeout_seconds):
                stored = await queue.getJob(job.id)
                if stored is None or stored.data != {"diagnostic": True}:
                    raise RuntimeError("Queue diagnostic could not be read back.")
                state = await stored.getState()
                if state != "waiting":
                    raise RuntimeError("Queue diagnostic was not waiting.")
        finally:
            async with asyncio.timeout(settings.queue_operation_timeout_seconds):
                await job.remove()
    return "Queue check passed: diagnostic job read back in waiting state and removed."
