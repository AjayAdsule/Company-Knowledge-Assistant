from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from company_rag.core.config import AuthSettings, get_auth_settings
from company_rag.core.database import get_db
from company_rag.main import create_app
from company_rag.models.database import Account, Base
from company_rag.services.documents import upload as document_service


@pytest.fixture
def auth_client(monkeypatch, tmp_path):
    from company_rag.repositories import pdf_storage

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    settings = AuthSettings(
        _env_file=None,
        database_url="postgresql+psycopg://test:test@localhost/test",
        jwt_secret="test-secret-" * 4,
    )
    app = create_app()

    def database():
        with Session(engine, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = database
    app.dependency_overrides[get_auth_settings] = lambda: settings
    monkeypatch.setattr(pdf_storage, "UPLOADS_DIR", tmp_path)
    with TestClient(app) as client:
        yield client, settings, engine
    engine.dispose()


def credentials(email="alice@example.com", password="long-secret-password"):
    return {"email": email, "password": password}


def register_login(client, email="alice@example.com"):
    assert client.post("/auth/register", json=credentials(email)).status_code == 201
    response = client.post("/auth/login", json=credentials(email))
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_register_login_me_and_duplicate(auth_client):
    client, _, engine = auth_client
    headers = register_login(client)
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert set(me.json()) == {"id", "email"}
    assert client.post("/auth/register", json=credentials("ALICE@example.com")).status_code == 409
    with Session(engine) as db:
        account = db.get(Account, me.json()["id"])
        assert account.password_hash.startswith("$argon2id$")
        assert "long-secret-password" not in account.password_hash


def test_chat_list_returns_only_signed_in_users_chats(auth_client):
    client, _, _ = auth_client
    alice = register_login(client)
    bob = register_login(client, "bob@example.com")
    alice_chat = client.post("/chats", headers=alice, json={"title": "Alice chat"}).json()
    client.post("/chats", headers=bob, json={"title": "Bob chat"})

    response = client.get("/chats", headers=alice)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["chat_id"] == alice_chat["chat_id"]
    assert response.json()[0]["title"] == "Alice chat"
    assert client.get("/chats").status_code == 401


def test_bad_login_and_validation(auth_client):
    client, _, _ = auth_client
    register_login(client)
    for email in ["alice@example.com", "unknown@example.com"]:
        response = client.post("/auth/login", json=credentials(email, "incorrect-password"))
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password."
    assert client.post("/auth/register", json=credentials(password="1234567")).status_code == 422
    assert client.post("/auth/register", json=credentials("not-email")).status_code == 422
    eight_character_credentials = credentials("eight@example.com", "12345678")
    assert client.post("/auth/register", json=eight_character_credentials).status_code == 201
    assert client.post("/auth/login", json=eight_character_credentials).status_code == 200


def test_missing_invalid_expired_and_wrong_audience(auth_client):
    client, settings, _ = auth_client
    headers = register_login(client)
    token = headers["Authorization"].split()[1]
    claims = jwt.decode(token, options={"verify_signature": False})
    variants = ["garbage", jwt.encode(claims, "wrong-key" * 5, algorithm="HS256")]
    for change in [
        {"exp": datetime.now(UTC) - timedelta(seconds=1)},
        {"aud": "other"},
        {"iss": "other"},
        {"token_use": "refresh"},
    ]:
        variants.append(
            jwt.encode(claims | change, settings.jwt_secret.get_secret_value(), algorithm="HS256")
        )
    assert client.get("/auth/me").status_code == 401
    assert (
        client.post(
            "/upload-document", files={"file": ("x.pdf", b"pdf", "application/pdf")}
        ).status_code
        == 401
    )
    for token in variants:
        assert (
            client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
        )


def test_disabled_user_denied(auth_client):
    client, _, engine = auth_client
    headers = register_login(client)
    user_id = client.get("/auth/me", headers=headers).json()["id"]
    with Session(engine) as db:
        db.get(Account, user_id).is_active = False
        db.commit()
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.post("/auth/login", json=credentials()).status_code == 401


def test_upload_owner_and_other_user(auth_client, monkeypatch):
    client, _, _ = auth_client
    alice = register_login(client)
    bob = register_login(client, "bob@example.com")

    async def enqueue(payload):
        return f"index-{payload.document_id}"

    monkeypatch.setattr(document_service, "enqueue_document", enqueue)
    monkeypatch.setattr(
        document_service,
        "PdfReader",
        lambda _: type(
            "Reader", (), {"pages": [type("Page", (), {"extract_text": lambda _: "Policy"})()]}
        )(),
    )
    chat = client.post("/chats", headers=alice, json={"title": "Alice files"}).json()
    response = client.post(
        "/upload-document",
        headers=alice,
        data={"chat_id": chat["chat_id"]},
        files={"file": ("policy.pdf", b"pdf", "application/pdf")},
    )
    assert response.status_code == 202
    assert response.json()["job_id"] == f"index-{response.json()['document_id']}"
    for content, expected in [(b"", 400), (b"x" * (10 * 1024 * 1024 + 1), 413)]:
        invalid = client.post(
            "/upload-document",
            headers=alice,
            data={"chat_id": chat["chat_id"]},
            files={"file": ("policy.pdf", content, "application/pdf")},
        )
        assert invalid.status_code == expected
    path = "/documents/" + response.json()["document_id"]
    assert client.get(path, headers=alice).status_code == 200
    assert client.get(path, headers=bob).status_code == 404
    assert client.get(path).status_code == 401
    assert client.get("/documents/../../etc/passwd", headers=alice).status_code == 404
    assert client.post(
        f"/documents/{chat['chat_id']}/retrieve",
        headers=bob,
        json={"question": "What is in this file?"},
    ).json() == {"detail": "Chat was not found."}


@pytest.mark.parametrize(
    ("state", "expected_status", "enqueue_calls"),
    [
        (None, 202, 1),
        ("waiting", 202, 0),
        ("active", 202, 0),
        ("completed", 409, 0),
        ("failed", 409, 0),
        ("unknown", 503, 0),
    ],
)
def test_recovery_checks_existing_job(
    auth_client, monkeypatch, state, expected_status, enqueue_calls
):
    from company_rag.repositories import chat_repository, pdf_storage, upload_repository

    client, _, engine = auth_client
    alice = register_login(client)
    owner_id = client.get("/auth/me", headers=alice).json()["id"]
    document_id, _ = pdf_storage.save_upload(b"stored PDF")
    with Session(engine) as db:
        chat = chat_repository.create_chat(db, owner_id)
        chat_id = chat.id
        upload_repository.record_upload(db, document_id, owner_id, chat_id)
    job_id = f"index-{document_id}"
    stored = (
        None
        if state is None
        else ({"document_id": document_id, "owner_id": owner_id, "chat_id": chat_id}, state)
    )
    read_job = AsyncMock(return_value=stored)
    enqueue = AsyncMock(return_value=job_id)
    monkeypatch.setattr(document_service, "find_job_state", read_job)
    monkeypatch.setattr(document_service, "enqueue_document", enqueue)

    response = client.post(f"/documents/{document_id}/enqueue", headers=alice)

    assert response.status_code == expected_status
    read_job.assert_awaited_once_with(job_id)
    assert enqueue.await_count == enqueue_calls
    if expected_status == 202:
        assert response.json() == {
            "document_id": document_id,
            "job_id": job_id,
            "status": "submitted",
        }
    elif expected_status == 409:
        assert response.json() == {"detail": "Indexing job already finished. Check its status."}


def test_recovery_denies_other_owner_before_queue_read(auth_client, monkeypatch):
    from company_rag.repositories import chat_repository, pdf_storage, upload_repository

    client, _, engine = auth_client
    alice = register_login(client)
    bob = register_login(client, "bob@example.com")
    owner_id = client.get("/auth/me", headers=alice).json()["id"]
    document_id, _ = pdf_storage.save_upload(b"stored PDF")
    with Session(engine) as db:
        chat = chat_repository.create_chat(db, owner_id)
        upload_repository.record_upload(db, document_id, owner_id, chat.id)
    read_job = AsyncMock()
    monkeypatch.setattr(document_service, "find_job_state", read_job)

    response = client.post(f"/documents/{document_id}/enqueue", headers=bob)

    assert response.status_code == 404
    read_job.assert_not_awaited()


def test_recovery_hides_queue_errors_and_preserves_upload(auth_client, monkeypatch):
    from company_rag.repositories import chat_repository, pdf_storage, upload_repository

    client, _, engine = auth_client
    alice = register_login(client)
    owner_id = client.get("/auth/me", headers=alice).json()["id"]
    document_id, path = pdf_storage.save_upload(b"stored PDF")
    with Session(engine) as db:
        chat = chat_repository.create_chat(db, owner_id)
        upload_repository.record_upload(db, document_id, owner_id, chat.id)
    read_job = AsyncMock(side_effect=RuntimeError("private Redis details"))
    monkeypatch.setattr(document_service, "find_job_state", read_job)

    response = client.post(f"/documents/{document_id}/enqueue", headers=alice)

    assert response.status_code == 503
    assert response.json()["detail"]["document_id"] == document_id
    assert "private" not in response.text
    assert path.is_file()


def test_validation_does_not_echo_password(auth_client):
    client, _, _ = auth_client
    response = client.post("/auth/register", json=credentials(password="private"))
    assert response.status_code == 422
    assert "private" not in response.text
    assert "input" not in response.text


def test_upload_database_failure_cleans_file(auth_client, monkeypatch, tmp_path):
    from sqlalchemy.exc import OperationalError

    from company_rag.repositories import upload_repository

    client, _, _ = auth_client
    headers = register_login(client)
    chat = client.post("/chats", headers=headers, json={}).json()
    monkeypatch.setattr(
        document_service,
        "PdfReader",
        lambda _: type(
            "Reader", (), {"pages": [type("Page", (), {"extract_text": lambda _: "Policy"})()]}
        )(),
    )

    def fail(*args):
        raise OperationalError("private SQL", {}, Exception("private server path"))

    monkeypatch.setattr(upload_repository, "record_upload", fail)
    response = client.post(
        "/upload-document",
        headers=headers,
        data={"chat_id": chat["chat_id"]},
        files={"file": ("policy.pdf", b"pdf", "application/pdf")},
    )
    assert response.status_code == 503
    assert "private" not in response.text
    assert not list(tmp_path.glob("*.pdf"))


def test_upload_size_limit_returns_413(auth_client):
    client, _, _ = auth_client
    headers = register_login(client)
    chat_id = client.post("/chats", headers=headers, json={"title": "size check"}).json()["chat_id"]
    response = client.post(
        "/upload-document",
        headers=headers,
        data={"chat_id": chat_id},
        files={
            "file": ("large.pdf", b"x" * (document_service.MAX_UPLOAD_BYTES + 1), "application/pdf")
        },
    )
    assert response.status_code == 413


@pytest.mark.parametrize("body", [{}, {"question": None}, {"question": 42}, {"question": ""}])
def test_direct_retrieval_requires_valid_question_body(auth_client, body):
    client, _, _ = auth_client
    headers = register_login(client)
    chat_id = client.post("/chats", headers=headers, json={"title": "query check"}).json()[
        "chat_id"
    ]
    response = client.post(f"/documents/{chat_id}/retrieve", headers=headers, json=body)
    assert response.status_code == 422
