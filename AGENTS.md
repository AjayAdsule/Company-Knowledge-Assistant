# Project instructions

## Read first

- Read [docs/progress.md](docs/progress.md) for current status and next tasks.
- Use [docs/README.md](docs/README.md) as the wiki home.
- Read [docs/project-handoff.md](docs/project-handoff.md) to resume and
  [docs/architecture.md](docs/architecture.md) before structural/API work.

## Authorized scope and current priority

The user has authorized policy PDF RAG, guardrails, structured answers, protected
fictional employee tools and the ToolMessage round trip. These are implemented;
live verification of the newest conversational tool answer is still pending.

The user now requests layered controller/service/repository/model architecture,
FastAPI PDF uploads and BullMQ ingestion queues. Use Python BullMQ with local
Redis and a separate worker. This explicit queue authorization supersedes earlier
instructions deferring queues, only for document ingestion. A1 and A2 are complete for local policies.
Use the unified company-rag CLI. The next checkpoint is A3a when requested.
See tasks A1–A7 in progress.md. Do not expand to query queues, UI, autonomous agents
or cloud deployment without a new explicit request.

## Engineering rules

- Python 3.12, uv, src layout, pyproject.toml and uv.lock; Ruff and pytest.
- Preserve unrelated files, credentials, existing Docker volumes and collections.
- Never commit .env, keys or private company PDFs/employee data.
- Check current official APIs and package compatibility before installing anything.
- Add dependencies only for the implemented scope. FastAPI/uvicorn/multipart and
  BullMQ/Redis are planned next dependencies, not installed yet.
- Controllers handle HTTP; services own workflows; repositories own persistence;
  Pydantic models define contracts. Reuse services from CLI/API/workers.
- Input validation, classifier decisions, backend authorization and output checks
  are separate responsibilities. Demo UserContext selection is not authentication.
- Model IDs come from environment variables, with no guessed availability. Support
  Gemini and Alibaba Qwen; only each selected provider needs credentials.
- Use ChatPromptTemplate, Pydantic structured output and narrow read-only @tool
  functions. Preserve tool-call IDs/history and validate before display; no
  unvalidated streaming. Do not log prompts, balances, credentials or raw errors.
- Run uv sync, uv run pytest, uv run ruff check . and uv run ruff format --check .;
  report actual failures. The paused weather exercise has a known formatting
  failure; do not silently alter it. Never call live APIs in unit tests.
- Do not commit/push unless requested; when requested, group changes by purpose
  with their tests. Report filesystem permission failures honestly.

## Documentation and mentoring

Keep docs/progress.md as the only local roadmap; mirror milestones in the linked
Notion tracker without marking unverified acceptance complete. Use topic pages in
docs/wiki with: short summary, purpose, source/function, flow, inputs/outputs and
settings, example, failures/limits and status. Preserve historical evidence in
reference/archive pages. Keep handoff short and avoid contradictory duplicate
roadmaps. Explain why a concept is needed, what problem it solves, where it fits
and an example, then implement the authorized step. Basic supporting code can be
written directly; preserve the user's paused learning exercise.

## Deferred requirements

PostgreSQL/SQLAlchemy/psycopg/Faker data phases, advanced retrieval, reranking,
judge/evaluation and general output safeguards remain open. Add LangGraph only
for the retry phase: StateGraph, conditional edges, independent configurable
small judge, feedback-driven retries, at most three retries after the first
attempt, and fallback on exhaustion. Queue job retries are separate from this
reasoning workflow. Use local Compose for new services; no deployment or queues
beyond the authorized ingestion scope.
