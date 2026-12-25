"""Record baseline retrieval results for questions about one uploaded-document chat."""

import json
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from company_rag.core.config import EmbeddingSettings
from company_rag.repositories import user_repository, vector_repository
from company_rag.schemas.retrieval_baseline import (
    BaselineHit,
    BaselineQuestionResult,
    ComparisonModeResult,
    HydeComparison,
    HydeComparisonItem,
    QueryRewriteComparison,
    RetrievalBaseline,
    RewriteComparisonItem,
    StepBackComparison,
    StepBackComparisonItem,
    SubquestionResult,
    SubquestionsComparison,
    SubquestionsComparisonItem,
)
from company_rag.services.uploaded_document_retrieval_service import (
    retrieve_chat_documents_by_subquestions,
    retrieve_chat_documents_with_hyde,
    retrieve_chat_documents_with_query,
)


class BaselineQuestion(BaseModel):
    """One stable question label and question text supplied in a JSON file."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question_id: str = Field(min_length=1, max_length=40)
    question: str = Field(min_length=1, max_length=2000)


def load_baseline_questions(path: Path) -> list[BaselineQuestion]:
    """Read a nonempty JSON array of uniquely labeled questions."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list) or not raw:
            raise ValueError("Question file must contain a nonempty JSON array.")
        questions = [BaselineQuestion.model_validate(item) for item in raw]
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        raise ValueError("Could not read valid baseline questions from the JSON file.") from exc
    identifiers = [item.question_id for item in questions]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Question IDs in the baseline file must be unique.")
    return questions


def _run_question(
    db: Session,
    owner_id: str,
    chat_id: str,
    item: BaselineQuestion,
    *,
    use_query_rewrite: bool = False,
    use_step_back: bool = False,
) -> tuple[ComparisonModeResult, bool]:
    """Measure one chat retrieval call, keeping the query used and fallback status."""
    started = perf_counter()
    strategy_kwargs: dict[str, bool] = {"use_query_rewrite": use_query_rewrite}
    if use_step_back:
        strategy_kwargs["use_step_back"] = True
    response, search_query, used_fallback = retrieve_chat_documents_with_query(
        db,
        owner_id,
        chat_id,
        item.question,
        **strategy_kwargs,
    )
    elapsed_ms = (perf_counter() - started) * 1000
    hits = [
        BaselineHit(
            chunk_id=point.chunk_id,
            source=point.source,
            page=point.page,
            score=point.score,
        )
        for point in response.chunks
    ]
    return (
        ComparisonModeResult(
            search_query=search_query,
            elapsed_ms=elapsed_ms,
            hits=hits,
        ),
        used_fallback,
    )


def record_chat_retrieval_baseline(
    db: Session, chat_id: str, questions: list[BaselineQuestion]
) -> RetrievalBaseline:
    """Measure direct retrieval for one chat's files without calling an LLM."""
    canonical_chat_id = str(UUID(chat_id))
    chat = user_repository.find_chat(db, canonical_chat_id)
    if chat is None:
        raise ValueError("Chat was not found.")

    results = []
    for item in questions:
        run, _ = _run_question(db, chat.owner_id, canonical_chat_id, item)
        results.append(
            BaselineQuestionResult(
                question_id=item.question_id,
                question=item.question,
                elapsed_ms=run.elapsed_ms,
                hits=run.hits,
            )
        )
    return RetrievalBaseline(
        recorded_at=datetime.now(UTC),
        collection=vector_repository.UPLOAD_COLLECTION_NAME,
        embedding_model=EmbeddingSettings().embedding_model,
        chat_id=canonical_chat_id,
        results=results,
    )


def compare_chat_query_rewrite(
    db: Session, chat_id: str, questions: list[BaselineQuestion]
) -> QueryRewriteComparison:
    """Compare original-query and rewritten-query retrieval on the same chat and questions."""
    canonical_chat_id = str(UUID(chat_id))
    chat = user_repository.find_chat(db, canonical_chat_id)
    if chat is None:
        raise ValueError("Chat was not found.")

    results = []
    for item in questions:
        original, _ = _run_question(db, chat.owner_id, canonical_chat_id, item)
        rewritten, rewrite_fallback = _run_question(
            db, chat.owner_id, canonical_chat_id, item, use_query_rewrite=True
        )
        results.append(
            RewriteComparisonItem(
                question_id=item.question_id,
                question=item.question,
                rewrite_fallback=rewrite_fallback,
                original=original,
                rewritten=rewritten,
            )
        )
    return QueryRewriteComparison(
        recorded_at=datetime.now(UTC),
        collection=vector_repository.UPLOAD_COLLECTION_NAME,
        embedding_model=EmbeddingSettings().embedding_model,
        chat_id=canonical_chat_id,
        results=results,
    )


