# Project Overview

Enterprise RAG application for employee assistance, policy PDFs and protected
employee tools. Learn and implement one agreed task at a time.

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
- Write tests only when the user asks to write test cases. Mock external APIs.
- Avoid unnecessary dependencies and check compatibility before adding them.
- Validate inputs, enforce ownership and validate model outputs before display.
- Keep secrets in environment settings; never commit or log private data.
- Preserve unrelated work, existing data and the paused learning exercise.

## Context Management

- Read docs/progress.md and task.md when starting or resuming work.
- First understand the task: explain what it solves, why it is needed, where it
  fits, and a concrete example. Discuss the approach with the user before coding.
- When asked "what is next," explain the next slice and wait for the user to ask
  for implementation. Do not jump directly to code.
- Read architecture documentation when relevant.
- Read only feature documentation related to the task.
- Inspect Git status before editing and avoid scanning unrelated files.
- Avoid printing large logs and generated files.
- Keep docs/progress.md as the only status and resume tracker.

## After Completing a Task

- After writing code, explain every new or changed function in plain language.
  Walk through its logic in order: inputs, main decisions, return value and
  failure behavior. Explain why the function is needed, how it affects the API
  or user flow, and give a concrete example. Identify what is still pending.
- Update docs/progress.md with changes, verification, blockers and the next step.
- Update task.md when the task flow or requirements change.
- Record significant architectural decisions and update relevant feature docs.
- Run tests and Ruff checks when the user asks for verification.
- Record actual failures and keep unverified acceptance open.
- Do not create a Git commit until the user explicitly asks. When asked, review
  the diff and commit separately by task/purpose. Do not push unless requested.
- Before committing, read each changed file's diff and relevant task context to
  understand why it changed. Group related code, tests and documentation in
  separate commits by purpose; do not bundle unrelated work into one commit or
  make one commit per file mechanically. Use messages that explain each group.
