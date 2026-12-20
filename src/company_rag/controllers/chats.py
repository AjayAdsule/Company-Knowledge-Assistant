"""Create and list the authenticated user's chats."""

from fastapi import APIRouter

from company_rag.controllers.auth import CurrentUser, Db
from company_rag.repositories.user_repository import create_chat, list_owned_chats
from company_rag.schemas.chat import ChatResponse, CreateChatRequest

router = APIRouter(prefix="/chats", tags=["chats"])


@router.get("", response_model=list[ChatResponse])
def list_chats(user: CurrentUser, db: Db) -> list[ChatResponse]:
    """List chats owned by the signed-in user for the chat switcher."""
    return [
        ChatResponse(chat_id=chat.id, title=chat.title, created_at=chat.created_at)
        for chat in list_owned_chats(db, user.id)
    ]


@router.post("", response_model=ChatResponse, status_code=201)
def start_chat(request: CreateChatRequest, user: CurrentUser, db: Db) -> ChatResponse:
    """Create a chat owned by the signed-in user and return its server ID."""
    chat = create_chat(db, user.id, request.title)
    return ChatResponse(chat_id=chat.id, title=chat.title, created_at=chat.created_at)
