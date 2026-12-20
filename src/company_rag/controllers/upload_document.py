from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from company_rag.controllers.auth import CurrentUser, Db
from company_rag.repositories import document_repository
from company_rag.repositories.user_repository import find_owned_chat
from company_rag.schemas.document import (
    DocumentEnqueueResponse,
    QueuedDocumentResponse,
    UploadDocumentResponse,
)
from company_rag.services.document_service import (
    JobAlreadyFinishedError,
    UploadEnqueueError,
    UploadValidationError,
    owned_metadata,
    retry_document_enqueue,
    upload_and_enqueue_pdf,
)

router = APIRouter()
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
UPLOAD_FILE = File(...)
CHAT_ID_FIELD = Form(...)


def enqueue_http_error(exc: UploadEnqueueError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "message": str(exc),
            "document_id": exc.document_id,
            "status": "enqueue_unconfirmed",
        },
    )


@router.post(
    "/upload-document",
    response_model=QueuedDocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    user: CurrentUser, db: Db, chat_id: UUID = CHAT_ID_FIELD, file: UploadFile = UPLOAD_FILE
) -> QueuedDocumentResponse:
    if find_owned_chat(db, str(chat_id), user.id) is None:
        raise HTTPException(404, "Chat was not found.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        response = await upload_and_enqueue_pdf(
            db, user.id, str(chat_id), file.filename, file.content_type, content
        )
    except UploadEnqueueError as exc:
        raise enqueue_http_error(exc) from None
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

    return response


@router.post(
    "/documents/{document_id}/enqueue",
    response_model=DocumentEnqueueResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_enqueue(document_id: UUID, user: CurrentUser, db: Db) -> DocumentEnqueueResponse:
    """Recover an owned upload after queue submission could not be confirmed."""
    try:
        return await retry_document_enqueue(db, user.id, str(document_id))
    except document_repository.DocumentError:
        raise HTTPException(404, "Document was not found.") from None
    except JobAlreadyFinishedError:
        raise HTTPException(409, "Indexing job already finished. Check its status.") from None
    except UploadEnqueueError as exc:
        raise enqueue_http_error(exc) from None


@router.get("/documents/{document_id}", response_model=UploadDocumentResponse)
def document_metadata(document_id: str, user: CurrentUser, db: Db):
    try:
        return UploadDocumentResponse.model_validate(owned_metadata(db, user.id, document_id))
    except document_repository.DocumentError:
        raise HTTPException(404, "Document was not found.") from None
