"""Bounded local queue diagnostic; never submits an indexing job."""

import asyncio
from uuid import uuid4

from company_rag.core.config import QueueSettings
from company_rag.integrations.ingestion_queue import open_queue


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
