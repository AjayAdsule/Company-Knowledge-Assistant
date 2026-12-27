# Company Knowledge Assistant

A Python application for company policy questions, protected fictional employee
tools, and PDF uploads. Policy answers use citations from Qdrant. Uploaded PDFs
are saved through FastAPI and indexed by a separate BullMQ worker. Owned chats support direct retrieval, optional query expansion, RRF fusion, and
citation-validated answers, with provisional live previews in the frontend.

**Start here:** [PDF upload flow](docs/upload.md) · [Current progress](docs/progress.md) · [Architecture](docs/architecture.md) · [More guides](docs/README.md)

## Set up locally

You need Python 3.12, [uv](https://docs.astral.sh/uv/), and Docker Compose.
From the project root:

```sh
uv sync
cp -n .env.example .env
```

Fill your local `.env`. Set `POSTGRES_PASSWORD`, the matching `DATABASE_URL`,
and a random `JWT_SECRET` of at least 32 characters. Choose either Gemini or
Qwen and provide that provider's model ID and key if you will run model commands.
Keep `.env` private. The [authentication guide](docs/components/authentication.md)
explains account settings; [.env.example](.env.example) lists all options.

The frontend uses TanStack Query and live NDJSON chat previews followed by final validation. See
[frontend contracts and architecture](docs/frontend.md).

The React employee workspace lives in [frontend/](frontend/README.md). Start it
in a separate terminal after the backend with `cd frontend && npm install &&
npm run dev`. Configure `VITE_GOOGLE_CLIENT_ID` in `frontend/.env.local` and
`GOOGLE_OAUTH_CLIENT_ID` in the backend `.env` for Google sign-in.

With Docker running, start the full project from one terminal:

```sh
./start
```

This starts PostgreSQL, Redis and Qdrant, applies pending Alembic migrations,
then runs FastAPI with reload and the BullMQ worker. Open
http://127.0.0.1:8000/docs. Ctrl+C stops the API and worker. Run
`docker compose stop` to stop the containers and keep their data.

For manual startup, first run:

```sh
docker compose up -d --wait
uv run alembic upgrade head
```

Compose runs PostgreSQL, Redis and Qdrant with persistent volumes. Use
`docker compose stop` when finished; it keeps the volumes.

## Upload and index a PDF

If you used `./start`, both processes are already running. For manual startup,
run these in separate terminals:

```sh
uv run uvicorn company_rag.main:create_app --factory --reload
```

```sh
uv run company-rag worker
```

Open `http://127.0.0.1:8000/docs`. Register and log in, authorize with the
access token, then upload a text-based PDF (up to 10 MiB) using
`POST /upload-document`. The 202 response includes `document_id` and `job_id`.
Call `GET /jobs/{job_id}` to see waiting, running, completed or failed. The
[upload guide](docs/upload.md) explains each file and step. A separate user's
account cannot read the job status.

## Use the policy and demo CLI

Put your own fictional policy PDFs under `data/policies/`. Private PDFs and
employee fixtures are ignored by Git. These commands need the configured local
embedding model and Qdrant; answer/tool commands also need model credentials.

```sh
uv run company-rag --help
uv run company-rag index --document policies/leave_policy.pdf
uv run company-rag index
uv run company-rag ask
uv run company-rag baseline
uv run company-rag leave --demo-user E002
```

The `--demo-user` option is for fictional CLI data; it does not authenticate an
HTTP user. `company-rag ask` searches the policy collection only. Use
`uv run company-rag queue-check` to check Redis connectivity without indexing.
`company-rag baseline` records five fixed policy retrieval questions for later
comparison; it makes live classifier calls but does not reindex PDFs. This
command is parked until the BullMQ section is finished and the user resumes
query work.

## Development

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

The current checks and known formatting issues are listed in
[progress.md](docs/progress.md). The paused learning exercise under
`scripts/learning/` is intentionally preserved.
