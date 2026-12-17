"""Screen questions before embedding or accessing the vector store."""

from qdrant_client.models import ScoredPoint

from company_rag.ingestion.embeddings import create_embeddings
from company_rag.repositories import vector_repository
from company_rag.scope_guardrails import guard_question


def retrieve_chunks(question: str) -> list[ScoredPoint]:
    question = guard_question(question)
    query = create_embeddings().embed_query(question)
    return vector_repository.search(query)
