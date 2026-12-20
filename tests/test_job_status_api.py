"""Exercise the authenticated job route without Redis or external services."""

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from company_rag.core.config import AuthSettings, get_auth_settings
from company_rag.core.database import get_db
from company_rag.main import create_app
from company_rag.models.database import Base, UploadedDocument
from company_rag.repositories import user_repository
from company_rag.services import job_status_service

DOCUMENT_ID = "9e2a6fe3-4331-4a7c-a86f-e364cf514480"
JOB_ID = f"index-{DOCUMENT_ID}"
PAYLOAD = {
    "document_id": DOCUMENT_ID,
    "owner_id": "8e2a6fe3-4331-4a7c-a86f-e364cf514480",
    "chat_id": "7e2a6fe3-4331-4a7c-a86f-e364cf514480",
}


@pytest.fixture
def job_client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    app = create_app()
    settings = AuthSettings(
        _env_file=None,
        database_url="postgresql+psycopg://test:test@localhost/test",
        jwt_secret="test-secret-" * 4,
    )

    def database():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = database
    app.dependency_overrides[get_auth_settings] = lambda: settings
    with TestClient(app) as client:
        for email in ("alice@example.com", "bob@example.com"):
            assert (
                client.post(
                    "/auth/register", json={"email": email, "password": "test-password"}
                ).status_code
                == 201
            )
        headers = {}
        for name in ("alice", "bob"):
            email = f"{name}@example.com"
            token = client.post(
                "/auth/login", json={"email": email, "password": "test-password"}
            ).json()["access_token"]
            headers[name] = {"Authorization": f"Bearer {token}"}
        alice_id = client.get("/auth/me", headers=headers["alice"]).json()["id"]
        with Session(engine) as db:
            chat = user_repository.create_chat(db, alice_id)
            db.add(UploadedDocument(id=DOCUMENT_ID, owner_id=alice_id, chat_id=chat.id))
            db.commit()
        yield client, headers
    engine.dispose()


@pytest.mark.parametrize(
    ("queue_state", "public_state"),
    [
        ("wait", "waiting"),
        ("waiting", "waiting"),
        ("delayed", "waiting"),
        ("prioritized", "waiting"),
        ("waiting-children", "waiting"),
        ("active", "running"),
        ("completed", "completed"),
        ("failed", "failed"),
    ],
)
def test_owner_sees_safe_mapped_status(job_client, monkeypatch, queue_state, public_state):
    client, headers = job_client
    read_job = AsyncMock(return_value=(PAYLOAD, queue_state))
    monkeypatch.setattr(job_status_service, "find_job_state", read_job)

    response = client.get(f"/jobs/{JOB_ID}", headers=headers["alice"])

    assert response.status_code == 200
    assert response.json() == {
        "job_id": JOB_ID,
        "document_id": DOCUMENT_ID,
        "status": public_state,
    }
    read_job.assert_awaited_once_with(JOB_ID)


def test_authentication_and_ownership_precede_queue_read(job_client, monkeypatch):
    client, headers = job_client
    read_job = AsyncMock(return_value=(PAYLOAD, "completed"))
    monkeypatch.setattr(job_status_service, "find_job_state", read_job)

    assert client.get(f"/jobs/{JOB_ID}").status_code == 401
    for job_id, user in [
        (JOB_ID, "bob"),
        ("index-00000000-0000-0000-0000-000000000000", "alice"),
        ("index-invalid", "alice"),
    ]:
        response = client.get(f"/jobs/{job_id}", headers=headers[user])
        assert response.status_code == 404
        assert response.json() == {"detail": "Job was not found."}
    read_job.assert_not_awaited()


def test_missing_job_and_queue_failure_are_safe(job_client, monkeypatch):
    client, headers = job_client
    read_job = AsyncMock(return_value=None)
    monkeypatch.setattr(job_status_service, "find_job_state", read_job)
    response = client.get(f"/jobs/{JOB_ID}", headers=headers["alice"])
    assert response.status_code == 404

    read_job.side_effect = RuntimeError("private Redis connection detail")
    response = client.get(f"/jobs/{JOB_ID}", headers=headers["alice"])
    assert response.status_code == 503
    assert response.json() == {"detail": "Job status is temporarily unavailable."}
    assert "private" not in response.text


@pytest.mark.parametrize(
    "stored",
    [
        (
            {
                "document_id": "00000000-0000-0000-0000-000000000000",
                "owner_id": "8e2a6fe3-4331-4a7c-a86f-e364cf514480",
                "chat_id": "7e2a6fe3-4331-4a7c-a86f-e364cf514480",
            },
            "completed",
        ),
        ({"path": "/private/file.pdf"}, "failed"),
        (PAYLOAD, "unknown"),
    ],
)
def test_bad_queue_data_returns_safe_error(job_client, monkeypatch, stored):
    client, headers = job_client
    monkeypatch.setattr(job_status_service, "find_job_state", AsyncMock(return_value=stored))
    response = client.get(f"/jobs/{JOB_ID}", headers=headers["alice"])
    assert response.status_code == 503
    assert response.json() == {"detail": "Job status is temporarily unavailable."}
