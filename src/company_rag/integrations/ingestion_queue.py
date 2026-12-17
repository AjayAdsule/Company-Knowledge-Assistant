"""Own one BullMQ producer connection per async context."""

import asyncio
from contextlib import asynccontextmanager

from bullmq import Queue

from company_rag.core.config import QueueSettings


@asynccontextmanager
async def open_queue(settings: QueueSettings, *, diagnostic: bool = False):
    name = settings.ingestion_queue_name + ("-diagnostics" if diagnostic else "")
    queue = Queue(name, {"connection": settings.redis_url.get_secret_value()})
    try:
        yield queue
    finally:
        async with asyncio.timeout(settings.queue_operation_timeout_seconds):
            await queue.close()
