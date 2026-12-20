"""Record the current policy retrieval behavior before strategy changes."""

from datetime import UTC, datetime
from time import perf_counter

from company_rag.core.config import EmbeddingSettings
from company_rag.repositories.vector_repository import COLLECTION_NAME
from company_rag.schemas.retrieval_baseline import (
    BaselineHit,
    BaselineQuestionResult,
    RetrievalBaseline,
)
from company_rag.services.retrieval_service import retrieve_chunks

BASELINE_QUESTIONS = (
    ("B01", "How many annual leave days do full-time employees receive per calendar year?"),
    ("B02", "Within how many days must I submit an expense claim?"),
    ("B03", "When must a new hire complete security awareness training?"),
    (
        "B04",
        "How many days per week may full-time employees work remotely after completing probation?",
    ),
    ("B05", "What is the minimum password length?"),
)


def record_retrieval_baseline() -> RetrievalBaseline:
    """Run fixed questions through the same guarded retrieval path as policy answers."""
    results = []
    for question_id, question in BASELINE_QUESTIONS:
        started = perf_counter()
        points = retrieve_chunks(question)
        elapsed_ms = (perf_counter() - started) * 1000
        hits = []
        for point in points:
            payload = point.payload or {}
            hits.append(
                BaselineHit(
                    chunk_id=str(point.id),
                    source=payload["source"],
                    page=payload["page"] + 1,
                    score=point.score,
                )
            )
        results.append(
            BaselineQuestionResult(
                question_id=question_id,
                question=question,
                elapsed_ms=elapsed_ms,
                hits=hits,
            )
        )
    return RetrievalBaseline(
        recorded_at=datetime.now(UTC),
        collection=COLLECTION_NAME,
        embedding_model=EmbeddingSettings().embedding_model,
        results=results,
    )
