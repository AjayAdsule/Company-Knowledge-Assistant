"""Offline unit tests for Step 13 RRF-to-answer integration and retrieval routes."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from fastapi.testclient import TestClient

from company_rag.controllers.auth import current_user
from company_rag.core.database import get_db
from company_rag.main import create_app
from company_rag.repositories import document_repository
from company_rag.schemas.answers import Answer, Citation
from company_rag.schemas.retrieval import (
    ChatAnswerResponse,
    FusedChunk,
    FusedSearchResponse,
    MultiSearchResponse,
    StrategySearchResult,
)
from company_rag.services import policy_service
from company_rag.services import uploaded_document_retrieval_service as retrieval


def _fused_chunk(chunk_id: str, source: str, page: int, score: float) -> FusedChunk:
    return FusedChunk(
        chunk_id=chunk_id,
        text=f"evidence in {source} page {page}",
        source=source,
        page=page,
        score=score,
        rrf_score=1 / 61,
        matched_strategies=["original"],
    )


def test_answer_chat_documents_with_rrf_passes_fused_chunks_and_uses_json_schema(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    fused_response = FusedSearchResponse(
        chat_id=chat_id,
        rrf_k=60,
        chunks=[_fused_chunk("c1", "doc-1", 2, 0.72)],
    )
    monkeypatch.setattr(retrieval, "retrieve_chat_documents_rrf", Mock(return_value=fused_response))

    model = Mock()
    model.with_structured_output.return_value = "structured-answer-model"
    monkeypatch.setattr(policy_service, "Settings", Mock(return_value="settings"))
    monkeypatch.setattr(policy_service, "build_model", Mock(return_value=model))
    invoke = Mock(
        return_value={
            "answer": "You work at Fyntune Solutions.",
            "citations": [{"source": "doc-1", "page": 2}],
        }
    )
    monkeypatch.setattr(policy_service, "invoke_model", invoke)

    response = retrieval.answer_chat_documents_with_rrf(
        object(), owner_id, chat_id, "what is my current company name", include_rewrite=True
    )

    model.with_structured_output.assert_called_once_with(Answer, method="json_schema")
    assert invoke.call_args.kwargs["operation"] == "chat_answer_generation"
    assert invoke.call_args.kwargs["user_id"] == owner_id
    assert invoke.call_args.kwargs["chat_id"] == chat_id
    assert response.answer == "You work at Fyntune Solutions."
    assert response.citations == [Citation(source="doc-1", page=2)]
    assert response.chunks == fused_response.chunks


def test_answer_chat_documents_with_rrf_returns_insufficient_context_when_no_chunks(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    monkeypatch.setattr(
        retrieval,
        "retrieve_chat_documents_rrf",
        Mock(return_value=FusedSearchResponse(chat_id=chat_id, rrf_k=60, chunks=[])),
    )
    build_model = Mock(side_effect=AssertionError("empty chunks should not call LLM"))
    monkeypatch.setattr(policy_service, "build_model", build_model)

    response = retrieval.answer_chat_documents_with_rrf(object(), owner_id, chat_id, "question")

    assert response.answer == policy_service.INSUFFICIENT_CONTEXT
    assert response.citations == []
    build_model.assert_not_called()


def test_retrieval_controller_routes_multi_search_rrf_and_answer(monkeypatch):
    app = create_app()
    user = SimpleNamespace(id=str(uuid4()))
    chat_id = str(uuid4())
    app.dependency_overrides[current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: object()

    try:
        client = TestClient(app)

        multi = MultiSearchResponse(
            chat_id=chat_id,
            searches=[StrategySearchResult(strategy="original", query="q", chunks=[])],
        )
        monkeypatch.setattr(
            "company_rag.controllers.retrieval.retrieve_chat_documents_multi_search",
            Mock(return_value=multi),
        )
        res_multi = client.post(f"/documents/{chat_id}/multi-search", json={"question": "q"})
        assert res_multi.status_code == 200
        assert res_multi.json()["chat_id"] == chat_id

        fused = FusedSearchResponse(chat_id=chat_id, rrf_k=60, chunks=[])
        monkeypatch.setattr(
            "company_rag.controllers.retrieval.retrieve_chat_documents_rrf",
            Mock(return_value=fused),
        )
        res_rrf = client.post(f"/documents/{chat_id}/rrf-search", json={"question": "q"})
        assert res_rrf.status_code == 200
        assert res_rrf.json()["rrf_k"] == 60

        answered = ChatAnswerResponse(
            chat_id=chat_id,
            answer="Insufficient.",
            citations=[],
            chunks=[],
        )
        monkeypatch.setattr(
            "company_rag.controllers.retrieval.answer_chat_documents_with_rrf",
            Mock(return_value=answered),
        )
        res_answer = client.post(f"/documents/{chat_id}/answer", json={"question": "q"})
        assert res_answer.status_code == 200
        assert res_answer.json()["answer"] == "Insufficient."

        monkeypatch.setattr(
            "company_rag.controllers.retrieval.answer_chat_documents_with_rrf",
            Mock(side_effect=document_repository.DocumentError("Chat was not found.")),
        )
        assert (
            client.post(f"/documents/{chat_id}/answer", json={"question": "q"}).status_code == 404
        )

        monkeypatch.setattr(
            "company_rag.controllers.retrieval.answer_chat_documents_with_rrf",
            Mock(side_effect=policy_service.AnswerGenerationError("boom")),
        )
        assert (
            client.post(f"/documents/{chat_id}/answer", json={"question": "q"}).status_code == 503
        )
    finally:
        app.dependency_overrides.clear()
