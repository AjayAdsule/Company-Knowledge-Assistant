from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from company_rag.repositories import document_repository


class UploadValidationError(ValueError):
    """The upload is not an acceptable searchable PDF."""


MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def store_pdf(
    filename: str | None, content_type: str | None, content: bytes
) -> dict[str, str | int]:
    if content_type != "application/pdf":
        raise UploadValidationError("Upload must use application/pdf.")
    if not content:
        raise UploadValidationError("Uploaded PDF is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise UploadValidationError("Uploaded PDF exceeds the 10 MiB limit.")
    try:
        reader = PdfReader(BytesIO(content))
        has_text = any((page.extract_text() or "").strip() for page in reader.pages)
    except PdfReadError:
        raise UploadValidationError("Uploaded file is not a readable PDF.") from None
    if not reader.pages or not has_text:
        raise UploadValidationError("Uploaded PDF contains no searchable text.")

    document_id, _ = document_repository.save_upload(content)
    return {
        "document_id": document_id,
        "filename": filename or "upload.pdf",
        "content_type": "application/pdf",
        "size_bytes": len(content),
        "status": "stored",
    }


def store_owned_pdf(
    db, owner_id: str, filename: str | None, content_type: str | None, content: bytes
):
    """Persist ownership or compensate by removing this newly created file."""
    from company_rag.repositories import user_repository

    metadata = store_pdf(filename, content_type, content)
    try:
        user_repository.record_upload(db, str(metadata["document_id"]), owner_id)
    except Exception:
        db.rollback()
        document_repository.resolve_upload(str(metadata["document_id"])).unlink(missing_ok=True)
        raise
    return metadata


def owned_metadata(db, owner_id: str, document_id: str):
    """Check ownership before touching document storage."""
    from company_rag.repositories import user_repository

    if user_repository.find_owned_upload(db, document_id, owner_id) is None:
        raise document_repository.DocumentError("Document was not found.")
    path = document_repository.resolve_upload(document_id)
    return {
        "document_id": document_id,
        "filename": "upload.pdf",
        "content_type": "application/pdf",
        "size_bytes": path.stat().st_size,
        "status": "stored",
    }
