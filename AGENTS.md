# Project Overview

Enterprise RAG application for employee assistance, policy PDFs and protected
employee tools. Implement one agreed task at a time.

## Tech Stack

- Python 3.12, uv and src layout
- FastAPI and Pydantic
- LangChain with configured Gemini or Qwen models
- PostgreSQL, SQLAlchemy and Alembic
- Qdrant and local embeddings
- Python BullMQ, Redis and a separate ingestion worker
- Docker Compose, pytest and Ruff

## Coding Standards

- Use Python type hints and descriptive names.
- Follow existing project patterns and reuse utilities and services.
- Keep controllers thin, workflows in services and persistence in repositories.
- Use schemas/ for Pydantic contracts and models/ for database models.
- Write tests for new functionality; mock external APIs in unit tests.
- Avoid unnecessary dependencies and check compatibility before adding them.
- Validate inputs, enforce ownership and validate model outputs before display.
- Keep secrets in environment settings; never commit or log private data.
- Preserve unrelated work, existing data and the paused learning exercise.

## Context Management

- Read docs/progress.md and task.md when starting or resuming work.
- Continue the next authorized slice; explain the concept and result briefly.
- Read architecture documentation when relevant.
- Read only feature documentation related to the task.
- Inspect Git status before editing and avoid scanning unrelated files.
- Avoid printing large logs and generated files.
- Keep docs/progress.md as the only status and resume tracker.

## After Completing a Task

- Update docs/progress.md with changes, verification, blockers and the next step.
- Update task.md when the task flow or requirements change.
- Record significant architectural decisions and update relevant feature docs.
- Run relevant tests and Ruff checks; use the full pytest suite for code changes.
- Record actual failures and keep unverified acceptance open.
- Review the diff and commit completed work separately by task/purpose.
- Keep related code, tests and docs together; do not push unless requested.
