"""Offline unit tests for Step 11 batch Qdrant search and multi-search retrieval."""

from contextlib import contextmanager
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
from company_rag.services.retrieval import variants as query_variants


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
    monkeypatch.setenv("EMBEDDING_MODEL", "test-model")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "2")
    client.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(
            params=SimpleNamespace(
                vectors=vector_repository.models.VectorParams(
                    size=2, distance=vector_repository.models.Distance.COSINE
                )
            ),
            metadata={
                "company_rag_embedding": {"model": "test-model", "dimensions": 2, "normalize": True}
            },
        )
    )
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
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=document_ids)
    )
    monkeypatch.setattr(
        query_variants, "load_chat_description_context", Mock(return_value="- Leave policy.")
    )
    monkeypatch.setattr(
        query_variants, "rewrite_query", Mock(return_value="clarified leave question")
    )
    monkeypatch.setattr(
        query_variants, "generate_step_back_question", Mock(return_value="broader leave rules")
    )
    monkeypatch.setattr(
        query_variants,
        "generate_subquestions",
        Mock(return_value=["subq one", "subq two"]),
    )
    monkeypatch.setattr(query_variants, "generate_hyde_passage", Mock(return_value="hyde passage"))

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
    query_variants.generate_hyde_passage.assert_not_called()


def test_multi_search_isolates_strategy_failure_with_fallback(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=["doc-1"]))
    monkeypatch.setattr(query_variants, "load_chat_description_context", Mock(return_value=""))
    monkeypatch.setattr(query_variants, "rewrite_query", Mock(side_effect=RuntimeError("boom")))
    monkeypatch.setattr(query_variants, "generate_hyde_passage", Mock(return_value="hyde text"))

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

    assert [
        (outcome.strategy, outcome.used_fallback) for outcome in response.strategy_outcomes
    ] == [("rewrite", True), ("hyde", False)]
    embeddings.embed_documents.assert_called_once_with(["original question", "hyde text"])
    # Failed rewrite fell back to original question, which was deduplicated against original.
    assert [(s.strategy, s.query) for s in response.searches] == [
        ("original", "original question"),
        ("hyde", "hyde text"),
    ]


def test_multi_search_rejects_unowned_chat_and_empty_chat(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=None))
    with pytest.raises(pdf_storage.DocumentError, match="Chat was not found"):
        retrieval.retrieve_chat_documents_multi_search(object(), owner_id, chat_id, "question")

    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=[]))
    empty = retrieval.retrieve_chat_documents_multi_search(object(), owner_id, chat_id, "question")
    assert empty.chat_id == chat_id
    assert len(empty.searches) == 1
    assert empty.searches[0].chunks == []


@pytest.mark.parametrize("budget, expected_calls", [(1, 0), (2, 1), (3, 2), (4, 3), (5, 4)])
def test_query_budget_limits_expansion_calls(monkeypatch, budget, expected_calls):
    hints = Mock(return_value="")
    monkeypatch.setattr(query_variants, "load_chat_description_context", hints)
    generators = []
    for name, result in [
        ("rewrite_query", "rewrite"),
        ("generate_step_back_question", "step back"),
        ("generate_subquestions", ["first", "second", "third"]),
        ("generate_hyde_passage", "hypothetical"),
    ]:
        generator = Mock(return_value=result)
        monkeypatch.setattr(query_variants, name, generator)
        generators.append(generator)

    variants, outcomes = query_variants._collect_search_variants(
        object(),
        "owner",
        "chat",
        "original",
        include_rewrite=True,
        include_step_back=True,
        include_subquestions=True,
        include_hyde=True,
        max_variants=budget,
    )

    assert [generator.call_count for generator in generators] == [
        int(index < expected_calls) for index in range(4)
    ]
    assert len(variants) == budget
    assert len(outcomes) == expected_calls
    if budget == 5:
        assert variants[-1][0] == "hyde"
    if budget == 1:
        hints.assert_not_called()


@pytest.mark.parametrize("result", [None, [], [""], [42]])
def test_invalid_strategy_output_falls_back(monkeypatch, result):
    monkeypatch.setattr(query_variants, "load_chat_description_context", Mock(return_value=""))
    monkeypatch.setattr(query_variants, "rewrite_query", Mock(return_value=result))
    variants, outcomes = query_variants._collect_search_variants(
        object(),
        "owner",
        "chat",
        "original",
        include_rewrite=True,
        include_step_back=False,
        include_subquestions=False,
        include_hyde=False,
        max_variants=2,
    )
    assert variants == [("original", "original", False)]
    assert outcomes[0].strategy == "rewrite"
    assert outcomes[0].used_fallback is True
