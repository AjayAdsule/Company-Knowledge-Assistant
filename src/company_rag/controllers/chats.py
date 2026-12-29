"""Create and list the authenticated user's chats."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response

from company_rag.controllers.dependencies import CurrentUser, Db
from company_rag.repositories.chat_repository import (
    create_chat,
    find_owned_chat,
    list_owned_chats,
    rename_owned_chat,
)
from company_rag.repositories.message_repository import list_recent_messages
from company_rag.repositories.upload_repository import list_chat_uploads
from company_rag.schemas.chat import (
    ChatDocumentResponse,
    ChatResponse,
    CreateChatRequest,
    UpdateChatRequest,
)
from company_rag.schemas.memory_schema import ChatMessage
from company_rag.services.chat_service import delete_chat_with_cleanup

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


@router.get("/{chat_id}/messages", response_model=list[ChatMessage])
def list_chat_messages(
    chat_id: UUID,
    user: CurrentUser,
    db: Db,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[ChatMessage]:
    parsed_chat_id = str(chat_id)
    if find_owned_chat(db, parsed_chat_id, user.id) is None:
        raise HTTPException(404, "Chat was not found.")
    return [
        ChatMessage(
            id=message.id,
            chat_id=message.chat_id,
            role=message.role,
            content=message.content,
            citations=message.citations or [],
            created_at=message.created_at,
        )
        for message in list_recent_messages(
            db,
            owner_id=user.id,
            chat_id=parsed_chat_id,
            limit=limit,
        )
    ]


@router.post("", response_model=ChatResponse, status_code=201)
def start_chat(request: CreateChatRequest, user: CurrentUser, db: Db) -> ChatResponse:
    """Create a chat owned by the signed-in user and return its server ID."""
    chat = create_chat(db, user.id, request.title)
    return ChatResponse(chat_id=chat.id, title=chat.title, created_at=chat.created_at)


@router.patch("/{chat_id}", response_model=ChatResponse)
def rename_chat(
    chat_id: UUID, request: UpdateChatRequest, user: CurrentUser, db: Db
) -> ChatResponse:
    """Rename an owned chat that appears as a notebook in the frontend."""
    chat = rename_owned_chat(db, user.id, str(chat_id), request.title)
    if chat is None:
        raise HTTPException(404, "Chat was not found.")
    return ChatResponse(chat_id=chat.id, title=chat.title, created_at=chat.created_at)


@router.delete("/{chat_id}", status_code=204)
def delete_chat(chat_id: UUID, user: CurrentUser, db: Db) -> Response:
    """Delete an owned chat along with its messages, document records, and vectors."""
    if not delete_chat_with_cleanup(db, user.id, str(chat_id)):
        raise HTTPException(404, "Chat was not found.")
    return Response(status_code=204)
