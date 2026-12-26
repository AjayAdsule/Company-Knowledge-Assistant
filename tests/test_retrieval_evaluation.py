"""Verify evaluation ownership checks, metric calculations, and content-free reports."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from company_rag.schemas.answers import Answer, Citation
from company_rag.schemas.retrieval import RetrievedChunk
from company_rag.services.retrieval import evaluation
from company_rag.services.retrieval_baseline_service import BaselineQuestion


@pytest.fixture
def evaluation_setup(monkeypatch):
    chat_id = str(uuid4())
    chat = SimpleNamespace(id=chat_id, owner_id="owner")
    monkeypatch.setattr(evaluation.chat_repository, "find_chat", Mock(return_value=chat))
    monkeypatch.setattr(
        evaluation.upload_repository, "list_chat_document_ids", Mock(return_value=["resume"])
    )
    client = Mock()
    client.count.return_value = SimpleNamespace(count=1)

    @contextmanager
    def connection():
        yield client

    monkeypatch.setattr(evaluation.vector_repository, "connection", connection)
    monkeypatch.setattr(evaluation.vector_repository, "validate_collection", Mock())
    chunk = RetrievedChunk(
        chunk_id="chunk", source="resume", page=1, score=0.8, text="Private evidence"
    )
    retrieve = Mock(return_value=SimpleNamespace(chunks=[chunk]))
    monkeypatch.setattr(evaluation, "retrieve_chat_documents", retrieve)
    monkeypatch.setattr(evaluation, "retrieve_chat_documents_rrf", retrieve)
    monkeypatch.setattr(evaluation, "summarize_chat_calls", Mock(return_value=(1, 0, 20)))
    monkeypatch.setattr(
        evaluation,
        "generate_answer_from_chunks",
        Mock(
            return_value=Answer(
                answer="Private answer", citations=[Citation(source="resume", page=1)]
            )
        ),
    )
    question = BaselineQuestion(question_id="Q1", question="Private question")
    return chat_id, question, client, retrieve


def test_comparison_reports_metrics_without_exporting_content(evaluation_setup):
    chat_id, question, client, retrieve = evaluation_setup
    report = evaluation.compare_retrieval(object(), chat_id, [question], {"Q1": ["resume"]})
    for result in [report.results[0].direct, report.results[0].advanced]:
        assert result.expected_source_hits == 1
        assert result.citation_references_valid
        assert result.model_calls == 1
        assert result.total_tokens == 20
    assert "Private" not in report.model_dump_json()
    assert retrieve.call_count == 2
    assert client.count.call_args.kwargs["count_filter"].must[0].match.value == "owner"


@pytest.mark.parametrize("expected", [{}, {"Q1": []}, {"Q1": ["another-owners-document"]}])
def test_comparison_rejects_missing_or_unowned_expectations(evaluation_setup, expected):
    chat_id, question, _, retrieve = evaluation_setup
    with pytest.raises(ValueError):
        evaluation.compare_retrieval(object(), chat_id, [question], expected)
    retrieve.assert_not_called()


def test_comparison_rejects_unindexed_expected_document(evaluation_setup):
    chat_id, question, client, retrieve = evaluation_setup
    client.count.return_value = SimpleNamespace(count=0)
    with pytest.raises(ValueError, match="no indexed chunks"):
        evaluation.compare_retrieval(object(), chat_id, [question], {"Q1": ["resume"]})
    retrieve.assert_not_called()


def test_comparison_records_answer_failure(evaluation_setup, monkeypatch):
    chat_id, question, _, _ = evaluation_setup
    monkeypatch.setattr(
        evaluation,
        "generate_answer_from_chunks",
        Mock(side_effect=evaluation.AnswerGenerationError("Provider failed")),
    )
    report = evaluation.compare_retrieval(object(), chat_id, [question], {"Q1": ["resume"]})
    assert report.results[0].direct.answer_failed
    assert not report.results[0].advanced.citation_references_valid
