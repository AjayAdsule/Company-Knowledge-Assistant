import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from company_rag.core.config import QueueSettings
from company_rag.integrations import ingestion_queue
from company_rag.schemas.job import IngestionJobPayload
from company_rag.services.queue_service import EnqueueError, enqueue_document


@pytest.fixture
def producer(monkeypatch):
    document_id = "9e2a6fe3-4331-4a7c-a86f-e364cf514480"
    queue = SimpleNamespace(
        add=AsyncMock(return_value=SimpleNamespace(id=f"index-{document_id}")),
        close=AsyncMock(),
    )
    names = []

    def factory(name, options):
        names.append(name)
        return queue

    monkeypatch.setattr(ingestion_queue, "Queue", factory)
    payload = IngestionJobPayload(
        document_id=document_id,
        owner_id="8e2a6fe3-4331-4a7c-a86f-e364cf514480",
        chat_id="7e2a6fe3-4331-4a7c-a86f-e364cf514480",
    )
    settings = QueueSettings(_env_file=None, ingestion_queue_name="test-ingestion")
    return queue, names, payload, settings


def test_producer_returns_job_id_and_sends_json_payload(producer):
    queue, names, payload, settings = producer
    assert asyncio.run(enqueue_document(payload, settings)) == f"index-{payload.document_id}"
    assert names == ["test-ingestion"]
    queue.add.assert_awaited_once_with(
        "index-document",
        payload.model_dump(mode="json"),
        {
            "jobId": f"index-{payload.document_id}",
            "attempts": 1,
            "removeOnComplete": False,
            "removeOnFail": False,
        },
    )
    queue.close.assert_awaited_once()


@pytest.mark.parametrize("stage", ["add", "close"])
def test_producer_sanitizes_failures_and_closes(producer, stage):
    queue, _, payload, settings = producer
    getattr(queue, stage).side_effect = RuntimeError("private Redis details")
    with pytest.raises(EnqueueError, match="^Document enqueue could not be confirmed.$"):
        asyncio.run(enqueue_document(payload, settings))
    queue.close.assert_awaited_once()


@pytest.mark.parametrize("job_id", [None, "", " ", 42])
def test_producer_rejects_invalid_job_id(producer, job_id):
    queue, _, payload, settings = producer
    queue.add.return_value.id = job_id
    with pytest.raises(EnqueueError):
        asyncio.run(enqueue_document(payload, settings))
    queue.close.assert_awaited_once()


@pytest.mark.parametrize("stage", ["add", "close"])
def test_producer_bounds_queue_operations(producer, stage):
    queue, _, payload, settings = producer

    async def blocked(*args):
        await asyncio.Event().wait()

    getattr(queue, stage).side_effect = blocked
    settings.queue_operation_timeout_seconds = 0.01
    with pytest.raises(EnqueueError):
        asyncio.run(enqueue_document(payload, settings))
    queue.close.assert_awaited_once()


def test_producer_preserves_task_cancellation(producer):
    queue, _, payload, settings = producer
    queue.add.side_effect = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(enqueue_document(payload, settings))
    queue.close.assert_awaited_once()
