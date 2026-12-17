from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from company_rag.controllers.auth import current_user
from company_rag.core.database import get_db
from company_rag.main import create_app
from company_rag.models.database import Account
from company_rag.repositories import document_repository
from company_rag.services import document_service


def validation_app():
    app = create_app()
    app.dependency_overrides[current_user] = lambda: Account(id="test-owner")
    app.dependency_overrides[get_db] = lambda: None
    return app


def pdf_bytes() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(output)
    return output.getvalue()


def test_upload_document_rejects_non_pdf_content_type():
    with TestClient(validation_app()) as client:
        response = client.post(
            "/upload-document",
            files={"file": ("notes.txt", b"text", "text/plain")},
        )

    assert response.status_code == 415


def test_upload_document_rejects_malformed_pdf():
    with TestClient(validation_app()) as client:
        response = client.post(
            "/upload-document",
            files={"file": ("broken.pdf", b"not a pdf", "application/pdf")},
        )

    assert response.status_code == 400


def test_upload_document_rejects_empty_text_pdf():
    with TestClient(validation_app()) as client:
        response = client.post(
            "/upload-document",
            files={"file": ("empty.pdf", pdf_bytes(), "application/pdf")},
        )

    assert response.status_code == 400


def test_upload_document_stores_generated_id(monkeypatch, tmp_path):
    monkeypatch.setattr(document_repository, "UPLOADS_DIR", tmp_path)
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
