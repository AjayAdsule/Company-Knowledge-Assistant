"""Compare retrieval on an owned chat without exporting private text."""

from datetime import UTC, datetime
from time import perf_counter
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy.orm import Session

from company_rag.guardrails.output import CitationValidationError
from company_rag.repositories import chat_repository, upload_repository, vector_repository
from company_rag.repositories.llm_call_repository import summarize_chat_calls
from company_rag.schemas.evaluation import EvaluationMode, EvaluationQuestion, EvaluationReport
from company_rag.services.policy_service import (
    INSUFFICIENT_CONTEXT,
    AnswerGenerationError,
    generate_answer_from_chunks,
)
from company_rag.services.retrieval.chat_search import (
    retrieve_chat_documents,
    retrieve_chat_documents_rrf,
)
from company_rag.services.retrieval_baseline_service import BaselineQuestion


def _measure_mode(
    db: Session, owner_id: str, chat_id: str, question: str, expected: set[str], advanced: bool
) -> EvaluationMode:
    started_at = datetime.now(UTC)
    started = perf_counter()
    if advanced:
        result = retrieve_chat_documents_rrf(
            db,
            owner_id,
            chat_id,
            question,
            include_rewrite=True,
            include_step_back=True,
            include_subquestions=True,
            include_hyde=True,
        )
    else:
        result = retrieve_chat_documents(db, owner_id, chat_id, question)
    retrieval_ms = (perf_counter() - started) * 1000
    points = [
        SimpleNamespace(
            payload={"text": chunk.text, "source": chunk.source, "page": chunk.page - 1}
        )
        for chunk in result.chunks
    ]
    answer = None
    try:
        answer = generate_answer_from_chunks(
            question,
            points,
            owner_id=owner_id,
            chat_id=chat_id,
            operation="evaluation_answer",
            trigger_source="retrieval_evaluation",
            structured_output_method="json_schema",
        )
    except (AnswerGenerationError, CitationValidationError):
        pass
    elapsed_ms = (perf_counter() - started) * 1000
    calls, failures, tokens = summarize_chat_calls(
        db, owner_id, chat_id, started_at, datetime.now(UTC)
    )
    return EvaluationMode(
        hits=len(result.chunks),
        expected_source_hits=sum(chunk.source in expected for chunk in result.chunks),
        retrieval_ms=round(retrieval_ms, 2),
        total_ms=round(elapsed_ms, 2),
        model_calls=calls,
        failed_model_calls=failures,
        total_tokens=tokens,
        citation_count=len(answer.citations) if answer else 0,
        citation_references_valid=bool(answer)
        and all(
            any(
                chunk.source == citation.source and chunk.page == citation.page
                for chunk in result.chunks
            )
            for citation in answer.citations
        ),
        answer_failed=answer is None,
        insufficient_evidence=bool(answer and answer.answer == INSUFFICIENT_CONTEXT),
    )


def compare_retrieval(
    db: Session,
    chat_id: str,
    questions: list[BaselineQuestion],
    expected_sources: dict[str, list[str]],
) -> EvaluationReport:
    """Validate expected owned/indexed documents, then compare both modes on the same questions."""
    chat_id = str(UUID(chat_id))
    chat = chat_repository.find_chat(db, chat_id)
    if chat is None:
        raise ValueError("Chat was not found.")
    owned = set(upload_repository.list_chat_document_ids(db, chat_id, chat.owner_id))
    question_ids = {question.question_id for question in questions}
    if set(expected_sources) != question_ids or any(not ids for ids in expected_sources.values()):
        raise ValueError("Provide nonempty expected document IDs for every question.")
    expected = {document_id for ids in expected_sources.values() for document_id in ids}
    if not expected <= owned:
        raise ValueError("Expected documents must belong to the selected chat and owner.")
    with vector_repository.connection() as client:
        vector_repository.validate_collection(client, vector_repository.UPLOAD_COLLECTION_NAME)
        for document_id in sorted(expected):
            count = client.count(
                vector_repository.UPLOAD_COLLECTION_NAME,
                count_filter=vector_repository._build_chat_document_filter(
                    chat.owner_id, chat_id, [document_id]
                ),
                exact=True,
            ).count
            if count == 0:
                raise ValueError("An expected document has no indexed chunks.")
    report = EvaluationReport()
    for question in questions:
        sources = set(expected_sources[question.question_id])
        report.results.append(
            EvaluationQuestion(
                question_id=question.question_id,
                direct=_measure_mode(db, chat.owner_id, chat_id, question.question, sources, False),
                advanced=_measure_mode(
                    db, chat.owner_id, chat_id, question.question, sources, True
                ),
            )
        )
    return report
