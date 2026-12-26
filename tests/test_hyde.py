"""Offline unit tests for B5 HyDE generation, retrieval, and comparison."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from company_rag.repositories import chat_repository, upload_repository, vector_repository
from company_rag.schemas.hyde import MAX_HYDE_PASSAGE_CHARS, HydePassage
from company_rag.services import hyde_service
from company_rag.services import retrieval_baseline_service as baseline_service
from company_rag.services.documents.description import MAX_DESCRIPTION_CONTEXT_CHARS
from company_rag.services.retrieval import chat_search as retrieval
from company_rag.services.retrieval import variants as query_variants


def _point(chunk_id: str, source: str, page: int, score: float, text: str = "real chunk"):
    return SimpleNamespace(
        id=chunk_id,
        score=score,
        payload={"text": text, "source": source, "page": page},
    )


def test_hyde_schema_collapses_whitespace_and_enforces_bounds():
    parsed = HydePassage(hypothetical_passage="  The employee's   salary\nis listed here.  ")
    assert parsed.hypothetical_passage == "The employee's salary is listed here."

    with pytest.raises(ValidationError):
        HydePassage(hypothetical_passage="   ")
    with pytest.raises(ValidationError):
        HydePassage(hypothetical_passage="x" * (MAX_HYDE_PASSAGE_CHARS + 1))
    with pytest.raises(ValidationError):
        HydePassage(hypothetical_passage="Valid passage.", extra="nope")


def test_generate_hyde_passage_uses_json_schema_and_checks_hint_budget(monkeypatch):
    model = Mock()
    model.with_structured_output.return_value = "structured-model"
    monkeypatch.setattr(hyde_service, "Settings", Mock(return_value="settings"))
    monkeypatch.setattr(hyde_service, "build_model", Mock(return_value=model))
    invoke = Mock(
        return_value={"hypothetical_passage": "The offer letter states the basic salary."}
    )
    monkeypatch.setattr(hyde_service, "invoke_model", invoke)

    result = hyde_service.generate_hyde_passage(
        "what is my basic salary",
        topic_hints="- Offer letter details.",
        owner_id="owner-1",
        chat_id="chat-1",
    )

    assert result == "The offer letter states the basic salary."
    model.with_structured_output.assert_called_once_with(HydePassage, method="json_schema")
    assert invoke.call_args.kwargs["operation"] == "hyde"
    assert invoke.call_args.kwargs["prompt_name"] == "hyde"
    assert invoke.call_args.kwargs["user_id"] == "owner-1"
    assert invoke.call_args.kwargs["chat_id"] == "chat-1"

    with pytest.raises(ValueError, match="context budget"):
        hyde_service.generate_hyde_passage(
            "what is my basic salary", topic_hints="x" * (MAX_DESCRIPTION_CONTEXT_CHARS + 1)
        )


def test_retrieve_with_hyde_returns_only_real_chunks_and_preserves_filters(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    document_ids = ["doc-1", "doc-2"]
    fake_passage = "The appointment letter outlines the fixed monthly basic salary."
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=document_ids)
    )
    monkeypatch.setattr(
        query_variants, "load_chat_description_context", Mock(return_value="- Offer letter.")
    )
    generate = Mock(return_value=fake_passage)
    monkeypatch.setattr(query_variants, "generate_hyde_passage", generate)
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.2, 0.8]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    search = Mock(return_value=[_point("chunk-9", "doc-2", 0, 0.53, text="Real salary clause.")])
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    response, search_text, used_fallback = retrieval.retrieve_chat_documents_with_hyde(
        object(), owner_id, chat_id, "what is my basic salary"
    )

    assert used_fallback is False
    assert search_text == fake_passage
    assert generate.call_args.kwargs["topic_hints"] == "- Offer letter."
    embeddings.embed_query.assert_called_once_with(fake_passage)
    search.assert_called_once_with([0.2, 0.8], owner_id, chat_id, document_ids)
    assert len(response.chunks) == 1
    assert response.chunks[0].text == "Real salary clause."
    assert response.chunks[0].page == 1


def test_retrieve_with_hyde_rolls_back_on_context_load_error(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    db = Mock()
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=["doc-1"]))
    monkeypatch.setattr(
        query_variants, "load_chat_description_context", Mock(side_effect=RuntimeError("db down"))
    )
    generate = Mock(return_value="Hypothetical passage.")
    monkeypatch.setattr(query_variants, "generate_hyde_passage", generate)
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.1, 0.2]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    monkeypatch.setattr(vector_repository, "search_chat_documents", Mock(return_value=[]))
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    _, search_text, used_fallback = retrieval.retrieve_chat_documents_with_hyde(
        db, owner_id, chat_id, "what is my basic salary"
    )

    db.rollback.assert_called_once()
    assert generate.call_args.kwargs["topic_hints"] == ""
    assert used_fallback is False
    assert search_text == "Hypothetical passage."


def test_retrieve_with_hyde_falls_back_and_short_circuits_empty_chat(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=["doc-1"]))
    monkeypatch.setattr(query_variants, "load_chat_description_context", Mock(return_value=""))
    monkeypatch.setattr(
        query_variants, "generate_hyde_passage", Mock(side_effect=RuntimeError("model down"))
    )
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.4, 0.5]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    monkeypatch.setattr(vector_repository, "search_chat_documents", Mock(return_value=[]))
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    _, search_text, used_fallback = retrieval.retrieve_chat_documents_with_hyde(
        object(), owner_id, chat_id, "which company offer i accept"
    )

    assert used_fallback is True
    assert search_text == "which company offer i accept"

    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=[]))
    generate = Mock()
    monkeypatch.setattr(query_variants, "generate_hyde_passage", generate)
    response_empty, text_empty, fallback_empty = retrieval.retrieve_chat_documents_with_hyde(
        object(), owner_id, chat_id, "which company offer i accept"
    )
    assert response_empty.chunks == []
    assert text_empty == "which company offer i accept"
    assert fallback_empty is False
    generate.assert_not_called()


def test_compare_chat_hyde_records_queries_hits_and_fallback(monkeypatch):
    chat_id, owner_id = str(uuid4()), str(uuid4())
    database = object()
    monkeypatch.setattr(
        chat_repository, "find_chat", Mock(return_value=SimpleNamespace(owner_id=owner_id))
    )
    questions = [
        baseline_service.BaselineQuestion(question_id="Q01", question="work experience?"),
    ]
    hit_orig = SimpleNamespace(chunk_id="chunk-1", source="doc-1", page=3, score=0.44)
    hit_hyde = SimpleNamespace(chunk_id="chunk-2", source="doc-2", page=1, score=0.68)

    monkeypatch.setattr(
        baseline_service,
        "retrieve_chat_documents_with_query",
        Mock(return_value=(SimpleNamespace(chunks=[hit_orig]), "work experience?", False)),
    )
    monkeypatch.setattr(
        baseline_service,
        "retrieve_chat_documents_with_hyde",
        Mock(
            return_value=(SimpleNamespace(chunks=[hit_hyde]), "The resume lists experience.", False)
        ),
    )
    monkeypatch.setattr(
        baseline_service, "EmbeddingSettings", lambda: SimpleNamespace(embedding_model="test-model")
    )

    comparison = baseline_service.compare_chat_hyde(database, chat_id, questions)

    assert comparison.chat_id == chat_id
    item = comparison.results[0]
    assert item.hyde_fallback is False
    assert item.original.hits[0].chunk_id == "chunk-1"
    assert item.hyde.search_query == "The resume lists experience."
    assert item.hyde.hits[0].chunk_id == "chunk-2"
