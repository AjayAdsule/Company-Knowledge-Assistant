import asyncio
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from company_rag.controllers.dependencies import CurrentUser, Db
from company_rag.repositories import pdf_storage
from company_rag.repositories.chat_repository import find_owned_chat
from company_rag.schemas.document import (
    DocumentEnqueueResponse,
    QueuedDocumentResponse,
    UploadDocumentResponse,
)
from company_rag.services.documents.upload import (
    MAX_UPLOAD_BYTES,
    JobAlreadyFinishedError,
    UploadEnqueueError,
    UploadValidationError,
    owned_metadata,
    retry_document_enqueue,
    upload_and_enqueue_pdf,
)

router = APIRouter()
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
def upload_document(
    user: CurrentUser, db: Db, chat_id: UUID = CHAT_ID_FIELD, file: UploadFile = UPLOAD_FILE
) -> QueuedDocumentResponse:
    try:
        with Session(db.get_bind(), expire_on_commit=False) as upload_db:
            if find_owned_chat(upload_db, str(chat_id), user.id) is None:
                raise HTTPException(404, "Chat was not found.")
            content = file.file.read(MAX_UPLOAD_BYTES + 1)
            response = asyncio.run(
                upload_and_enqueue_pdf(
                    upload_db, user.id, str(chat_id), file.filename, file.content_type, content
                )
            )
    except UploadEnqueueError as exc:
        raise enqueue_http_error(exc) from None
    except UploadValidationError as exc:
        code = {"media_type": 415, "too_large": 413, "invalid_pdf": 400}[exc.reason]
        raise HTTPException(status_code=code, detail=str(exc)) from None
    finally:
        file.file.close()

    return response


@router.post(
    "/documents/{document_id}/enqueue",
    response_model=DocumentEnqueueResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_enqueue(document_id: UUID, user: CurrentUser, db: Db) -> DocumentEnqueueResponse:
    """Recover an owned upload after queue submission could not be confirmed."""
    try:
        with Session(db.get_bind(), expire_on_commit=False) as upload_db:
            return asyncio.run(retry_document_enqueue(upload_db, user.id, str(document_id)))
    except pdf_storage.DocumentError:
        raise HTTPException(404, "Document was not found.") from None
    except JobAlreadyFinishedError:
        raise HTTPException(409, "Indexing job already finished. Check its status.") from None
    except UploadEnqueueError as exc:
        raise enqueue_http_error(exc) from None


@router.get("/documents/{document_id}", response_model=UploadDocumentResponse)
def document_metadata(document_id: str, user: CurrentUser, db: Db):
    try:
        return UploadDocumentResponse.model_validate(owned_metadata(db, user.id, document_id))
    except pdf_storage.DocumentError:
        raise HTTPException(404, "Document was not found.") from None
