"""Build the ASGI application for Uvicorn and API tests."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from company_rag.controllers.auth import router as auth_router
from company_rag.controllers.chats import router as chats_router
from company_rag.controllers.health import router as health_router
from company_rag.controllers.jobs import router as jobs_router
from company_rag.controllers.retrieval import router as retrieval_router
from company_rag.controllers.upload_document import router as upload_document_router
from company_rag.core.config import FrontendSettings
from company_rag.core.database import close_database


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        close_database()

    app = FastAPI(title="Company Knowledge Assistant", lifespan=lifespan)
    frontend_settings = FrontendSettings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend_settings.frontend_origin, "http://localhost:5173"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(health_router)
    app.include_router(chats_router)
    app.include_router(upload_document_router)
    app.include_router(jobs_router)
    app.include_router(retrieval_router)
    app.include_router(auth_router)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        return JSONResponse(
            status_code=503, content={"detail": "Database temporarily unavailable."}
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Pydantic request errors can echo passwords and tokens in input/context.
        errors = [
            {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})

    return app
