"""Persistence operations for Account records."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from company_rag.models.database import Account


def find_by_email(db: Session, email: str) -> Account | None:
    return db.scalar(select(Account).where(Account.email == email))


def find_by_google_subject(db: Session, subject: str) -> Account | None:
    return db.scalar(select(Account).where(Account.google_subject == subject))


def create_account(db: Session, email: str, password_hash: str) -> Account:
    account = Account(email=email, password_hash=password_hash)
    db.add(account)
    db.commit()
    return account


def create_google_account(db: Session, email: str, subject: str) -> Account:
    account = Account(email=email, google_subject=subject)
    db.add(account)
    db.commit()
    return account


def link_google_subject(db: Session, account: Account, subject: str) -> Account:
    account.google_subject = subject
    db.commit()
    db.refresh(account)
    return account
