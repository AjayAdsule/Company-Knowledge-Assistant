"""Read retained ingestion job state from BullMQ."""

import asyncio

from company_rag.core.config import QueueSettings
from company_rag.integrations.ingestion_queue import open_queue


async def find_job_state(
    job_id: str, settings: QueueSettings | None = None
) -> tuple[object, str] | None:
    """Return the stored payload and BullMQ state, or None for an absent job."""
    settings = settings or QueueSettings()
    async with open_queue(settings) as queue:
        async with asyncio.timeout(settings.queue_operation_timeout_seconds):
            job = await queue.getJob(job_id)
            if job is None:
                return None
            return job.data, await job.getState()
