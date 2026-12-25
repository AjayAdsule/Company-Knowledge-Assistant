"""Offline unit tests for Step 11 batch Qdrant search and multi-search retrieval."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from company_rag.repositories import document_repository, user_repository, vector_repository
from company_rag.services import uploaded_document_retrieval_service as retrieval


def _point(chunk_id: str, source: str, page: int, score: float, text: str = "real chunk"):
    return SimpleNamespace(
        id=chunk_id,
        score=score,
        payload={"text": text, "source": source, "page": page},
    )


def test_search_chat_documents_batch_uses_single_connection_and_shared_filters(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    document_ids = ["doc-1", "doc-2"]
    client = Mock()
    client.collection_exists.return_value = True
    client.query_points.side_effect = [
        SimpleNamespace(points=[_point("c1", "doc-1", 0, 0.8)]),
        SimpleNamespace(points=[_point("c2", "doc-2", 1, 0.7)]),
    ]
    open_calls = 0

    @contextmanager
    def fake_connection():
        nonlocal open_calls
        open_calls += 1
        yield client

    monkeypatch.setattr(vector_repository, "connection", fake_connection)

    results = vector_repository.search_chat_documents_batch(
        [[0.1, 0.9], [0.2, 0.8]], owner_id, chat_id, document_ids, limit=5
    )

    assert open_calls == 1
    assert client.query_points.call_count == 2
    assert [pts[0].id for pts in results] == ["c1", "c2"]
    for call in client.query_points.call_args_list:
        assert call.kwargs["limit"] == 5
        must = call.kwargs["query_filter"].must
        assert [(cond.key, getattr(cond.match, "value", None)) for cond in must[:2]] == [
            ("owner_id", owner_id),
            ("chat_id", chat_id),
        ]
        assert must[2].match.any == document_ids


def test_multi_search_batches_embeddings_preserves_labels_and_bounds_variants(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    document_ids = ["doc-1"]
    monkeypatch.setattr(user_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(user_repository, "list_chat_document_ids", Mock(return_value=document_ids))
    monkeypatch.setattr(
        retrieval, "load_chat_description_context", Mock(return_value="- Leave policy.")
    )
    monkeypatch.setattr(retrieval, "rewrite_query", Mock(return_value="clarified leave question"))
    monkeypatch.setattr(
        retrieval, "generate_step_back_question", Mock(return_value="broader leave rules")
    )
    monkeypatch.setattr(
        retrieval,
        "generate_subquestions",
        Mock(return_value=["subq one", "subq two"]),
    )
    monkeypatch.setattr(retrieval, "generate_hyde_passage", Mock(return_value="hyde passage"))

    embeddings = Mock()
    embeddings.embed_documents.return_value = [[0.1], [0.2], [0.3], [0.4]]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)

    batch_search = Mock(
        return_value=[
            [_point("c1", "doc-1", 0, 0.7)],
            [_point("c2", "doc-1", 1, 0.6)],
            [_point("c3", "doc-1", 2, 0.5)],
            [_point("c4", "doc-1", 3, 0.2)],  # below 0.35 threshold
        ]
    )
    monkeypatch.setattr(vector_repository, "search_chat_documents_batch", batch_search)
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    response = retrieval.retrieve_chat_documents_multi_search(
        object(),
        owner_id,
        chat_id,
        "original question",
        include_rewrite=True,
        include_step_back=True,
        include_subquestions=True,
        include_hyde=True,
        max_variants=4,
        hits_per_search=5,
    )

    embeddings.embed_documents.assert_called_once_with(
        ["original question", "clarified leave question", "broader leave rules", "subq one"]
    )
    batch_search.assert_called_once_with(
        [[0.1], [0.2], [0.3], [0.4]], owner_id, chat_id, document_ids, limit=5
    )
    assert [s.strategy for s in response.searches] == [
        "original",
        "rewrite",
        "step_back",
        "subquestion",
    ]
    assert [len(s.chunks) for s in response.searches] == [1, 1, 1, 0]


def test_multi_search_isolates_strategy_failure_with_fallback(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(user_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(user_repository, "list_chat_document_ids", Mock(return_value=["doc-1"]))
    monkeypatch.setattr(retrieval, "load_chat_description_context", Mock(return_value=""))
    monkeypatch.setattr(retrieval, "rewrite_query", Mock(side_effect=RuntimeError("boom")))
    monkeypatch.setattr(retrieval, "generate_hyde_passage", Mock(return_value="hyde text"))

    embeddings = Mock()
    embeddings.embed_documents.return_value = [[0.1], [0.2]]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    monkeypatch.setattr(
        vector_repository,
        "search_chat_documents_batch",
        Mock(return_value=[[_point("c1", "doc-1", 0, 0.8)], [_point("c2", "doc-1", 1, 0.7)]]),
    )
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    response = retrieval.retrieve_chat_documents_multi_search(
        object(),
        owner_id,
        chat_id,
        "original question",
        include_rewrite=True,
        include_hyde=True,
    )

    # Failed rewrite fell back to original question, which was deduplicated against original.
    assert [(s.strategy, s.query) for s in response.searches] == [
        ("original", "original question"),
        ("hyde", "hyde text"),
    ]


def test_multi_search_rejects_unowned_chat_and_empty_chat(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(user_repository, "find_owned_chat", Mock(return_value=None))
    with pytest.raises(document_repository.DocumentError, match="Chat was not found"):
        retrieval.retrieve_chat_documents_multi_search(object(), owner_id, chat_id, "question")

    monkeypatch.setattr(user_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(user_repository, "list_chat_document_ids", Mock(return_value=[]))
    empty = retrieval.retrieve_chat_documents_multi_search(object(), owner_id, chat_id, "question")
    assert empty.chat_id == chat_id
    assert len(empty.searches) == 1
    assert empty.searches[0].chunks == []
