"""Database access for accounts and upload ownership."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from company_rag.models.database import Account, Chat, UploadedDocument


def find_by_email(db: Session, email: str) -> Account | None:
    return db.scalar(select(Account).where(Account.email == email))


def create_account(db: Session, email: str, password_hash: str) -> Account:
    account = Account(email=email, password_hash=password_hash)
    db.add(account)
    db.commit()
    return account


def create_chat(db: Session, owner_id: str, title: str = "New chat") -> Chat:
    chat = Chat(owner_id=owner_id, title=title)
    db.add(chat)
    db.commit()
    return chat


def find_owned_chat(db: Session, chat_id: str, owner_id: str) -> Chat | None:
    return db.scalar(select(Chat).where(Chat.id == chat_id, Chat.owner_id == owner_id))


def list_owned_chats(db: Session, owner_id: str) -> list[Chat]:
    """Return one user's chats, newest first, without exposing other owners."""
    return list(
        db.scalars(
            select(Chat).where(Chat.owner_id == owner_id).order_by(Chat.created_at.desc(), Chat.id)
        )
    )


def record_upload(db: Session, document_id: str, owner_id: str, chat_id: str) -> None:
    db.add(UploadedDocument(id=document_id, owner_id=owner_id, chat_id=chat_id))
    db.commit()


def list_chat_document_ids(db: Session, chat_id: str, owner_id: str) -> list[str]:
    return list(
        db.scalars(
            select(UploadedDocument.id).where(
                UploadedDocument.chat_id == chat_id, UploadedDocument.owner_id == owner_id
            )
        )
    )


def find_owned_upload(db: Session, document_id: str, owner_id: str) -> UploadedDocument | None:
    return db.scalar(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id, UploadedDocument.owner_id == owner_id
        )
    )
