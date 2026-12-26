"""Offline unit tests for B4 subquestions decomposition, retrieval, and comparison."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from company_rag.repositories import chat_repository, upload_repository, vector_repository
from company_rag.schemas.subquestions import MAX_SUBQUESTION_CHARS, Subquestions
from company_rag.services import retrieval_baseline_service as baseline_service
from company_rag.services import subquestions_service
from company_rag.services.documents.description import MAX_DESCRIPTION_CONTEXT_CHARS
from company_rag.services.retrieval import chat_search as retrieval
from company_rag.services.retrieval import variants as query_variants


def _point(chunk_id: str, source: str, page: int, score: float, text: str = "real chunk"):
    return SimpleNamespace(
        id=chunk_id,
        score=score,
        payload={"text": text, "source": source, "page": page},
    )


def test_subquestions_schema_cleans_deduplicates_and_enforces_bounds():
    parsed = Subquestions(
        subquestions=[
            "  Is leave carry-forward   allowed? ",
            "   ",
            "is leave carry-forward allowed?",
            "What is the maximum carry-forward?",
        ]
    )
    assert parsed.subquestions == [
        "Is leave carry-forward allowed?",
        "What is the maximum carry-forward?",
    ]

    with pytest.raises(ValidationError):
        Subquestions(subquestions=[])
    with pytest.raises(ValidationError):
        Subquestions(subquestions=["   ", "\n\t"])
    with pytest.raises(ValidationError):
        Subquestions(subquestions=["q1", "q2", "q3", "q4", "q5"])
    with pytest.raises(ValidationError):
        Subquestions(subquestions=["x" * (MAX_SUBQUESTION_CHARS + 1)])
    with pytest.raises(ValidationError):
        Subquestions(subquestions=["Valid?"], extra="nope")


def test_generate_subquestions_uses_json_schema_and_checks_hint_budget(monkeypatch):
    model = Mock()
    model.with_structured_output.return_value = "structured-model"
    monkeypatch.setattr(subquestions_service, "Settings", Mock(return_value="settings"))
    monkeypatch.setattr(subquestions_service, "build_model", Mock(return_value=model))
    invoke = Mock(
        return_value={"subquestions": ["Is carry-forward allowed?", "What is the maximum?"]}
    )
    monkeypatch.setattr(subquestions_service, "invoke_model", invoke)

    result = subquestions_service.generate_subquestions(
        "Can I carry leave forward and how much?",
        topic_hints="",
        owner_id="owner-1",
        chat_id="chat-1",
    )

    assert result == ["Is carry-forward allowed?", "What is the maximum?"]
    model.with_structured_output.assert_called_once_with(Subquestions, method="json_schema")
    assert invoke.call_args.kwargs["operation"] == "subquestions"
    assert invoke.call_args.kwargs["prompt_name"] == "subquestions"
    assert "None" in invoke.call_args.args[1].to_messages()[1].content

    with pytest.raises(ValueError, match="context budget"):
        subquestions_service.generate_subquestions(
            "Any question?", topic_hints="x" * (MAX_DESCRIPTION_CONTEXT_CHARS + 1)
        )


def test_retrieve_by_subquestions_runs_each_query_with_filters(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    document_ids = ["doc-1", "doc-2"]
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(
        upload_repository, "list_chat_document_ids", Mock(return_value=document_ids)
    )
    monkeypatch.setattr(
        query_variants,
        "load_chat_description_context",
        Mock(return_value="- Resume and offer letter."),
    )
    generate = Mock(return_value=["What are my skills?", "What is my salary?"])
    monkeypatch.setattr(query_variants, "generate_subquestions", generate)
    embeddings = Mock()
    embeddings.embed_query.side_effect = [[0.1, 0.2], [0.3, 0.4]]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    search = Mock(
        side_effect=[
            [_point("chunk-1", "doc-1", 0, 0.62)],
            [_point("chunk-2", "doc-2", 1, 0.54)],
        ]
    )
    monkeypatch.setattr(vector_repository, "search_chat_documents", search)
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    runs, used_fallback = retrieval.retrieve_chat_documents_by_subquestions(
        object(), owner_id, chat_id, "What are my skills and salary?"
    )

    assert used_fallback is False
    assert generate.call_args.kwargs["topic_hints"] == "- Resume and offer letter."
    assert len(runs) == 2
    assert runs[0][0] == "What are my skills?"
    assert runs[0][1].chunks[0].chunk_id == "chunk-1"
    assert runs[0][1].chunks[0].page == 1
    assert runs[1][0] == "What is my salary?"
    assert runs[1][1].chunks[0].chunk_id == "chunk-2"
    assert runs[1][1].chunks[0].page == 2
    assert search.call_args_list[0].args == ([0.1, 0.2], owner_id, chat_id, document_ids)
    assert search.call_args_list[1].args == ([0.3, 0.4], owner_id, chat_id, document_ids)


def test_retrieve_by_subquestions_rolls_back_on_context_load_error(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    db = Mock()
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=["doc-1"]))
    monkeypatch.setattr(
        query_variants, "load_chat_description_context", Mock(side_effect=RuntimeError("db down"))
    )
    generate = Mock(return_value=["What is my salary?"])
    monkeypatch.setattr(query_variants, "generate_subquestions", generate)
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.1, 0.2]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    monkeypatch.setattr(vector_repository, "search_chat_documents", Mock(return_value=[]))
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    runs, used_fallback = retrieval.retrieve_chat_documents_by_subquestions(
        db, owner_id, chat_id, "What is my salary?"
    )

    db.rollback.assert_called_once()
    assert generate.call_args.kwargs["topic_hints"] == ""
    assert used_fallback is False
    assert [q for q, _ in runs] == ["What is my salary?"]


def test_retrieve_by_subquestions_falls_back_and_short_circuits_empty_chat(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(chat_repository, "find_owned_chat", Mock(return_value=object()))
    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=["doc-1"]))
    monkeypatch.setattr(query_variants, "load_chat_description_context", Mock(return_value=""))
    monkeypatch.setattr(
        query_variants, "generate_subquestions", Mock(side_effect=RuntimeError("model error"))
    )
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.5, 0.6]
    monkeypatch.setattr("company_rag.ingestion.embeddings.create_embeddings", lambda: embeddings)
    monkeypatch.setattr(vector_repository, "search_chat_documents", Mock(return_value=[]))
    monkeypatch.setattr(
        retrieval, "RetrievalSettings", lambda: SimpleNamespace(minimum_chunk_score=0.35)
    )

    runs, used_fallback = retrieval.retrieve_chat_documents_by_subquestions(
        object(), owner_id, chat_id, "Part A and Part B?"
    )

    assert used_fallback is True
    assert [q for q, _ in runs] == ["Part A and Part B?"]

    monkeypatch.setattr(upload_repository, "list_chat_document_ids", Mock(return_value=[]))
    generate = Mock()
    monkeypatch.setattr(query_variants, "generate_subquestions", generate)
    runs_empty, fallback_empty = retrieval.retrieve_chat_documents_by_subquestions(
        object(), owner_id, chat_id, "Part A and Part B?"
    )
    assert fallback_empty is False
    assert len(runs_empty) == 1
    assert runs_empty[0][1].chunks == []
    generate.assert_not_called()


def test_compare_chat_subquestions_records_original_and_sub_results(monkeypatch):
    chat_id, owner_id = str(uuid4()), str(uuid4())
    database = object()
    monkeypatch.setattr(
        chat_repository, "find_chat", Mock(return_value=SimpleNamespace(owner_id=owner_id))
    )
    questions = [
        baseline_service.BaselineQuestion(question_id="SQ01", question="skills and salary?")
    ]
    hit_orig = SimpleNamespace(chunk_id="chunk-1", source="doc-1", page=1, score=0.41)
    hit_sub1 = SimpleNamespace(chunk_id="chunk-2", source="doc-1", page=1, score=0.65)
    hit_sub2 = SimpleNamespace(chunk_id="chunk-3", source="doc-2", page=2, score=0.58)

    monkeypatch.setattr(
        baseline_service,
        "retrieve_chat_documents_with_query",
        Mock(return_value=(SimpleNamespace(chunks=[hit_orig]), "skills and salary?", False)),
    )
    monkeypatch.setattr(
        baseline_service,
        "retrieve_chat_documents_by_subquestions",
        Mock(
            return_value=(
                [
                    ("What are my skills?", SimpleNamespace(chunks=[hit_sub1])),
                    ("What is my salary?", SimpleNamespace(chunks=[hit_sub2])),
                ],
                False,
            )
        ),
    )
    monkeypatch.setattr(
        baseline_service, "EmbeddingSettings", lambda: SimpleNamespace(embedding_model="test-model")
    )

    comparison = baseline_service.compare_chat_subquestions(database, chat_id, questions)

    assert comparison.chat_id == chat_id
    item = comparison.results[0]
    assert item.subquestions_fallback is False
    assert item.subquestions_total_elapsed_ms >= 0
    assert item.original.hits[0].chunk_id == "chunk-1"
    assert [sub.search_query for sub in item.subquestions] == [
        "What are my skills?",
        "What is my salary?",
    ]
    assert [sub.hits[0].chunk_id for sub in item.subquestions] == ["chunk-2", "chunk-3"]
