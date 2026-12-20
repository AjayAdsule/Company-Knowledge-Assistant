"""Owner-scoped direct retrieval from uploaded documents."""

from uuid import UUID

from fastapi import APIRouter, HTTPException

from company_rag.controllers.auth import CurrentUser, Db
from company_rag.repositories import document_repository
from company_rag.schemas.retrieval import DocumentRetrievalResponse
from company_rag.services.uploaded_document_retrieval_service import retrieve_chat_documents

router = APIRouter(prefix="/documents", tags=["retrieval"])


@router.post("/{chat_id}/retrieve", response_model=DocumentRetrievalResponse)
def retrieve_documents_in_chat(
    chat_id: UUID, question: dict[str, str], user: CurrentUser, db: Db
) -> DocumentRetrievalResponse:
    try:
        return retrieve_chat_documents(db, user.id, str(chat_id), question.get("question"))
    except document_repository.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except ValueError:
        raise HTTPException(422, "A valid question is required.") from None
