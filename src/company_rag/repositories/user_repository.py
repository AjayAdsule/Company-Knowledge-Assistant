"""Database access for accounts and upload ownership."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from company_rag.models.database import Account, UploadedDocument


def find_by_email(db: Session, email: str) -> Account | None:
    return db.scalar(select(Account).where(Account.email == email))


def create_account(db: Session, email: str, password_hash: str) -> Account:
    account = Account(email=email, password_hash=password_hash)
    db.add(account)
    db.commit()
    return account


def record_upload(db: Session, document_id: str, owner_id: str) -> None:
    db.add(UploadedDocument(id=document_id, owner_id=owner_id))
    db.commit()


def find_owned_upload(db: Session, document_id: str, owner_id: str) -> UploadedDocument | None:
    return db.scalar(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id, UploadedDocument.owner_id == owner_id
        )
    )
