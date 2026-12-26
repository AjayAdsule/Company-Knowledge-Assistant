from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from company_rag.repositories import (
    chat_repository,
    pdf_storage,
    upload_repository,
    vector_repository,
)
from company_rag.services.retrieval import chat_search as retrieval


def test_retrieval_checks_chat_owner_before_search(monkeypatch):
    database = object()
    owner_id, chat_id = str(uuid4()), str(uuid4())
    owned = Mock(return_value=None)
    search = Mock()
    monkeypatch.setattr(chat_repository, "find_owned_chat", owned)
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)

    with pytest.raises(pdf_storage.DocumentError, match="Chat was not found"):
        retrieval.retrieve_chat_documents(database, owner_id, chat_id, "question")

    owned.assert_called_once_with(database, chat_id, owner_id)
    search.assert_not_called()


def test_retrieval_returns_empty_for_chat_without_documents(monkeypatch):
    database = object()
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=[]))
    embed = Mock(side_effect=AssertionError("empty chat should not embed"))
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", embed)

    response = retrieval.retrieve_chat_documents(database, owner_id, chat_id, "question")

    assert response.chat_id == chat_id
    assert response.chunks == []
    embed.assert_not_called()


def test_retrieval_filters_weak_matches_and_limits_search_scope(monkeypatch):
    database = object()
    owner_id, chat_id, document_id = str(uuid4()), str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=[document_id])
    )
    monkeypatch.setattr(
        "company_rag.ingestion.embeddings.create_embeddings",
        Mock(return_value=SimpleNamespace(embed_query=Mock(return_value=[0.1, 0.2]))),
    )
    points = [
        SimpleNamespace(
            id="relevant-chunk",
            score=0.40,
            payload={"text": "relevant", "source": document_id, "page": 0},
        ),
        SimpleNamespace(
            id="weak-chunk",
            score=0.20,
            payload={"text": "weak", "source": document_id, "page": 0},
        ),
    ]
    search = Mock(return_value=points)
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    response = retrieval.retrieve_chat_documents(database, owner_id, chat_id, "question")

    search.assert_called_once_with([0.1, 0.2], owner_id, chat_id, [document_id])
    assert [chunk.text for chunk in response.chunks] == ["relevant"]
    assert response.chunks[0].chunk_id == "relevant-chunk"
    assert response.chunks[0].page == 1
