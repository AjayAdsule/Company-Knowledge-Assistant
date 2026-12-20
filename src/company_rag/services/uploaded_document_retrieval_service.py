"""Retrieve stored chunks from an owned uploaded document without an LLM."""

from uuid import UUID

from company_rag.core.config import RetrievalSettings
from company_rag.guardrails.input import validate_question
from company_rag.repositories import document_repository, user_repository, vector_repository
from company_rag.schemas.retrieval import DocumentRetrievalResponse, RetrievedChunk


def retrieve_chat_documents(db, owner_id: str, chat_id: str, question: object):
    """Authorize a chat and return matching stored chunks from its uploaded files."""
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        return DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=[])
    from company_rag.ingestion.embeddings import create_embeddings

    query_vector = create_embeddings().embed_query(cleaned_question)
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
    return DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=chunks)
