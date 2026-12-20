"""Worker failures must be safe while the queue retains failed jobs."""

import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from company_rag.workers import indexing_worker


def test_worker_returns_indexing_result(monkeypatch):
    document_id = "9e2a6fe3-4331-4a7c-a86f-e364cf514480"
    owner_id, chat_id = (
        "8e2a6fe3-4331-4a7c-a86f-e364cf514480",
        "7e2a6fe3-4331-4a7c-a86f-e364cf514480",
    )
    job = SimpleNamespace(
        name="index-document",
        data={"document_id": document_id, "owner_id": owner_id, "chat_id": chat_id},
    )
    result = SimpleNamespace(document_id=document_id, text_page_count=2, chunk_count=7)
    index = Mock(return_value=result)
    monkeypatch.setattr(indexing_worker, "index_uploaded_pdf", index)

    response = asyncio.run(indexing_worker.process_document(job))

    assert response == {"document_id": document_id, "pages": 2, "chunks": 7}
    index.assert_called_once_with(document_id, owner_id, chat_id)


def test_worker_hides_indexing_failure(monkeypatch):
    document_id = "9e2a6fe3-4331-4a7c-a86f-e364cf514480"
    owner_id, chat_id = (
        "8e2a6fe3-4331-4a7c-a86f-e364cf514480",
        "7e2a6fe3-4331-4a7c-a86f-e364cf514480",
    )
    job = SimpleNamespace(
        name="index-document",
        data={"document_id": document_id, "owner_id": owner_id, "chat_id": chat_id},
    )
    index = Mock(side_effect=RuntimeError("private Qdrant details"))
    monkeypatch.setattr(indexing_worker, "index_uploaded_pdf", index)

    with pytest.raises(RuntimeError, match="^Document indexing failed.$") as caught:
        asyncio.run(indexing_worker.process_document(job))

    assert "private" not in str(caught.value)
    index.assert_called_once_with(document_id, owner_id, chat_id)
