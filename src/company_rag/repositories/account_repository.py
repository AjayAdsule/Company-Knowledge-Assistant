"""Persistence operations for Account records."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from company_rag.models.database import Account


def find_by_email(db: Session, email: str) -> Account | None:
    return db.scalar(select(Account).where(Account.email == email))


def create_account(db: Session, email: str, password_hash: str) -> Account:
    account = Account(email=email, password_hash=password_hash)
    db.add(account)
    db.commit()
    return account
