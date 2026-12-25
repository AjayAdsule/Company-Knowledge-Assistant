"""Reciprocal Rank Fusion (RRF) for merging ranked retrieval lists."""

from collections.abc import Sequence

from company_rag.schemas.retrieval import (
    FusedChunk,
    RetrievedChunk,
    StrategySearchResult,
)


def fuse_search_results(
    searches: Sequence[StrategySearchResult],
    *,
    rrf_k: int = 60,
    limit: int = 10,
) -> list[FusedChunk]:
    """Merge ranked strategy results into one deduplicated list using 1-based RRF."""
    if rrf_k < 1:
        raise ValueError("rrf_k must be at least 1.")
    if limit < 1:
        raise ValueError("limit must be at least 1.")

    rrf_scores: dict[str, float] = {}
    best_chunks: dict[str, RetrievedChunk] = {}
    matched_strategies: dict[str, list[str]] = {}

    for search in searches:
        seen_in_list: set[str] = set()
        for rank, chunk in enumerate(search.chunks, start=1):
            if chunk.chunk_id in seen_in_list:
                continue
            seen_in_list.add(chunk.chunk_id)

            rrf_scores[chunk.chunk_id] = rrf_scores.get(chunk.chunk_id, 0.0) + 1.0 / (rrf_k + rank)

            existing = best_chunks.get(chunk.chunk_id)
            if existing is None or chunk.score > existing.score:
                best_chunks[chunk.chunk_id] = chunk

            strategies = matched_strategies.setdefault(chunk.chunk_id, [])
            if search.strategy not in strategies:
                strategies.append(search.strategy)

    ranked_ids = sorted(
        rrf_scores,
        key=lambda cid: (-rrf_scores[cid], -best_chunks[cid].score, cid),
    )

    return [
        FusedChunk(
            chunk_id=cid,
            text=best_chunks[cid].text,
            source=best_chunks[cid].source,
            page=best_chunks[cid].page,
            score=best_chunks[cid].score,
            rrf_score=rrf_scores[cid],
            matched_strategies=matched_strategies[cid],
        )
        for cid in ranked_ids[:limit]
    ]