def compare_chat_step_back(
    db: Session, chat_id: str, questions: list[BaselineQuestion]
) -> StepBackComparison:
    """Compare original-query and step-back retrieval on the same chat and questions."""
    canonical_chat_id = str(UUID(chat_id))
    chat = user_repository.find_chat(db, canonical_chat_id)
    if chat is None:
        raise ValueError("Chat was not found.")

    results = []
    for item in questions:
        original, _ = _run_question(db, chat.owner_id, canonical_chat_id, item)
        step_back, step_back_fallback = _run_question(
            db, chat.owner_id, canonical_chat_id, item, use_step_back=True
        )
        results.append(
            StepBackComparisonItem(
                question_id=item.question_id,
                question=item.question,
                step_back_fallback=step_back_fallback,
                original=original,
                step_back=step_back,
            )
        )
    return StepBackComparison(
        recorded_at=datetime.now(UTC),
        collection=vector_repository.UPLOAD_COLLECTION_NAME,
        embedding_model=EmbeddingSettings().embedding_model,
        chat_id=canonical_chat_id,
        results=results,
    )


def compare_chat_subquestions(
    db: Session, chat_id: str, questions: list[BaselineQuestion]
) -> SubquestionsComparison:
    """Compare original-query retrieval against decomposed subquestion retrieval."""
    canonical_chat_id = str(UUID(chat_id))
    chat = user_repository.find_chat(db, canonical_chat_id)
    if chat is None:
        raise ValueError("Chat was not found.")

    results = []
    for item in questions:
        original, _ = _run_question(db, chat.owner_id, canonical_chat_id, item)
        started = perf_counter()
        sub_runs, subquestions_fallback = retrieve_chat_documents_by_subquestions(
            db, chat.owner_id, canonical_chat_id, item.question
        )
        total_elapsed_ms = (perf_counter() - started) * 1000
        subquestions = [
            SubquestionResult(
                search_query=search_query,
                hits=[
                    BaselineHit(
                        chunk_id=point.chunk_id,
                        source=point.source,
                        page=point.page,
                        score=point.score,
                    )
                    for point in response.chunks
                ],
            )
            for search_query, response in sub_runs
        ]
        results.append(
            SubquestionsComparisonItem(
                question_id=item.question_id,
                question=item.question,
                subquestions_fallback=subquestions_fallback,
                subquestions_total_elapsed_ms=total_elapsed_ms,
                original=original,
                subquestions=subquestions,
            )
        )
    return SubquestionsComparison(
        recorded_at=datetime.now(UTC),
        collection=vector_repository.UPLOAD_COLLECTION_NAME,
        embedding_model=EmbeddingSettings().embedding_model,
        chat_id=canonical_chat_id,
        results=results,
    )


def compare_chat_hyde(
    db: Session, chat_id: str, questions: list[BaselineQuestion]
) -> HydeComparison:
    """Compare original-query and HyDE retrieval on the same chat and questions."""
    canonical_chat_id = str(UUID(chat_id))
    chat = user_repository.find_chat(db, canonical_chat_id)
    if chat is None:
        raise ValueError("Chat was not found.")

    results = []
    for item in questions:
        original, _ = _run_question(db, chat.owner_id, canonical_chat_id, item)
        started = perf_counter()
        response, search_query, hyde_fallback = retrieve_chat_documents_with_hyde(
            db, chat.owner_id, canonical_chat_id, item.question
        )
        elapsed_ms = (perf_counter() - started) * 1000
        hits = [
            BaselineHit(
                chunk_id=point.chunk_id,
                source=point.source,
                page=point.page,
                score=point.score,
            )
            for point in response.chunks
        ]
        results.append(
            HydeComparisonItem(
                question_id=item.question_id,
                question=item.question,
                hyde_fallback=hyde_fallback,
                original=original,
                hyde=ComparisonModeResult(
                    search_query=search_query,
                    elapsed_ms=elapsed_ms,
                    hits=hits,
                ),
            )
        )
    return HydeComparison(
        recorded_at=datetime.now(UTC),
        collection=vector_repository.UPLOAD_COLLECTION_NAME,
        embedding_model=EmbeddingSettings().embedding_model,
        chat_id=canonical_chat_id,
        results=results,
    )
