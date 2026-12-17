from fastapi import APIRouter, File, HTTPException, UploadFile, status

from company_rag.models.document import UploadDocumentResponse
from company_rag.services.document_service import UploadValidationError, store_pdf

router = APIRouter()
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
UPLOAD_FILE = File(...)


@router.post(
    "/upload-document",
    response_model=UploadDocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(file: UploadFile = UPLOAD_FILE) -> UploadDocumentResponse:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        metadata = store_pdf(file.filename, file.content_type, content)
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
