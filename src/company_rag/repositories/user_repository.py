"""Database access for accounts and upload ownership."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from company_rag.core.database import session_factory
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


def record_upload(
    db: Session, document_id: str, owner_id: str, chat_id: str, filename: str = "upload.pdf"
) -> None:
    db.add(
        UploadedDocument(
            id=document_id, owner_id=owner_id, chat_id=chat_id, filename=filename[:255]
        )
    )
    db.commit()


def list_chat_document_ids(db: Session, chat_id: str, owner_id: str) -> list[str]:
    return list(
        db.scalars(
            select(UploadedDocument.id).where(
                UploadedDocument.chat_id == chat_id, UploadedDocument.owner_id == owner_id
            )
        )
    )


def list_chat_uploads(db: Session, chat_id: str, owner_id: str) -> list[UploadedDocument]:
    """Return file labels only when the requested chat and owner both match."""
    return list(
        db.scalars(
            select(UploadedDocument)
            .where(UploadedDocument.chat_id == chat_id, UploadedDocument.owner_id == owner_id)
            .order_by(UploadedDocument.id)
        )
    )


def find_owned_upload(db: Session, document_id: str, owner_id: str) -> UploadedDocument | None:
    return db.scalar(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id, UploadedDocument.owner_id == owner_id
        )
    )


def save_document_description(
    document_id: str, owner_id: str, chat_id: str, description: str | None, status: str
) -> None:
    """Save a generated topic description only for its matching upload owner and chat."""
    with session_factory()() as db:
        upload = db.scalar(
            select(UploadedDocument).where(
                UploadedDocument.id == document_id,
                UploadedDocument.owner_id == owner_id,
                UploadedDocument.chat_id == chat_id,
            )
        )
        if upload is None:
            raise ValueError("Uploaded document ownership does not match the indexing job.")
        upload.topic_description = description
        upload.description_status = status
        db.commit()


def find_document_description_state(
    document_id: str, owner_id: str, chat_id: str
) -> tuple[str, str | None] | None:
    """Read description state only when the upload matches its queued owner and chat."""
    with session_factory()() as db:
        upload = db.scalar(
            select(UploadedDocument).where(
                UploadedDocument.id == document_id,
                UploadedDocument.owner_id == owner_id,
                UploadedDocument.chat_id == chat_id,
            )
        )
        if upload is None:
            return None
        return upload.description_status, upload.topic_description


def list_ready_document_descriptions(db: Session, chat_id: str, owner_id: str) -> list[str]:
    """Return ready topic hints only when both the requested chat and owner match."""
    rows = db.scalars(
        select(UploadedDocument.topic_description)
        .where(
            UploadedDocument.chat_id == chat_id,
            UploadedDocument.owner_id == owner_id,
            UploadedDocument.description_status == "ready",
            UploadedDocument.topic_description.is_not(None),
        )
        .order_by(UploadedDocument.id)
    )
    return [description for description in rows if description is not None]
