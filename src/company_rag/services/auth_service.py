"""Password authentication and narrowly scoped access-token validation."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from company_rag.core.config import AuthSettings
from company_rag.models.database import Account
from company_rag.repositories import account_repository
from company_rag.schemas.auth import Credentials, TokenResponse

passwords = PasswordHash.recommended()
DUMMY_HASH = passwords.hash("dummy-password-for-timing-only")


class AuthenticationError(ValueError):
    pass


class AccountExistsError(ValueError):
    pass


class GoogleSignInUnavailableError(RuntimeError):
    pass


def register(db: Session, credentials: Credentials) -> Account:
    try:
        return account_repository.create_account(
            db, str(credentials.email), passwords.hash(credentials.password.get_secret_value())
        )
    except IntegrityError:
        db.rollback()
        raise AccountExistsError("Registration could not be completed.") from None


def login(db: Session, credentials: Credentials, settings: AuthSettings) -> TokenResponse:
    account = account_repository.find_by_email(db, str(credentials.email))
    stored_hash = account.password_hash if account and account.password_hash else DUMMY_HASH
    valid = passwords.verify(credentials.password.get_secret_value(), stored_hash)
    if not account or not valid or not account.is_active or not account.password_hash:
        raise AuthenticationError("Invalid email or password.")
    return _issue_access_token(account.id, settings)


def google_login(db: Session, encoded_id_token: str, settings: AuthSettings) -> TokenResponse:
    if not settings.google_oauth_client_id:
        raise GoogleSignInUnavailableError("Google sign-in is not configured.")

    try:
        claims = id_token.verify_oauth2_token(
            encoded_id_token,
            Request(),
            settings.google_oauth_client_id,
        )
    except (GoogleAuthError, ValueError):
        raise AuthenticationError("Google sign-in could not be verified.") from None

    subject = claims.get("sub")
    email = claims.get("email")
    if (
        not isinstance(subject, str)
        or not subject
        or not isinstance(email, str)
        or not email
        or claims.get("email_verified") is not True
    ):
        raise AuthenticationError("Google sign-in could not be verified.")

    account = account_repository.find_by_google_subject(db, subject)
    if account is None:
        normalized_email = email.strip().lower()
        account = account_repository.find_by_email(db, normalized_email)
        try:
            if account is None:
                account = account_repository.create_google_account(db, normalized_email, subject)
            elif account.google_subject is None:
                account = account_repository.link_google_subject(db, account, subject)
            elif account.google_subject != subject:
                raise AuthenticationError("Google sign-in could not be verified.")
        except IntegrityError:
            db.rollback()
            raise AuthenticationError("Google sign-in could not be verified.") from None

    if not account.is_active:
        raise AuthenticationError("Google sign-in could not be verified.")
    return _issue_access_token(account.id, settings)


def _issue_access_token(account_id: str, settings: AuthSettings) -> TokenResponse:
    now = datetime.now(UTC)
    lifetime = settings.access_token_minutes * 60
    token = jwt.encode(
        {
            "sub": account_id,
            "iat": now,
            "exp": now + timedelta(seconds=lifetime),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "jti": str(uuid4()),
            "token_use": "access",
        },
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    return TokenResponse(access_token=token, expires_in=lifetime)


def authenticate(db: Session, token: str, settings: AuthSettings) -> Account:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "exp", "iat", "iss", "aud", "jti", "token_use"]},
        )
        if claims["token_use"] != "access":
            raise AuthenticationError("Invalid or expired token.")
        account = db.get(Account, claims["sub"])
    except jwt.InvalidTokenError:
        raise AuthenticationError("Invalid or expired token.") from None
    if not account or not account.is_active:
        raise AuthenticationError("Invalid or expired token.")
    return account
