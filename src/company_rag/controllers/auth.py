"""HTTP authentication endpoints and reusable bearer dependency."""

from fastapi import APIRouter, HTTPException

from company_rag.controllers.dependencies import CurrentUser, Db, Settings
from company_rag.models.database import Account
from company_rag.schemas.auth import Credentials, TokenResponse, UserResponse
from company_rag.services import auth_service

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=UserResponse, status_code=201)
def register(credentials: Credentials, db: Db) -> Account:
    try:
        return auth_service.register(db, credentials)
    except auth_service.AccountExistsError as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/login", response_model=TokenResponse)
def login(credentials: Credentials, db: Db, settings: Settings) -> TokenResponse:
    try:
        return auth_service.login(db, credentials, settings)
    except auth_service.AuthenticationError as exc:
        raise HTTPException(401, str(exc), headers={"WWW-Authenticate": "Bearer"}) from None


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser) -> Account:
    return user
