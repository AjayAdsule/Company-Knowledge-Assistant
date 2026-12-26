"""HTTP authentication endpoints and reusable bearer dependency."""

from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from company_rag.core.config import AuthSettings, get_auth_settings
from company_rag.core.database import get_db
from company_rag.models.database import Account
from company_rag.services import auth_service

Db = Annotated[Session, Depends(get_db)]
Settings = Annotated[AuthSettings, Depends(get_auth_settings)]
bearer = HTTPBearer(auto_error=False)


def current_user(
    db: Db,
    settings: Settings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Account:
    if credentials is None:
        raise HTTPException(401, "Authentication required.", headers={"WWW-Authenticate": "Bearer"})
    try:
        return auth_service.authenticate(db, credentials.credentials, settings)
    except auth_service.AuthenticationError as exc:
        raise HTTPException(401, str(exc), headers={"WWW-Authenticate": "Bearer"}) from None


CurrentUser = Annotated[Account, Depends(current_user)]
