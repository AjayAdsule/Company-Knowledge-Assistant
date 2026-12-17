import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from company_rag import cli
from company_rag.core.config import QueueSettings
from company_rag.integrations import ingestion_queue
from company_rag.services.queue_service import check_queue


@pytest.mark.parametrize("failure", [None, "add", "read", "state"])
def test_diagnostic_lifecycle(monkeypatch, failure):
    job = SimpleNamespace(
        id="test-id",
        data={"diagnostic": True},
        getState=AsyncMock(return_value="waiting"),
        remove=AsyncMock(),
    )
    queue = SimpleNamespace(
        add=AsyncMock(return_value=job), getJob=AsyncMock(return_value=job), close=AsyncMock()
    )
    if failure == "add":
        queue.add.side_effect = RuntimeError("private connection")
    elif failure == "read":
        queue.getJob.side_effect = RuntimeError("private connection")
    elif failure == "state":
        job.getState.return_value = "active"
    created = []

    def factory(name, options):
        created.append(name)
        return queue

    monkeypatch.setattr(ingestion_queue, "Queue", factory)
    settings = QueueSettings(_env_file=None)
    if failure:
        with pytest.raises(RuntimeError):
            asyncio.run(check_queue(settings))
    else:
        assert "waiting" in asyncio.run(check_queue(settings))
    assert created == ["document-ingestion-diagnostics"]
    queue.close.assert_awaited_once()
    assert job.remove.await_count == (0 if failure == "add" else 1)


def test_timeout_closes_connection(monkeypatch):
    async def blocked(*args):
        await asyncio.Event().wait()

    queue = SimpleNamespace(add=blocked, close=AsyncMock())
    monkeypatch.setattr(ingestion_queue, "Queue", lambda *args: queue)
    with pytest.raises(TimeoutError):
        asyncio.run(
            check_queue(QueueSettings(_env_file=None, queue_operation_timeout_seconds=0.01))
        )
    queue.close.assert_awaited_once()


def test_cli_hides_redis_errors(monkeypatch, capsys):
    monkeypatch.setattr(
        cli.queue_service, "check_queue", AsyncMock(side_effect=RuntimeError("secret"))
    )
    assert cli.main(["queue-check"]) == 1
    assert "secret" not in capsys.readouterr().err
