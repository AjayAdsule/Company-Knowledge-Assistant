"""Create and list the authenticated user's chats."""

from uuid import UUID

from fastapi import APIRouter, HTTPException

from company_rag.controllers.dependencies import CurrentUser, Db
from company_rag.repositories.chat_repository import create_chat, find_owned_chat, list_owned_chats
from company_rag.repositories.upload_repository import list_chat_uploads
from company_rag.schemas.chat import ChatDocumentResponse, ChatResponse, CreateChatRequest

router = APIRouter(prefix="/chats", tags=["chats"])


@router.get("", response_model=list[ChatResponse])
def list_chats(user: CurrentUser, db: Db) -> list[ChatResponse]:
    """List chats owned by the signed-in user for the chat switcher."""
    return [
        ChatResponse(chat_id=chat.id, title=chat.title, created_at=chat.created_at)
        for chat in list_owned_chats(db, user.id)
    ]


@router.get("/{chat_id}/documents", response_model=list[ChatDocumentResponse])
def list_chat_documents(chat_id: UUID, user: CurrentUser, db: Db) -> list[ChatDocumentResponse]:
    """List filenames attached to an owned chat without exposing other users' files."""
    parsed_chat_id = str(chat_id)
    if find_owned_chat(db, parsed_chat_id, user.id) is None:
        raise HTTPException(404, "Chat was not found.")
    return [
        ChatDocumentResponse(document_id=upload.id, filename=upload.filename)
        for upload in list_chat_uploads(db, parsed_chat_id, user.id)
    ]


@router.post("", response_model=ChatResponse, status_code=201)
def start_chat(request: CreateChatRequest, user: CurrentUser, db: Db) -> ChatResponse:
    """Create a chat owned by the signed-in user and return its server ID."""
    chat = create_chat(db, user.id, request.title)
    return ChatResponse(chat_id=chat.id, title=chat.title, created_at=chat.created_at)
