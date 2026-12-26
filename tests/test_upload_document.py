from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from company_rag.controllers.dependencies import current_user
from company_rag.core.database import get_db
from company_rag.main import create_app
from company_rag.models.database import Account
from company_rag.repositories import pdf_storage
from company_rag.services.documents import upload as document_service


def validation_app():
    app = create_app()
    app.dependency_overrides[current_user] = lambda: Account(id="test-owner")

    def database():
        engine = create_engine("sqlite://")
        try:
            with Session(engine) as db:
                yield db
        finally:
            engine.dispose()

    app.dependency_overrides[get_db] = database
    return app


def pdf_bytes() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(output)
    return output.getvalue()


def test_upload_document_rejects_non_pdf_content_type(monkeypatch):
    monkeypatch.setattr(
        "company_rag.controllers.upload_document.find_owned_chat", lambda *args: object()
    )
    with TestClient(validation_app()) as client:
        response = client.post(
            "/upload-document",
            data={"chat_id": "9e2a6fe3-4331-4a7c-a86f-e364cf514480"},
            files={"file": ("notes.txt", b"text", "text/plain")},
        )

    assert response.status_code == 415


def test_upload_document_rejects_malformed_pdf(monkeypatch):
    monkeypatch.setattr(
        "company_rag.controllers.upload_document.find_owned_chat", lambda *args: object()
    )
    with TestClient(validation_app()) as client:
        response = client.post(
            "/upload-document",
            data={"chat_id": "9e2a6fe3-4331-4a7c-a86f-e364cf514480"},
            files={"file": ("broken.pdf", b"not a pdf", "application/pdf")},
        )

    assert response.status_code == 400


def test_upload_document_rejects_empty_text_pdf(monkeypatch):
    monkeypatch.setattr(
        "company_rag.controllers.upload_document.find_owned_chat", lambda *args: object()
    )
    with TestClient(validation_app()) as client:
        response = client.post(
            "/upload-document",
            data={"chat_id": "9e2a6fe3-4331-4a7c-a86f-e364cf514480"},
            files={"file": ("empty.pdf", pdf_bytes(), "application/pdf")},
        )

    assert response.status_code == 400


def test_upload_document_stores_generated_id(monkeypatch, tmp_path):
    monkeypatch.setattr(pdf_storage, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(
        document_service,
        "PdfReader",
        lambda _: type(
            "Reader", (), {"pages": [type("Page", (), {"extract_text": lambda _: "Policy"})()]}
        )(),
    )

    result = document_service.store_pdf("policy.pdf", "application/pdf", b"pdf bytes")

    assert result["filename"] == "policy.pdf"
    assert result["status"] == "stored"
    assert len(result["document_id"]) == 36
    assert len(list(tmp_path.glob("*.pdf"))) == 1
