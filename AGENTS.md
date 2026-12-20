# Project instructions

## Start every session

1. Read [docs/progress.md](docs/progress.md) first for the current checkpoint,
   latest verification, blockers and next task. It is the only local roadmap.
2. Read [task.md](task.md) for the agreed workflow and acceptance requirements.
   Use [docs/README.md](docs/README.md) as the wiki home; read
   [docs/architecture.md](docs/architecture.md) before structural or API changes.
3. Inspect `git status --short` and the relevant implementation/tests before editing.
   Preserve existing user changes. Historical guides may describe older code;
   reconcile them with progress.md and the actual implementation.
4. Resume the next authorized, unfinished slice when asked to continue or what is
   next. Explain why it is needed, where it fits and one example, then implement
   it. Do not ask the user to repeat context already recorded here. A specific
   new request takes priority; loading these instructions alone does not authorize
   implementing the entire backlog.
5. Finish routine work within that slice autonomously, explain the result, and
   stop at the learning checkpoint before moving to another feature.

## Scope and stack

Build the company policy PDF RAG and protected fictional employee tools, using
shared services for the CLI, authenticated FastAPI uploads and a separate Python
BullMQ ingestion worker. Current status and the next A/B checkpoint belong in
progress.md, not in this file.

- Python 3.12, uv, src layout, pyproject.toml and uv.lock; pytest and Ruff.
- FastAPI, Uvicorn, Pydantic and multipart uploads for HTTP contracts.
- Local PDF storage, pypdf, existing chunking/local embeddings and Qdrant.
- Python BullMQ with local Redis and a separate worker; ingestion queues only.
- PostgreSQL, SQLAlchemy, psycopg and Alembic for authorized account and document
  ownership storage; existing JWT authentication and Argon2 password hashing.
- LangChain prompt/tool interfaces and configured Gemini or Alibaba Qwen.
  Model IDs come from environment variables; only the selected provider needs keys.
- Use local Compose for services and the unified `uv run company-rag` CLI.
  Check current official APIs and compatibility before installing dependencies;
  add dependencies only for the slice being implemented.

## Structure and coding standards

Code lives under `src/company_rag/`:

| Location | Responsibility |
| --- | --- |
| `controllers/` | HTTP routes, dependencies, request/response mapping and status codes |
| `services/` | Shared application workflows and authorization decisions |
| `repositories/` | Filesystem, database and vector persistence operations |
| `schemas/` | Typed Pydantic inputs, outputs and queue payload contracts |
| `models/` | SQLAlchemy persistence models, separate from API schemas |
| `integrations/` | External client setup, transport and cleanup |
| `workers/` | Queue dispatch and lifecycle; call shared services |
| `ingestion/` | PDF loading, chunking and embedding primitives |
| `core/` | Settings, logging, database setup and shared security infrastructure |
| `llm/`, `guardrails/` | Model prompts/tools and separate input/output checks |
| `cli.py`, `main.py` | Thin CLI and FastAPI entry points |

- Reuse working code; keep controllers and workers thin. Do not duplicate
  business logic between API, CLI and worker or rewrite the pipeline unnecessarily.
- Use descriptive snake_case functions/modules, PascalCase classes, type hints
  for function inputs/outputs and small functions with clear responsibilities.
  Explain non-obvious constraints in comments/docstrings, not obvious syntax.
- Follow Ruff's configured Python 3.12 rules and 100-character line length.
  Use settings instead of hardcoded configuration and explicit validated contracts
  at boundaries. Keep imports aligned with canonical package locations.
- Keep blocking PDF/embedding work outside async request handlers. Close clients
  and sessions cleanly; make retries, timeouts and failure behavior explicit.
- Keep input validation, classifier decisions, backend authorization and output
  checks separate. Demo UserContext selection is not authentication. Enforce
  ownership before exposing documents, job state or uploaded-document retrieval.
- Queue internal document IDs, not PDF bytes, credentials or caller paths.
  Preserve provenance and deterministic IDs for repeat processing. HTTP 202 means
  enqueue confirmed, not indexing complete.
- Use ChatPromptTemplate, Pydantic structured output and narrow read-only @tool
  functions. Preserve tool-call IDs/history and validate before display; no
  unvalidated streaming. Do not log prompts, balances, credentials or raw errors.
- Never commit .env, keys, private PDFs or employee data. Preserve unrelated work,
  existing Docker volumes/collections and the paused weather learning exercise.

## Finish each task: document, verify, commit

1. Update **docs/progress.md and task.md** after the agreed task/slice. Progress
   records what changed, evidence, blockers and the exact next resume action.
   Task.md records the current flow, contracts and acceptance requirements; keep
   it consistent without duplicating the completion tracker. Update relevant
   component guides when behavior changes. Do not maintain a separate handoff.
2. Run `uv sync`, then `uv run pytest`, `uv run ruff check .`,
   `uv run ruff format --check .` and `git diff --check` before committing.
   This completion workflow supersedes the earlier test deferral. Add meaningful
   tests for changed behavior and regressions; unit tests must not call live APIs.
3. Record actual results in progress.md after verification. Distinguish code
   written, offline tests passed and live acceptance verified. Never mark mocked
   behavior as live acceptance. Fix task-related failures; report unrelated
   failures without silently changing unrelated code. The weather exercise has a
   known formatting failure and must remain untouched. If blocked, record why
   and leave acceptance open; do not claim the task fully verified.
4. The user authorizes local commits at task completion. Review the diff and
   explicitly stage only relevant paths/hunks. Make separate commits for distinct
   tasks/purposes, keeping each implementation with its tests and directly related
   docs. Do not combine unrelated work or create a commit per file mechanically.
   Use descriptive messages such as `feat(queue): ...`, `fix(upload): ...` or
   `docs(workflow): ...`. Documentation-only work may be committed with accurately
   recorded pre-existing application failures. Do not push unless requested.
5. Report changed behavior, checks passed/failed, remaining acceptance, commit
   hashes and next checkpoint. Report permission failures honestly; never bypass
   filesystem approval controls. Mirror changed milestones in the linked Notion
   tracker when available; record unavailability without claiming it was updated.

## Documentation and deferred scope

Keep progress.md as the only local roadmap. Topic guides should include a short
summary, purpose, source/function, flow, inputs/outputs/settings, example,
failures/limits and status. Preserve historical evidence in reference/archive
pages. `agent.md` and the legacy handoff are pointers, not competing instructions.

Follow the small advanced-retrieval steps in task.md when requested. Employee SQL
migration, reranking, judge/evaluation and general output safeguards remain open.
Do not expand to UI, query queues, autonomous agents or cloud deployment without
explicit authorization. Add LangGraph only for the retry phase: StateGraph,
conditional edges, an independent configurable small judge, feedback-driven
retries, at most three retries after the first attempt, and fallback on exhaustion.
Queue job retries are separate from this reasoning workflow.
