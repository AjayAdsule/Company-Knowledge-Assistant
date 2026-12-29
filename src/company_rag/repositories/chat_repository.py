"""Persistence operations for Chat records."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from company_rag.models.database import Chat, Message, UploadedDocument


def create_chat(db: Session, owner_id: str, title: str = "New chat") -> Chat:
    chat = Chat(owner_id=owner_id, title=title)
    db.add(chat)
    db.commit()
    return chat


def rename_owned_chat(db: Session, owner_id: str, chat_id: str, title: str) -> Chat | None:
    chat = find_owned_chat(db, chat_id, owner_id)
    if chat is None:
        return None
    chat.title = title.strip()
    db.commit()
    db.refresh(chat)
    return chat


def find_owned_chat(db: Session, chat_id: str, owner_id: str) -> Chat | None:
    return db.scalar(select(Chat).where(Chat.id == chat_id, Chat.owner_id == owner_id))


def find_chat(db: Session, chat_id: str) -> Chat | None:
    """Find a chat for a local baseline command; no HTTP access uses this helper."""
    return db.get(Chat, chat_id)


def list_owned_chats(db: Session, owner_id: str) -> list[Chat]:
    """Return one user's chats, newest first, without exposing other owners."""
    return list(
        db.scalars(
            select(Chat).where(Chat.owner_id == owner_id).order_by(Chat.created_at.desc(), Chat.id)
        )
    )


def delete_owned_chat(db: Session, owner_id: str, chat_id: str) -> bool:
    """Delete an owned chat along with its messages and uploaded document rows."""
    chat = find_owned_chat(db, chat_id, owner_id)
    if chat is None:
        return False
    db.execute(delete(Message).where(Message.owner_id == owner_id, Message.chat_id == chat_id))
    db.execute(
        delete(UploadedDocument).where(
            UploadedDocument.owner_id == owner_id, UploadedDocument.chat_id == chat_id
        )
    )
    db.delete(chat)
    db.commit()
    return True
