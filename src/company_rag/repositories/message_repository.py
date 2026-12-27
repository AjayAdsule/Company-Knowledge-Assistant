"""Persistence operations for owner- and chat-scoped short-term messages."""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from company_rag.models.database import Message
from company_rag.repositories.chat_repository import find_owned_chat

MessageRole = Literal["user", "assistant"]
_ALLOWED_ROLES = {"user", "assistant"}


def _require_non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must be a non-empty string")
    return cleaned


def save_message(
    db: Session,
    *,
    owner_id: str,
    chat_id: str,
    role: MessageRole,
    content: str,
    citations: list[dict[str, object]] | None = None,
) -> Message:
    """Persist one user or assistant message inside an owned chat."""
    scoped_owner = _require_non_empty(owner_id, "owner_id")
    scoped_chat = _require_non_empty(chat_id, "chat_id")
    if role not in _ALLOWED_ROLES:
        raise ValueError("role must be 'user' or 'assistant'")
    cleaned_content = _require_non_empty(content, "content")

    if find_owned_chat(db, scoped_chat, scoped_owner) is None:
        raise ValueError("Chat not found")

    message = Message(
        owner_id=scoped_owner,
        chat_id=scoped_chat,
        role=role,
        content=cleaned_content,
        citations=citations,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def list_recent_messages(
    db: Session,
    *,
    owner_id: str,
    chat_id: str,
    limit: int = 20,
) -> list[Message]:
    """Return the most recent messages for an owned chat in chronological order."""
    scoped_owner = _require_non_empty(owner_id, "owner_id")
    scoped_chat = _require_non_empty(chat_id, "chat_id")
    if limit < 1:
        raise ValueError("limit must be at least 1")

    rows = list(
        db.scalars(
            select(Message)
            .where(Message.owner_id == scoped_owner, Message.chat_id == scoped_chat)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(limit)
        )
    )
    rows.reverse()
    return rows
