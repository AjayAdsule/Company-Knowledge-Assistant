"""Build the ASGI application for Uvicorn and API tests."""

from fastapi import FastAPI

from company_rag.controllers.health import router as health_router
from company_rag.controllers.upload_document import router as upload_document_router


def create_app() -> FastAPI:
    app = FastAPI(title="Company Knowledge Assistant")
    app.include_router(health_router)
    app.include_router(upload_document_router)
    return app
