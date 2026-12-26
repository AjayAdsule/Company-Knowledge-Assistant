# Authentication and document ownership

Registration and login use Docker PostgreSQL, SQLAlchemy, Argon2 password hashes
and short-lived signed JWT access tokens. This replaces demo identity selection
for HTTP uploads. The existing fictional employee tools are separate; an account
is not automatically linked to an employee or granted HR permissions.

## Purpose and flow

A database stores who the user is. A JWT carries their signed user ID between
requests. Ownership determines which stored document that verified user can read.

Register → hash password → persist account → login → verify password → issue JWT.
For a protected request: verify signature, expiry, issuer, audience and access-token
purpose → load active account by subject → check document owner before file access.

Controllers: `controllers/auth.py` and `controllers/upload_document.py`.
Workflows: `services/auth_service.py` and `services/documents/upload.py`.
Persistence: `repositories/account_repository.py`, `models/database.py` and
`core/database.py`. Public contracts live in `schemas/auth.py`.
Alembic migrations own schema changes; starting the API does not create tables.

## Local setup

New local secrets were generated in the ignored `.env` during implementation.
For a fresh setup, copy the authentication settings from `.env.example` and set
an independent random PostgreSQL password and JWT secret of at least 32 characters.
For example, generate each secret with `openssl rand -hex 32`.
Use the same database password in POSTGRES_PASSWORD and DATABASE_URL; URL-encode
special characters in the URL. Never publish the secrets.

```sh
uv sync
docker compose up -d --wait postgres
uv run alembic upgrade head
uv run uvicorn company_rag.main:create_app --factory --reload
```

PostgreSQL 18 binds only to `127.0.0.1:5433`, with a dedicated named volume mounted
at `/var/lib/postgresql`. Existing Qdrant volumes are untouched. Stop with
`docker compose stop`; preserve the volume.
Changing POSTGRES_PASSWORD does not reset an already initialized database password.

## Example: use Swagger

Open `http://127.0.0.1:8000/docs`.

1. POST `/auth/register` with `{"email":"alice@example.com","password":"choose-a-long-secret-password"}`.
2. POST `/auth/login` with the same JSON; copy `access_token`.
3. Click **Authorize** and paste that token into the bearer field.
4. GET `/auth/me` verifies the logged-in identity.
5. POST `/upload-document` with a PDF. HTTP 202 means the PDF was saved and its indexing job was queued.
6. GET `/documents/{document_id}` returns metadata only for the owner.

Inputs: normalized email, password of 8–128 characters; roles and employee IDs
cannot be assigned through registration. Outputs: public user ID/email, or bearer
access token and lifetime. Tokens expire after ACCESS_TOKEN_MINUTES (default 30,
maximum 60). JWT_SECRET, DATABASE_URL, JWT_ISSUER and JWT_AUDIENCE are server settings.

## Failures and limits

Invalid credentials/token or inactive user: 401. Duplicate account: 409.
Invalid request: 422 without echoing input secrets. Another user's or unknown
document: 404. Database failures: safe 503 without SQL or server details.
A failed ownership write rolls back and removes the newly saved PDF. A process
crash between filesystem and database writes may leave an orphan; reconciliation
and retention remain for A6. Legacy uploads have no ownership rows and are not
exposed. Metadata reads use a generic `upload.pdf` name; original filenames are
currently returned only at upload time. Files remain local, not in PostgreSQL.

Google sign-in is not implemented. User IDs are provider-independent and password
hashes are nullable to allow future external-only accounts. Add a separate unique
(provider, subject) identity mapping when implementing Google; do not auto-link
accounts based only on an unverified email claim.

No refresh tokens, logout/revocation list, password reset, email verification or
login throttling yet. Tokens remain valid until expiry unless the user is disabled
or the signing key is rotated. This is a local backend setup; public deployment
needs those account controls and HTTPS. JWTs are signed, not encrypted, and contain
no passwords. Never put tokens in URLs. The queue/worker and job routes remain future work.

## Verification

309 offline tests passed using isolated SQLite for database logic and mocked PDF
text where needed. Live Docker PostgreSQL verification applied migration 0001,
registered two temporary accounts, checked duplicate/wrong-password rejection,
JWT /me, uploaded a generated text PDF and confirmed owner/other/anonymous access.
The temporary accounts and PDF were removed. No live LLM calls were made.
Sync and lint pass. Full formatting still flags only the unchanged paused weather
exercise. See progress.md for the authoritative checkpoint.

References: [FastAPI JWT guide](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/),
[SQLAlchemy PostgreSQL dialect](https://docs.sqlalchemy.org/en/20/dialects/postgresql.html),
[official PostgreSQL image](https://hub.docker.com/_/postgres).
