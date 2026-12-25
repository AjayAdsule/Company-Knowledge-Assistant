"""Retrieve stored chunks from an owned uploaded document, with optional query strategies."""

import logging
from uuid import UUID

from company_rag.core.config import RetrievalSettings
from company_rag.core.logger import safe_error_details
from company_rag.guardrails.input import validate_question
from company_rag.repositories import document_repository, user_repository, vector_repository
from company_rag.schemas.retrieval import DocumentRetrievalResponse, RetrievedChunk
from company_rag.services.document_description_service import load_chat_description_context
from company_rag.services.hyde_service import generate_hyde_passage
from company_rag.services.query_rewrite_service import rewrite_query
from company_rag.services.step_back_service import generate_step_back_question
from company_rag.services.subquestions_service import generate_subquestions

logger = logging.getLogger("company_rag.retrieval")


def _resolve_search_query(db, owner_id: str, chat_id: str, question: str) -> tuple[str, bool]:
    """Rewrite a validated question with chat topic hints, returning (query, used_fallback)."""
    topic_hints = ""
    try:
        topic_hints = load_chat_description_context(db, owner_id, chat_id)
    except Exception as exc:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.warning(
            "Description context load failed; rewriting without hints error=(%s)",
            safe_error_details(exc),
        )
    try:
        rewritten = rewrite_query(
            question,
            topic_hints=topic_hints,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return rewritten, False
    except Exception as exc:
        logger.warning(
            "Query rewrite failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return question, True


def _resolve_step_back_query(owner_id: str, chat_id: str, question: str) -> tuple[str, bool]:
    """Generate a broader step-back search query, returning (query, used_fallback)."""
    try:
        step_back = generate_step_back_question(
            question,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return step_back, False
    except Exception as exc:
        logger.warning(
            "Step-back question failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return question, True


def _resolve_subquestions(db, owner_id: str, chat_id: str, question: str) -> tuple[list[str], bool]:
    """Generate distinct subquestions with chat topic hints, returning (queries, used_fallback)."""
    topic_hints = ""
    try:
        topic_hints = load_chat_description_context(db, owner_id, chat_id)
    except Exception as exc:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.warning(
            "Description context load failed; decomposing without hints error=(%s)",
            safe_error_details(exc),
        )
    try:
        subquestions = generate_subquestions(
            question,
            topic_hints=topic_hints,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return subquestions, False
    except Exception as exc:
        logger.warning(
            "Subquestions generation failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return [question], True


def _resolve_hyde_query(db, owner_id: str, chat_id: str, question: str) -> tuple[str, bool]:
    """Generate a hypothetical search passage with topic hints, returning (query, fallback)."""
    topic_hints = ""
    try:
        topic_hints = load_chat_description_context(db, owner_id, chat_id)
    except Exception as exc:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.warning(
            "Description context load failed; generating HyDE without hints error=(%s)",
            safe_error_details(exc),
        )
    try:
        passage = generate_hyde_passage(
            question,
            topic_hints=topic_hints,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return passage, False
    except Exception as exc:
        logger.warning(
            "HyDE generation failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return question, True


def _search_chat_chunks(
    owner_id: str, parsed_chat_id: str, document_ids: list[str], search_query: str
) -> list[RetrievedChunk]:
    """Embed one search text and return score-filtered chunks scoped to the owned chat."""
    from company_rag.ingestion.embeddings import create_embeddings

    query_vector = create_embeddings().embed_query(search_query)
    points = vector_repository.search_chat_documents(
        query_vector, owner_id, parsed_chat_id, document_ids
    )
    minimum_score = RetrievalSettings().minimum_chunk_score
    return [
        RetrievedChunk(
            chunk_id=str(point.id),
            text=str(point.payload["text"]),
            source=str(point.payload["source"]),
            page=int(point.payload["page"]) + 1,
            score=float(point.score),
        )
        for point in points
        if point.score >= minimum_score
        and point.payload
        and {"text", "source", "page"}.issubset(point.payload)
    ]


def retrieve_chat_documents_with_query(
    db,
    owner_id: str,
    chat_id: str,
    question: object,
    *,
    use_query_rewrite: bool = False,
    use_step_back: bool = False,
) -> tuple[DocumentRetrievalResponse, str, bool]:
    """Return retrieved chunks alongside the search query used and strategy fallback flag."""
    if use_query_rewrite and use_step_back:
        raise ValueError("Choose either query rewrite or step-back search for a single query.")
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        return DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=[]), cleaned_question, False
    if use_query_rewrite:
        search_query, used_fallback = _resolve_search_query(
            db, owner_id, parsed_chat_id, cleaned_question
        )
    elif use_step_back:
        search_query, used_fallback = _resolve_step_back_query(
            owner_id, parsed_chat_id, cleaned_question
        )
    else:
        search_query, used_fallback = cleaned_question, False
    chunks = _search_chat_chunks(owner_id, parsed_chat_id, document_ids, search_query)
    return (
        DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=chunks),
        search_query,
        used_fallback,
    )


def retrieve_chat_documents_by_subquestions(
    db, owner_id: str, chat_id: str, question: object
) -> tuple[list[tuple[str, DocumentRetrievalResponse]], bool]:
    """Decompose a question into subquestions and retrieve chunks for each one."""
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        empty = DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=[])
        return [(cleaned_question, empty)], False
    subquestions, used_fallback = _resolve_subquestions(
        db, owner_id, parsed_chat_id, cleaned_question
    )
    results = [
        (
            subquery,
            DocumentRetrievalResponse(
                chat_id=parsed_chat_id,
                chunks=_search_chat_chunks(owner_id, parsed_chat_id, document_ids, subquery),
            ),
        )
        for subquery in subquestions
    ]
    return results, used_fallback


def retrieve_chat_documents_with_hyde(
    db, owner_id: str, chat_id: str, question: object
) -> tuple[DocumentRetrievalResponse, str, bool]:
    """Search real chat chunks using a hypothetical answer passage (never indexed or cited)."""
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        return DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=[]), cleaned_question, False
    search_text, used_fallback = _resolve_hyde_query(db, owner_id, parsed_chat_id, cleaned_question)
    chunks = _search_chat_chunks(owner_id, parsed_chat_id, document_ids, search_text)
    return (
        DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=chunks),
        search_text,
        used_fallback,
    )


def retrieve_chat_documents(
    db,
    owner_id: str,
    chat_id: str,
    question: object,
    *,
    use_query_rewrite: bool = False,
    use_step_back: bool = False,
):
    """Authorize a chat and return matching stored chunks from its uploaded files."""
    response, _, _ = retrieve_chat_documents_with_query(
        db,
        owner_id,
        chat_id,
        question,
        use_query_rewrite=use_query_rewrite,
        use_step_back=use_step_back,
    )
    return response
