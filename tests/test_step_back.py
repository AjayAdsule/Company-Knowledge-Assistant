"""Offline unit tests for B3 step-back question generation, retrieval, and comparison."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from company_rag.repositories import chat_repository, upload_repository, vector_repository
from company_rag.schemas.step_back import MAX_STEP_BACK_QUESTION_CHARS, StepBackQuestion
from company_rag.services import retrieval_baseline_service as baseline_service
from company_rag.services import step_back_service
from company_rag.services.retrieval import chat_search as retrieval
from company_rag.services.retrieval import variants as query_variants


def _point(chunk_id: str, source: str, page: int, score: float, text: str = "real chunk"):
    return SimpleNamespace(
        id=chunk_id,
        score=score,
        payload={"text": text, "source": source, "page": page},
    )


def test_step_back_schema_collapses_whitespace_and_enforces_bounds():
    parsed = StepBackQuestion(step_back_question="  What   are\nthe carry-forward rules?  ")
    assert parsed.step_back_question == "What are the carry-forward rules?"

    with pytest.raises(ValidationError):
        StepBackQuestion(step_back_question="   ")
    with pytest.raises(ValidationError):
        StepBackQuestion(step_back_question="x" * (MAX_STEP_BACK_QUESTION_CHARS + 1))
    with pytest.raises(ValidationError):
        StepBackQuestion(step_back_question="Valid?", extra="nope")


def test_generate_step_back_question_uses_json_schema_and_invoke_model(monkeypatch):
    model = Mock()
    model.with_structured_output.return_value = "structured-model"
    monkeypatch.setattr(step_back_service, "Settings", Mock(return_value="settings"))
    monkeypatch.setattr(step_back_service, "build_model", Mock(return_value=model))
    invoke = Mock(return_value={"step_back_question": "What are the leave carry-forward rules?"})
    monkeypatch.setattr(step_back_service, "invoke_model", invoke)

    result = step_back_service.generate_step_back_question(
        "Can I carry forward 12 unused annual leaves?",
        owner_id="owner-1",
        chat_id="chat-1",
    )

    assert result == "What are the leave carry-forward rules?"
    model.with_structured_output.assert_called_once_with(StepBackQuestion, method="json_schema")
    assert invoke.call_args.kwargs["operation"] == "step_back_question"
    assert invoke.call_args.kwargs["prompt_name"] == "step_back_question"
    assert invoke.call_args.kwargs["user_id"] == "owner-1"
    assert invoke.call_args.kwargs["chat_id"] == "chat-1"


def test_retrieve_rejects_simultaneous_rewrite_and_step_back():
    with pytest.raises(ValueError, match="either query rewrite or step-back"):
        retrieval.retrieve_chat_documents_with_query(
            object(),
            str(uuid4()),
            str(uuid4()),
            "What is my leave balance?",
            use_query_rewrite=True,
            use_step_back=True,
        )


def test_retrieve_with_step_back_embeds_step_back_and_preserves_filters(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    document_ids = ["doc-1", "doc-2"]
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=document_ids)
    )
    monkeypatch.setattr(
        query_variants,
        "generate_step_back_question",
        Mock(return_value="What are the annual leave carry-forward rules?"),
    )
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.1, 0.2]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    search = Mock(return_value=[_point("chunk-1", "doc-1", 2, 0.61)])
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    response, used_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        object(),
        owner_id,
        chat_id,
        "Can I carry forward 12 leaves?",
        use_step_back=True,
    )

    assert used_query == "What are the annual leave carry-forward rules?"
    assert used_fallback is False
    embeddings.embed_query.assert_called_once_with("What are the annual leave carry-forward rules?")
    search.assert_called_once_with([0.1, 0.2], owner_id, chat_id, document_ids)
    assert len(response.chunks) == 1
    assert response.chunks[0].chunk_id == "chunk-1"
    assert response.chunks[0].page == 3


def test_retrieve_with_step_back_falls_back_on_error(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=["doc-1"]))
    monkeypatch.setattr(
        query_variants,
        "generate_step_back_question",
        Mock(side_effect=RuntimeError("provider error")),
    )
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.3, 0.4]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    monkeypatch.setattr(vector_repository, "search_chat_documents", Mock(return_value=[]))
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    response, used_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        object(),
        owner_id,
        chat_id,
        "Can I carry forward 12 leaves?",
        use_step_back=True,
    )

    assert used_query == "Can I carry forward 12 leaves?"
    assert used_fallback is True
    assert response.chunks == []
    embeddings.embed_query.assert_called_once_with("Can I carry forward 12 leaves?")


def test_retrieve_with_step_back_short_circuits_empty_chat(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=[]))
    generate = Mock()
    monkeypatch.setattr(query_variants, "generate_step_back_question", generate)
    create_embeddings = Mock()
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", create_embeddings)

    response, used_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        object(), owner_id, chat_id, "Any question?", use_step_back=True
    )

    assert response.chunks == []
    assert used_query == "Any question?"
    assert used_fallback is False
    generate.assert_not_called()
    create_embeddings.assert_not_called()


def test_compare_chat_step_back_records_queries_hits_and_fallback(monkeypatch):
    chat_id, owner_id = str(uuid4()), str(uuid4())
    database = object()
    monkeypatch.setattr(
        chat_repository, "find_chat", Mock(return_value=SimpleNamespace(owner_id=owner_id))
    )
    questions = [
        baseline_service.BaselineQuestion(question_id="Q01", question="original one"),
        baseline_service.BaselineQuestion(question_id="Q02", question="original two"),
    ]
    hit_original = SimpleNamespace(chunk_id="chunk-1", source="doc-1", page=1, score=0.45)
    hit_step_back = SimpleNamespace(chunk_id="chunk-2", source="doc-2", page=2, score=0.68)

    def fake_retrieve(
        db, req_owner, req_chat, question, *, use_query_rewrite=False, use_step_back=False
    ):
        assert db is database
        assert req_owner == owner_id
        assert req_chat == chat_id
        assert not use_query_rewrite
        if question == "original one" and not use_step_back:
            return SimpleNamespace(chunks=[hit_original]), "original one", False
        if question == "original one" and use_step_back:
            return SimpleNamespace(chunks=[hit_step_back]), "broader one", False
        if question == "original two" and not use_step_back:
            return SimpleNamespace(chunks=[]), "original two", False
        return SimpleNamespace(chunks=[]), "original two", True

    monkeypatch.setattr(baseline_service, "retrieve_chat_documents_with_query", fake_retrieve)
    monkeypatch.setattr(
        baseline_service, "EmbeddingSettings", lambda: SimpleNamespace(embedding_model="test-model")
    )

    comparison = baseline_service.compare_chat_step_back(database, chat_id, questions)

    assert comparison.chat_id == chat_id
    assert len(comparison.results) == 2
    assert comparison.results[0].step_back_fallback is False
    assert comparison.results[0].step_back.search_query == "broader one"
    assert comparison.results[0].step_back.hits[0].chunk_id == "chunk-2"
    assert comparison.results[1].step_back_fallback is True
    assert comparison.results[1].step_back.search_query == "original two"
