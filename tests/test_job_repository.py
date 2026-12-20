"""Check BullMQ job reads and connection cleanup without Redis."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from company_rag.core.config import QueueSettings
from company_rag.integrations import ingestion_queue
from company_rag.repositories.job_repository import find_job_state


@pytest.mark.parametrize("exists", [True, False])
def test_find_job_state_reads_job_and_closes_queue(monkeypatch, exists):
    job = SimpleNamespace(
        data={"document_id": "example"}, getState=AsyncMock(return_value="active")
    )
    queue = SimpleNamespace(
        getJob=AsyncMock(return_value=job if exists else None), close=AsyncMock()
    )
    monkeypatch.setattr(ingestion_queue, "Queue", lambda name, options: queue)
    settings = QueueSettings(_env_file=None, ingestion_queue_name="test-ingestion")

    result = asyncio.run(find_job_state("index-example", settings))

    if exists:
        assert result == (job.data, "active")
    else:
        assert result is None
    queue.getJob.assert_awaited_once_with("index-example")
    if exists:
        job.getState.assert_awaited_once()
    else:
        job.getState.assert_not_awaited()
    queue.close.assert_awaited_once()
