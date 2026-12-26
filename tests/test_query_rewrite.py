"""Offline unit tests for B2 query rewriting, description context, and comparison."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from company_rag.models.database import Account, Base, Chat, UploadedDocument
from company_rag.repositories import chat_repository, upload_repository, vector_repository
from company_rag.schemas.query_rewrite import MAX_REWRITTEN_QUERY_CHARS, QueryRewrite
from company_rag.services import query_rewrite_service
from company_rag.services import retrieval_baseline_service as baseline_service
from company_rag.services.documents import description as description_service
from company_rag.services.retrieval import chat_search as retrieval
from company_rag.services.retrieval import variants as query_variants


def _sqlite_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def test_list_ready_descriptions_excludes_other_owners_chats_and_non_ready_rows():
    owner_a, owner_b = str(uuid4()), str(uuid4())
    chat_a1, chat_a2, chat_b1 = str(uuid4()), str(uuid4()), str(uuid4())
    with _sqlite_session() as db:
        db.add_all(
            [
                Account(id=owner_a, email="a@example.com"),
                Account(id=owner_b, email="b@example.com"),
                Chat(id=chat_a1, owner_id=owner_a, title="A1"),
                Chat(id=chat_a2, owner_id=owner_a, title="A2"),
                Chat(id=chat_b1, owner_id=owner_b, title="B1"),
                UploadedDocument(
                    id="doc-1",
                    owner_id=owner_a,
                    chat_id=chat_a1,
                    topic_description="Target chat description.",
                    description_status="ready",
                ),
                UploadedDocument(
                    id="doc-2",
                    owner_id=owner_a,
                    chat_id=chat_a1,
                    topic_description="Pending should be excluded.",
                    description_status="pending",
                ),
                UploadedDocument(
                    id="doc-3",
                    owner_id=owner_a,
                    chat_id=chat_a1,
                    topic_description=None,
                    description_status="ready",
                ),
                UploadedDocument(
                    id="doc-4",
                    owner_id=owner_a,
                    chat_id=chat_a2,
                    topic_description="Other chat description.",
                    description_status="ready",
                ),
                UploadedDocument(
                    id="doc-5",
                    owner_id=owner_b,
                    chat_id=chat_b1,
                    topic_description="Other owner description.",
                    description_status="ready",
                ),
            ]
        )
        db.commit()

        result = upload_repository.list_ready_document_descriptions(db, chat_a1, owner_a)

    assert result == ["Target chat description."]


def test_build_description_context_skips_oversized_and_deduplicates():
    oversized = "A" * 60
    short = "Short topic hint."

    context = description_service.build_description_context(
        [
            "   ",
            oversized,
            short,
            "Short   topic\nhint.",
            "Second hint.",
        ],
        max_chars=40,
    )

    assert context == "- Short topic hint.\n- Second hint."
    assert len(context) <= 40


def test_build_description_context_handles_empty_and_zero_budget():
    assert description_service.build_description_context([]) == ""
    assert description_service.build_description_context(["Valid hint."], max_chars=0) == ""


def test_rewrite_query_uses_question_alone_when_descriptions_are_missing(monkeypatch):
    model = Mock()
    model.with_structured_output.return_value = "structured-model"
    monkeypatch.setattr(query_rewrite_service, "Settings", Mock(return_value="settings"))
    monkeypatch.setattr(query_rewrite_service, "build_model", Mock(return_value=model))
    invoke = Mock(return_value={"rewritten_query": "Can unused annual leave carry forward?"})
    monkeypatch.setattr(query_rewrite_service, "invoke_model", invoke)

    rewritten = query_rewrite_service.rewrite_query(
        "unused leaves next yr?",
        topic_hints="",
        owner_id="owner-id",
        chat_id="chat-id",
    )

    assert rewritten == "Can unused annual leave carry forward?"
    messages = invoke.call_args.args[1].to_messages()
    assert "None" in messages[1].content
    assert "unused leaves next yr?" in messages[1].content
    assert invoke.call_args.kwargs["operation"] == "query_rewrite"
    assert invoke.call_args.kwargs["user_id"] == "owner-id"
    assert invoke.call_args.kwargs["chat_id"] == "chat-id"


def test_rewrite_query_rejects_oversized_hints_before_model_call(monkeypatch):
    build = Mock()
    monkeypatch.setattr(query_rewrite_service, "build_model", build)
    oversized_hints = "x" * (description_service.MAX_DESCRIPTION_CONTEXT_CHARS + 1)

    with pytest.raises(ValueError, match="context budget"):
        query_rewrite_service.rewrite_query("question", topic_hints=oversized_hints)

    build.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"rewritten_query": "   "},
        {"rewritten_query": "a" * (MAX_REWRITTEN_QUERY_CHARS + 1)},
        {"rewritten_query": "valid", "extra": "unexpected"},
    ],
)
def test_query_rewrite_schema_rejects_invalid_outputs(payload):
    with pytest.raises(ValidationError):
        QueryRewrite.model_validate(payload)


def test_retrieval_with_rewrite_disabled_does_not_call_rewrite(monkeypatch):
    database = object()
    owner_id, chat_id, document_id = str(uuid4()), str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=[document_id])
    )
    embed_query = Mock(return_value=[0.1, 0.2])
    monkeypatch.setattr(
        "company_rag.ingestion.embeddings.create_embeddings",
        Mock(return_value=SimpleNamespace(embed_query=embed_query)),
    )
    search = Mock(return_value=[])
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)
    rewrite = Mock(side_effect=AssertionError("rewrite should not run when disabled"))
    monkeypatch.setattr(query_variants, "rewrite_query", rewrite)

    response, search_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        database, owner_id, chat_id, "original question", use_query_rewrite=False
    )

    assert response.chunks == []
    assert search_query == "original question"
    assert used_fallback is False
    rewrite.assert_not_called()
    embed_query.assert_called_once_with("original question")
    search.assert_called_once_with([0.1, 0.2], owner_id, chat_id, [document_id])


def test_retrieval_with_rewrite_enabled_embeds_rewrite_and_keeps_filters(monkeypatch):
    database = object()
    owner_id, chat_id, document_id = str(uuid4()), str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=[document_id])
    )
    load_hints = Mock(return_value="- Leave policy topics.")
    monkeypatch.setattr(query_variants, "load_chat_description_context", load_hints)
    rewrite = Mock(return_value="Can unused annual leave carry forward?")
    monkeypatch.setattr(query_variants, "rewrite_query", rewrite)
    embed_query = Mock(return_value=[0.3, 0.4])
    monkeypatch.setattr(
        "company_rag.ingestion.embeddings.create_embeddings",
        Mock(return_value=SimpleNamespace(embed_query=embed_query)),
    )
    search = Mock(return_value=[])
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)

    _, search_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        database, owner_id, chat_id, "unused leaves?", use_query_rewrite=True
    )

    assert search_query == "Can unused annual leave carry forward?"
    assert used_fallback is False
    load_hints.assert_called_once_with(database, owner_id, chat_id)
    rewrite.assert_called_once_with(
        "unused leaves?",
        topic_hints="- Leave policy topics.",
        owner_id=owner_id,
        chat_id=chat_id,
    )
    embed_query.assert_called_once_with("Can unused annual leave carry forward?")
    search.assert_called_once_with([0.3, 0.4], owner_id, chat_id, [document_id])


@pytest.mark.parametrize(
    "error",
    [
        ValidationError.from_exception_data("QueryRewrite", []),
        RuntimeError("provider failure"),
    ],
)
def test_retrieval_falls_back_to_original_query_on_rewrite_failure(monkeypatch, error):
    database = object()
    owner_id, chat_id, document_id = str(uuid4()), str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=[document_id])
    )
    monkeypatch.setattr(query_variants, "load_chat_description_context", Mock(return_value=""))
    monkeypatch.setattr(query_variants, "rewrite_query", Mock(side_effect=error))
    embed_query = Mock(return_value=[0.5, 0.6])
    monkeypatch.setattr(
        "company_rag.ingestion.embeddings.create_embeddings",
        Mock(return_value=SimpleNamespace(embed_query=embed_query)),
    )
    search = Mock(return_value=[])
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)

    _, search_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        database, owner_id, chat_id, "original question", use_query_rewrite=True
    )

    assert search_query == "original question"
    assert used_fallback is True
    embed_query.assert_called_once_with("original question")
    search.assert_called_once_with([0.5, 0.6], owner_id, chat_id, [document_id])


def test_retrieval_rolls_back_and_rewrites_without_hints_on_context_error(monkeypatch):
    database = Mock()
    owner_id, chat_id, document_id = str(uuid4()), str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=[document_id])
    )
    monkeypatch.setattr(
        query_variants,
        "load_chat_description_context",
        Mock(side_effect=RuntimeError("missing column")),
    )
    rewrite = Mock(return_value="clarified question")
    monkeypatch.setattr(query_variants, "rewrite_query", rewrite)
    monkeypatch.setattr(
        "company_rag.ingestion.embeddings.create_embeddings",
        Mock(return_value=SimpleNamespace(embed_query=Mock(return_value=[0.1]))),
    )
    monkeypatch.setattr(vector_repository, "search_chat_documents", Mock(return_value=[]))

    _, search_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        database, owner_id, chat_id, "original question", use_query_rewrite=True
    )

    database.rollback.assert_called_once()
    rewrite.assert_called_once_with(
        "original question", topic_hints="", owner_id=owner_id, chat_id=chat_id
    )
    assert search_query == "clarified question"
    assert used_fallback is False


def test_empty_chat_with_rewrite_enabled_skips_model_and_vector_search(monkeypatch):
    database = object()
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=[]))
    rewrite = Mock(side_effect=AssertionError("empty chat should not rewrite"))
    embed = Mock(side_effect=AssertionError("empty chat should not embed"))
    search = Mock(side_effect=AssertionError("empty chat should not search"))
    monkeypatch.setattr(query_variants, "rewrite_query", rewrite)
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", embed)
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)

    response, search_query, used_fallback = retrieval.retrieve_chat_documents_with_query(
        database, owner_id, chat_id, "original question", use_query_rewrite=True
    )

    assert response.chunks == []
    assert search_query == "original question"
    assert used_fallback is False
    rewrite.assert_not_called()
    embed.assert_not_called()
    search.assert_not_called()


def test_compare_chat_query_rewrite_records_queries_hits_and_fallback(monkeypatch):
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
    hit_rewritten = SimpleNamespace(chunk_id="chunk-2", source="doc-2", page=2, score=0.72)

    def fake_retrieve(db, req_owner, req_chat, question, *, use_query_rewrite=False):
        assert db is database
        assert req_owner == owner_id
        assert req_chat == chat_id
        if question == "original one" and not use_query_rewrite:
            return SimpleNamespace(chunks=[hit_original]), "original one", False
        if question == "original one" and use_query_rewrite:
            return SimpleNamespace(chunks=[hit_rewritten]), "rewritten one", False
        if question == "original two" and not use_query_rewrite:
            return SimpleNamespace(chunks=[]), "original two", False
        return SimpleNamespace(chunks=[]), "original two", True

    monkeypatch.setattr(baseline_service, "retrieve_chat_documents_with_query", fake_retrieve)
    monkeypatch.setattr(
        baseline_service, "EmbeddingSettings", lambda: SimpleNamespace(embedding_model="test-model")
    )

    comparison = baseline_service.compare_chat_query_rewrite(database, chat_id, questions)

    assert comparison.chat_id == chat_id
    assert comparison.embedding_model == "test-model"
    assert len(comparison.results) == 2

    first, second = comparison.results
    assert first.rewrite_fallback is False
    assert first.original.search_query == "original one"
    assert first.original.hits[0].chunk_id == "chunk-1"
    assert first.rewritten.search_query == "rewritten one"
    assert first.rewritten.hits[0].chunk_id == "chunk-2"
    assert first.rewritten.hits[0].score == pytest.approx(0.72)

    assert second.rewrite_fallback is True
    assert second.original.search_query == "original two"
    assert second.rewritten.search_query == "original two"


def test_record_chat_retrieval_baseline_maps_chunk_id(monkeypatch):
    chat_id, owner_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(
        chat_repository, "find_chat", Mock(return_value=SimpleNamespace(owner_id=owner_id))
    )
    hit = SimpleNamespace(chunk_id="chunk-9", source="doc-9", page=3, score=0.61)
    monkeypatch.setattr(
        baseline_service,
        "retrieve_chat_documents_with_query",
        Mock(return_value=(SimpleNamespace(chunks=[hit]), "q", False)),
    )
    monkeypatch.setattr(
        baseline_service, "EmbeddingSettings", lambda: SimpleNamespace(embedding_model="test-model")
    )

    baseline = baseline_service.record_chat_retrieval_baseline(
        object(),
        chat_id,
        [baseline_service.BaselineQuestion(question_id="Q01", question="q")],
    )

    assert baseline.results[0].hits[0].chunk_id == "chunk-9"
    assert baseline.results[0].hits[0].page == 3
