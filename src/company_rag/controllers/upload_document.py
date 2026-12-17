from fastapi import APIRouter, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from company_rag.controllers.auth import CurrentUser, Db
from company_rag.repositories import document_repository
from company_rag.schemas.document import UploadDocumentResponse
from company_rag.services.document_service import (
    UploadValidationError,
    owned_metadata,
    store_owned_pdf,
)

router = APIRouter()
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
UPLOAD_FILE = File(...)


@router.post(
    "/upload-document",
    response_model=UploadDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    user: CurrentUser, db: Db, file: UploadFile = UPLOAD_FILE
) -> UploadDocumentResponse:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        metadata = await run_in_threadpool(
            store_owned_pdf, db, user.id, file.filename, file.content_type, content
        )
    except UploadValidationError as exc:
        message = str(exc)
        code = (
            415
            if message.startswith("Upload must")
            else 413
            if len(content) > MAX_UPLOAD_BYTES
            else 400
        )
        raise HTTPException(status_code=code, detail=message) from None
    finally:
        await file.close()

    return UploadDocumentResponse.model_validate(metadata)


@router.get("/documents/{document_id}", response_model=UploadDocumentResponse)
def document_metadata(document_id: str, user: CurrentUser, db: Db):
    try:
        return UploadDocumentResponse.model_validate(owned_metadata(db, user.id, document_id))
    except document_repository.DocumentError:
        raise HTTPException(404, "Document was not found.") from None
