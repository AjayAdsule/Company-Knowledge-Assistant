"""Read PDFs, split their text, generate embeddings and store them in Qdrant."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from uuid import UUID

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from pypdf.errors import PdfReadError
from qdrant_client import QdrantClient

from company_rag.ingestion.chunking import split_chunks
from company_rag.ingestion.embeddings import create_embeddings
from company_rag.ingestion.pdf_loader import load_pdf
from company_rag.repositories import document_repository, user_repository, vector_repository
from company_rag.repositories.document_repository import DocumentError
from company_rag.services.document_description_service import generate_document_description


@dataclass(frozen=True)
class PdfIndexingResult:
    document_id: str
    text_page_count: int
    chunk_count: int


class EmptyDocumentError(DocumentError):
    """No searchable text was extracted."""


class PdfIndexingService:
    """Reuse one model and connection across PDFs in a session."""

    def __init__(self, qdrant_client: QdrantClient):
        self.qdrant_client = qdrant_client
        self.policy_collection_created: bool | None = None

    @cached_property
    def embedding_model(self) -> Embeddings:
        return create_embeddings()

    def index_policy_pdf(self, document_id: str) -> PdfIndexingResult:
        """Read only the selected local policy. Preserve its ID for citations and retries."""
        pdf_path = document_repository.resolve_policy(document_id)
        return self._index_pdf_file(document_id, pdf_path)

    def index_uploaded_pdf(
        self, document_id: str, owner_id: str, chat_id: str
    ) -> PdfIndexingResult:
        """Index an internal upload ID into a collection excluded from policy search."""
        pdf_path = document_repository.resolve_upload(document_id)
        return self._index_pdf_file(
            str(UUID(document_id)),
            pdf_path,
            collection_name=vector_repository.UPLOAD_COLLECTION_NAME,
            metadata={"owner_id": owner_id, "chat_id": chat_id},
        )

    def _index_pdf_file(
        self,
        document_id: str,
        pdf_path: Path,
        *,
        collection_name: str = vector_repository.COLLECTION_NAME,
        metadata: dict[str, str] | None = None,
    ) -> PdfIndexingResult:
        try:
            text_pages = load_pdf(pdf_path)
        except PdfReadError:
            raise DocumentError("Unable to read the policy PDF.") from None
        text_chunks = split_chunks(text_pages)
        if not text_chunks:
            raise EmptyDocumentError("Policy PDF contains no searchable text.")
        if collection_name == vector_repository.UPLOAD_COLLECTION_NAME:
            self._describe_uploaded_document(document_id, metadata, text_pages)
        chunk_vectors = self.embedding_model.embed_documents(
            [chunk.page_content for chunk in text_chunks]
        )
        if collection_name == vector_repository.COLLECTION_NAME:
            if self.policy_collection_created is None:
                self.policy_collection_created = vector_repository.ensure_collection(
                    self.qdrant_client
                )
            vector_repository.upsert_chunks(
                self.qdrant_client, document_id, text_chunks, chunk_vectors
            )
        else:
            vector_repository.ensure_collection(self.qdrant_client, collection_name)
            vector_repository.upsert_chunks(
                self.qdrant_client,
                document_id,
                text_chunks,
                chunk_vectors,
                collection_name=collection_name,
                metadata=metadata,
            )
        return PdfIndexingResult(document_id, len(text_pages), len(text_chunks))

    @staticmethod
    def _describe_uploaded_document(
        document_id: str, metadata: dict[str, str] | None, text_pages: Sequence[Document]
    ) -> None:
        """Persist one bounded description, while allowing indexing after model failures."""
        if metadata is None:
            raise ValueError("Uploaded document metadata is required.")
        owner_id = metadata["owner_id"]
        chat_id = metadata["chat_id"]
        state = user_repository.find_document_description_state(document_id, owner_id, chat_id)
        if state is None:
            raise DocumentError("Uploaded document ownership does not match the indexing job.")
        status, existing_description = state
        if status == "ready" and existing_description:
            return
        try:
            description = generate_document_description(
                text_pages, owner_id=owner_id, chat_id=chat_id, document_id=document_id
            )
        except Exception:
            user_repository.save_document_description(
                document_id, owner_id, chat_id, None, "failed"
            )
            return
        user_repository.save_document_description(
            document_id, owner_id, chat_id, description, "ready"
        )

    def count_policy_vectors(self) -> int:
        return vector_repository.count_points(self.qdrant_client)


@contextmanager
def open_pdf_indexer() -> Iterator[PdfIndexingService]:
    """Release the Qdrant client even if reading, embedding or writing fails."""
    with vector_repository.connection() as client:
        yield PdfIndexingService(client)


def index_policy_pdf(document_id: str) -> PdfIndexingResult:
    """Standalone entry point for a single document, without directory discovery."""
    with open_pdf_indexer() as service:
        return service.index_policy_pdf(document_id)


def index_uploaded_pdf(document_id: str, owner_id: str, chat_id: str) -> PdfIndexingResult:
    """Index a stored upload with server-verified owner and chat metadata."""
    with open_pdf_indexer() as service:
        return service.index_uploaded_pdf(document_id, owner_id, chat_id)
