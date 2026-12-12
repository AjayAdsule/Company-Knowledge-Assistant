# Project instructions

Only Phase 00 is authorized. Stop after scaffolding, configuration, the explicit
provider smoke command and offline tests. Wait for an explicit request before
implementing later phases. Preserve unrelated files. Never commit credentials or
private company documents. Use Python 3.12, uv, src layout, Ruff and pytest.
Run `uv sync`, `uv run pytest`, `uv run ruff check .` and
`uv run ruff format --check .`; report actual failures. Never call live APIs in
unit tests. Model IDs must come from environment variables, with no guessed defaults.
Support Gemini and Alibaba Qwen; only the selected provider requires credentials.

## Deferred requirements — documentation only

- Indexing: add langchain-community, pymupdf, langchain-text-splitters,
  langchain-huggingface, sentence-transformers, langchain-qdrant and qdrant-client.
  Use local Qdrant through Docker Compose only in that phase.
- Data phases: add sqlalchemy, psycopg and faker. Use local PostgreSQL through
  Docker Compose only when its phase arrives.
- Retry phase: add langgraph. Use StateGraph with conditional edges, a separate
  configurable small judge model, feedback-driven retries, at most three retries
  after the initial attempt, and a fallback on exhaustion.
- API phase: add fastapi and uvicorn.
- Check current package compatibility and official APIs before each installation.
- Use ChatPromptTemplate, structured Pydantic output and @tool for narrowly scoped
  read-only tools when those phases are requested.
- Input guardrails: schema, length, scope/injection classifier, and independent
  backend authorization. Output guardrails: schema, citation allowlist, access
  checks and sensitive-data checks. No unvalidated streaming.
- Do not add UI, agents, cloud deployment or queues without explicit authorization.
