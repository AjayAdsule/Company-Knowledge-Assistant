"""Offline unit tests for Step 12 Reciprocal Rank Fusion (RRF)."""

from unittest.mock import Mock
from uuid import uuid4

import pytest

from company_rag.schemas.retrieval import (
    MultiSearchResponse,
    RetrievedChunk,
    StrategySearchResult,
)
from company_rag.services.retrieval import chat_search as retrieval
from company_rag.services.retrieval import fusion as rrf_service


def _chunk(chunk_id: str, score: float, page: int = 1, source: str = "doc-1") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=f"text for {chunk_id}",
        source=source,
        page=page,
        score=score,
    )


def test_rrf_arithmetic_and_repeated_chunk_boost():
    searches = [
        StrategySearchResult(
            strategy="original",
            query="q1",
            chunks=[_chunk("a", 0.9), _chunk("b", 0.8), _chunk("a", 0.7)],  # duplicate "a" ignored
        ),
        StrategySearchResult(
            strategy="hyde",
            query="q2",
            chunks=[_chunk("b", 0.85), _chunk("c", 0.75)],
        ),
    ]

    fused = rrf_service.fuse_search_results(searches, rrf_k=60, limit=10)

    # b: rank 2 in list 1 (1/62) + rank 1 in list 2 (1/61)
    # a: rank 1 in list 1 (1/61)
    # c: rank 2 in list 2 (1/62)
    assert [chunk.chunk_id for chunk in fused] == ["b", "a", "c"]
    assert fused[0].rrf_score == pytest.approx(1 / 62 + 1 / 61)
    assert fused[0].matched_strategies == ["original", "hyde"]
    assert fused[0].score == 0.85
    assert fused[1].rrf_score == pytest.approx(1 / 61)
    assert fused[2].rrf_score == pytest.approx(1 / 62)


def test_rrf_handles_empty_lists_deterministic_ties_and_limit():
    searches = [
        StrategySearchResult(strategy="original", query="q1", chunks=[]),
        StrategySearchResult(
            strategy="rewrite",
            query="q2",
            chunks=[_chunk("z-id", 0.6), _chunk("a-id", 0.6)],
        ),
        StrategySearchResult(
            strategy="hyde",
            query="q3",
            chunks=[_chunk("a-id", 0.6), _chunk("z-id", 0.6)],
        ),
    ]

    # Both a-id and z-id have identical RRF (1/61 + 1/62) and vector score (0.6).
    # Deterministic tie-breaker orders by chunk_id ascending.
    fused = rrf_service.fuse_search_results(searches, rrf_k=60, limit=1)

    assert len(fused) == 1
    assert fused[0].chunk_id == "a-id"
    assert rrf_service.fuse_search_results([], rrf_k=60, limit=5) == []


def test_rrf_rejects_invalid_bounds():
    with pytest.raises(ValueError, match="rrf_k"):
        rrf_service.fuse_search_results([], rrf_k=0)
    with pytest.raises(ValueError, match="limit"):
        rrf_service.fuse_search_results([], limit=0)


def test_retrieve_chat_documents_rrf_fuses_multi_search_results(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    multi = MultiSearchResponse(
        chat_id=chat_id,
        searches=[
            StrategySearchResult(
                strategy="original",
                query="q",
                chunks=[_chunk("c1", 0.7)],
            ),
            StrategySearchResult(
                strategy="hyde",
                query="h",
                chunks=[_chunk("c2", 0.8), _chunk("c1", 0.75)],
            ),
        ],
    )
    monkeypatch.setattr(retrieval, "retrieve_chat_documents_multi_search", Mock(return_value=multi))

    fused = retrieval.retrieve_chat_documents_rrf(
        object(), owner_id, chat_id, "q", include_hyde=True, rrf_k=60, limit=5
    )

    assert fused.chat_id == chat_id
    assert fused.rrf_k == 60
    assert [c.chunk_id for c in fused.chunks] == ["c1", "c2"]
