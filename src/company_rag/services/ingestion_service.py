"""Index a single policy or reuse the same model and connection for a batch."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property

from langchain_core.embeddings import Embeddings
from pypdf.errors import PdfReadError
from qdrant_client import QdrantClient

from company_rag.ingestion.chunking import split_chunks
from company_rag.ingestion.embeddings import create_embeddings
from company_rag.ingestion.pdf_loader import load_pdf
from company_rag.repositories import document_repository, vector_repository
from company_rag.repositories.document_repository import DocumentError


@dataclass(frozen=True)
class IngestionResult:
    source: str
    pages: int
    chunks: int


class EmptyDocumentError(DocumentError):
    """No searchable text was extracted."""


class IngestionService:
    """Reuse one model and connection across documents in a session."""

    def __init__(self, client: QdrantClient):
        self.client = client
        self.collection_created: bool | None = None

    @cached_property
    def embeddings(self) -> Embeddings:
        return create_embeddings()

    def ingest_document(self, document_id: str) -> IngestionResult:
        """Read only the selected local policy. Preserve its ID for citations and retries."""
        path = document_repository.resolve_policy(document_id)
        try:
            documents = load_pdf(path)
        except PdfReadError:
            raise DocumentError("Unable to read the policy PDF.") from None
        chunks = split_chunks(documents)
        if not chunks:
            raise EmptyDocumentError("Policy PDF contains no searchable text.")
        vectors = self.embeddings.embed_documents([chunk.page_content for chunk in chunks])
        if self.collection_created is None:
            self.collection_created = vector_repository.ensure_collection(self.client)
        vector_repository.upsert_chunks(self.client, document_id, chunks, vectors)
        return IngestionResult(document_id, len(documents), len(chunks))

    def count_points(self) -> int:
        return vector_repository.count_points(self.client)


@contextmanager
def open_ingestion() -> Iterator[IngestionService]:
    """Release the Qdrant client even if reading, embedding or writing fails."""
    with vector_repository.connection() as client:
        yield IngestionService(client)


def ingest_document(document_id: str) -> IngestionResult:
    """Standalone entry point for a single document, without directory discovery."""
    with open_ingestion() as service:
        return service.ingest_document(document_id)
