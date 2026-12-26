from io import BytesIO
from typing import Literal

from pydantic import ValidationError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy.orm import Session

from company_rag.repositories import pdf_storage, upload_repository
from company_rag.repositories.job_repository import find_job_state
from company_rag.schemas.document import DocumentEnqueueResponse, QueuedDocumentResponse
from company_rag.schemas.job import IngestionJobPayload
from company_rag.services.queue_service import EnqueueError, enqueue_document


class UploadValidationError(ValueError):
    """The upload is not an acceptable searchable PDF."""

    def __init__(
        self,
        message: str,
        reason: Literal["invalid_pdf", "media_type", "too_large"] = "invalid_pdf",
    ):
        super().__init__(message)
        self.reason = reason


class UploadEnqueueError(RuntimeError):
    """The upload is stored but queue submission could not be confirmed."""

    def __init__(self, document_id: str):
        super().__init__("Document saved, but enqueue could not be confirmed.")
        self.document_id = document_id


class JobAlreadyFinishedError(ValueError):
    """A retained job has finished and cannot be resubmitted as a new job."""


MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def store_pdf(
    filename: str | None, content_type: str | None, content: bytes
) -> dict[str, str | int]:
    """Validate searchable PDF bytes and save them under a generated document ID."""
    if content_type != "application/pdf":
        raise UploadValidationError("Upload must use application/pdf.", "media_type")
    if not content:
        raise UploadValidationError("Uploaded PDF is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise UploadValidationError("Uploaded PDF exceeds the 10 MiB limit.", "too_large")
    try:
        reader = PdfReader(BytesIO(content))
        has_text = any((page.extract_text() or "").strip() for page in reader.pages)
    except PdfReadError:
        raise UploadValidationError("Uploaded file is not a readable PDF.") from None
    if not reader.pages or not has_text:
        raise UploadValidationError("Uploaded PDF contains no searchable text.")

    document_id, _ = pdf_storage.save_upload(content)
    return {
        "document_id": document_id,
        "filename": filename or "upload.pdf",
        "content_type": "application/pdf",
        "size_bytes": len(content),
        "status": "stored",
    }


def store_owned_pdf(
    db: Session,
    owner_id: str,
    chat_id: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
):
    """Persist ownership or compensate by removing this newly created file."""
    metadata = store_pdf(filename, content_type, content)
    try:
        upload_repository.record_upload(
            db, str(metadata["document_id"]), owner_id, chat_id, str(metadata["filename"])
        )
    except Exception:
        db.rollback()
        pdf_storage.resolve_upload(str(metadata["document_id"])).unlink(missing_ok=True)
        raise
    return metadata


async def upload_and_enqueue_pdf(
    db: Session,
    owner_id: str,
    chat_id: str,
    filename: str | None,
    content_type: str | None,
    content: bytes,
) -> QueuedDocumentResponse:
    """Save ownership on the calling worker thread, then submit its ID for indexing."""
    metadata = store_owned_pdf(db, owner_id, chat_id, filename, content_type, content)
    document_id = str(metadata["document_id"])
    payload = IngestionJobPayload(document_id=document_id, owner_id=owner_id, chat_id=chat_id)
    try:
        job_id = await enqueue_document(payload)
    except EnqueueError:
        # Redis may already hold the job. Preserve its file and ownership record.
        raise UploadEnqueueError(document_id) from None
    return QueuedDocumentResponse.model_validate({**metadata, "status": "queued", "job_id": job_id})


async def retry_document_enqueue(
    db: Session, owner_id: str, document_id: str
) -> DocumentEnqueueResponse:
    """Submit a missing job or return an existing pending job for an owned upload."""
    owned_metadata(db, owner_id, document_id)
    upload_row = upload_repository.find_owned_upload(db, document_id, owner_id)
    if upload_row is None:
        raise pdf_storage.DocumentError("Document was not found.")
    payload = IngestionJobPayload(
        document_id=document_id, owner_id=owner_id, chat_id=upload_row.chat_id
    )
    job_id = f"index-{payload.document_id}"
    try:
        existing = await find_job_state(job_id)
    except Exception:
        raise UploadEnqueueError(document_id) from None
    if existing is not None:
        stored_payload, state = existing
        try:
            matching_document = IngestionJobPayload.model_validate(stored_payload) == payload
        except ValidationError:
            matching_document = False
        if not matching_document:
            raise UploadEnqueueError(document_id)
        if state in {"completed", "failed"}:
            raise JobAlreadyFinishedError("Indexing job already finished. Check its status.")
        if state in {"wait", "waiting", "delayed", "prioritized", "waiting-children", "active"}:
            return DocumentEnqueueResponse(document_id=document_id, job_id=job_id)
        raise UploadEnqueueError(document_id)
    try:
        job_id = await enqueue_document(payload)
    except EnqueueError:
        raise UploadEnqueueError(document_id) from None
    return DocumentEnqueueResponse(document_id=document_id, job_id=job_id)


def owned_metadata(db: Session, owner_id: str, document_id: str):
    """Check ownership before touching document storage."""
    from company_rag.repositories import upload_repository

    upload = upload_repository.find_owned_upload(db, document_id, owner_id)
    if upload is None:
        raise pdf_storage.DocumentError("Document was not found.")
    path = pdf_storage.resolve_upload(document_id)
    return {
        "document_id": document_id,
        "filename": upload.filename,
        "content_type": "application/pdf",
        "size_bytes": path.stat().st_size,
        "status": "stored",
    }
