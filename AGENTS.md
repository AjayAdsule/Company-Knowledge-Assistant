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
authorization. After resuming, a standalone UserContext schema and
authorize_leave_read permission helper were added with offline tests; see
docs/authorization.md. session.py now loads a selected fictional demo user's ID
and stored role from employees.csv; this selector is not authentication.
leave_balances.py now enforces authorize_leave_read before its CSV balance read
and returns a validated minimal LeaveBalance. It has offline access/denial tests
and a demo CLI. tools.py now exposes create_leave_balance_tool(user), producing
a read-only own-balance @tool with no model-supplied arguments and strict rejection
of extra fields. Per-user isolation and direct invocation are tested offline.
tool_preview.py now binds this tool to the configured model for a separate
selection-only exercise, validates the proposed name/empty arguments, and never
executes it. See docs/tool-calling.md. Offline tests use mocks; the user verified
a live E002 own-balance selection with empty arguments and executed=false.
After resuming, tool_execution.py now executes at most one validated own-balance
selection, rechecks the returned LeaveBalance schema and employee ID, and returns
the data directly. The preview remains selection-only. Offline tests pass; the
user verified live E002 execution returning 24 annual and 1 sick day remaining.
The weather exercise is paused; continue teaching the company-project flow.
The user resumed on 2026-12-16 and explicitly requested the full ToolMessage
round trip and docs/tool.md. tool_answer.py now retains original AIMessage/history,
executes the checked own-balance tool once, sends its validated result with a
matching tool_call_id, and validates a structured final answer before display.
The narrow final sentence and returned facts must match the authorized balance.
Existing preview/JSON execution commands remain available. Offline tests pass;
live conversational output still needs verification. See docs/tool.md.
llm_logging.py now wraps project smoke/classifier/answer/tool-selection model
invocations with safe stderr start/return/error logs. Tool IDs are logged after
validation, using id rather than the erroneous call key; no raw errors, prompts,
balances or credentials are logged. Terminal colors distinguish starts, returned
responses, warnings and errors; NO_COLOR/redirection/TERM=dumb disable colors.
Full formatting currently fails on the
paused weather exercise, which was left unchanged; source/test formatting passes.
Authentication, integration into the policy answer pipeline and PostgreSQL remain
pending. Teach this step before adding more
integration. Wait for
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
