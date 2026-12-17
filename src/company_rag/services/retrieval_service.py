"""Screen questions before embedding or accessing the vector store."""

from qdrant_client.models import ScoredPoint

from company_rag.guardrails.scope import guard_question
from company_rag.ingestion.embeddings import create_embeddings
from company_rag.repositories import vector_repository


def retrieve_chunks(question: str) -> list[ScoredPoint]:
    question = guard_question(question)
    query = create_embeddings().embed_query(question)
    return vector_repository.search(query)
