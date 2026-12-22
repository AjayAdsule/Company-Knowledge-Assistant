"""Retrieve stored chunks from an owned uploaded document, with optional query rewriting."""

import logging
from uuid import UUID

from company_rag.core.config import RetrievalSettings
from company_rag.core.logger import safe_error_details
from company_rag.guardrails.input import validate_question
from company_rag.repositories import document_repository, user_repository, vector_repository
from company_rag.schemas.retrieval import DocumentRetrievalResponse, RetrievedChunk
from company_rag.services.document_description_service import load_chat_description_context
from company_rag.services.query_rewrite_service import rewrite_query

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


def retrieve_chat_documents_with_query(
    db, owner_id: str, chat_id: str, question: object, *, use_query_rewrite: bool = False
) -> tuple[DocumentRetrievalResponse, str, bool]:
    """Return retrieved chunks alongside the search query used and rewrite fallback flag."""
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
    else:
        search_query, used_fallback = cleaned_question, False
    from company_rag.ingestion.embeddings import create_embeddings

    query_vector = create_embeddings().embed_query(search_query)
    points = vector_repository.search_chat_documents(
        query_vector, owner_id, parsed_chat_id, document_ids
    )
    minimum_score = RetrievalSettings().minimum_chunk_score
    chunks = [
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
    return (
        DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=chunks),
        search_query,
        used_fallback,
    )


def retrieve_chat_documents(
    db, owner_id: str, chat_id: str, question: object, *, use_query_rewrite: bool = False
):
    """Authorize a chat and return matching stored chunks from its uploaded files."""
    response, _, _ = retrieve_chat_documents_with_query(
        db, owner_id, chat_id, question, use_query_rewrite=use_query_rewrite
    )
    return response
