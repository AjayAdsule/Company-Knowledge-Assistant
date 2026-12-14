# Project instructions

Read [docs/project-handoff.md](docs/project-handoff.md) when resuming this project.
The user has explicitly authorized incremental work beyond Phase 00: PDF indexing
and retrieval, input validation and scope/injection screening, prompt preparation,
and structured answer generation with citation validation. The user has now
authorized and received the live answer-generation integration; offline tests
pass. All five policy PDFs are indexed (33 points on two unchanged-input runs).
The clarified structured-answer prompt passed a six-question manual regression
round, including insufficient-evidence abstention. Earlier schema errors remain
recorded in docs/baseline-results.md. The next agreed learning topic is backend
authorization, starting with trusted local user context and permission tests;
it is not implemented yet. The user paused work at this checkpoint. Wait for
the user's next explicit request before adding further phases or safeguards.
Teach each small step and preserve unrelated
files. Never commit credentials or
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
