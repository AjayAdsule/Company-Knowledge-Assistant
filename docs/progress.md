# Project progress

This is the single current status page. [Project setup](../README.md) · [Upload flow](upload.md) · [Architecture](architecture.md) · [Detailed task plan](../task.md) · [Past session notes](reference/progress-history.md)

## Frontend work

### ChatGPT-style neutral monochrome UI & mandatory auth routes (2027-01-02)

Replaced the warm alabaster + deep teal-green theme (`#0f766e`, `#e6f4f2`,
`#f8f8f6`, `#f3f3ef`) with a formal neutral monochrome design system
documented in `docs/design-system.md` (zero green/teal anywhere; light
`#fcfcfc`/`#f9f9f9`/`#ffffff` and dark `#212121`/`#171717`/`#2f2f2f`):
- **`docs/design-system.md`:** documented color, typography, spacing, radii,
  elevation, and component rules for light and dark modes.
- **`frontend/src/styles.css` & `frontend/index.html`:** replaced all tokens
  and component styles with neutral monochrome values, hairline dividers,
  uniform `22px` user message pills, avatar-free `16px` (`1.65` line-height)
  assistant prose, and floating pill composer elevation (`--shadow-composer`).
- **`frontend/src/App.tsx` & `frontend/src/AuthScreen.tsx`:** added mandatory
  `/login` and `/signup` client routes with redirect guard (preserving deep link
  destination in router state), redirected signed-in users away from auth
  routes, redirected logout/401 to `/login`, redesigned `AuthScreen` as a
  minimalist centered single-column card with pill inputs, and simplified the
  header to a borderless `52px` bar with a notebook title dropdown menu
  (`Rename`, `Open Studio`/`Chat`, `Delete`).
- **`frontend/src/components/Sidebar.tsx`:** converted to a borderless `260px`
  rail with ghost nav rows (`New notebook`, `Upload PDF`, `All notebooks`),
  compact borderless `Sources` and `Notebooks` lists, and soft active pill.
- **`frontend/src/components/ChatPane.tsx` & `Icons.tsx`:** removed the
  assistant avatar box, switched user bubbles to soft neutral pills, added
  `chevronDown` and `sliders` icons, and replaced the tall stacked bottom
  chrome with a single floating pill composer (`+` PDF attach, auto-growing
  input, compact `Search` strategy popover keeping `Rewrite`, `Step-back`,
  `Subquestions`, `HyDE`, and `All` toggles persisted under `pn_strategies`, and
  circular Send/Stop button).

Verification: `npm --prefix frontend run build` passed (`tsc -b && vite build`,
96 modules, `448ms`), `git diff --check frontend/ docs/design-system.md` passed,
and grep confirmed zero leftover green/teal hex tokens in `frontend/`. Live
browser inspection on `http://localhost:5173` confirmed light mode, dark mode,
zero green/teal values in loaded CSS, the borderless `260px` sidebar and `52px`
header, the notebook title dropdown menu (`Rename`, `Open Studio`, `Delete` +
`Escape` close), the composer's `Search` strategy popover (`Rewrite`,
`Step-back`, `Subquestions`, `HyDE`, `Enable all` + `Escape` close), and
neutral user/assistant chat layout with no overflow or alignment bugs. Added a
subtle top scroll fade on `.chat-pane::before` so scrolled prose dissolves
softly under the borderless header. Updated user message bubbles to match live
ChatGPT contrast (`#e8f3fe`/`#0c274a` light, `#173e76`/`#f6fafe` dark, `16px`
radius, `10px 16px` padding) with tighter heading-to-paragraph rhythm and clear
inter-turn spacing (`32px` below user bubble, `40px` before next user turn) in
a `680px` centered column. No commit or push created.

### Commit organization

User requested separate commits. Reviewed changes are grouped by purpose:
`a5cd401` adds backend authentication/notebook/history integration;
`b4f1383` adds live streaming with final validation; `97e9cf6` adds the React
frontend, TanStack Query and client routing. Frontend rules, setup, API contracts
and this tracker are recorded in a separate documentation commit. No push.
The two pre-existing local Bruno request edits remain uncommitted.

Commit review corrected CORS to allow PATCH (required for notebook renaming),
removed an accidentally added unused BackgroundTasks parameter from the RRF
inspection route, and corrected the root README description. These changes
preserve existing route payloads; no new functions were introduced. Staged
whitespace checks passed. No additional tests/Ruff or live checks were run.
The existing build/syntax results and open live acceptance below still apply.


### Live 20-question policy RAG evaluation & filename citations (2027-01-02)

Created live notebook `f999ea2c-98ea-418f-877f-aac0f8814c15` (`Policy RAG 20-Q Eval`),
uploaded all 5 synthetic Northstar policy PDFs (`expense_policy.pdf`,
`leave_policy.pdf`, `onboarding_policy.pdf`, `remote_work_policy.pdf`,
`security_policy.pdf`) via `POST /upload-document` (all 5 BullMQ jobs completed
in `24.34s`), and ran 20 questions across `multi-search` (all 4 strategies) and
`/answer` (`qwen3.8-omni-flash`):

| Strategy | Fallbacks | Top-1 Source (18 Qs) | Avg Top Score | Avg Hits |
| --- | --- | --- | --- | --- |
| `original` | — | 15/18 (83.3%) | `0.5969` | `2.50` |
| `rewrite` (`json_schema`) | **0/20** | 16/18 (88.9%) | `0.6113` | `3.00` |
| `step_back` | 2/20 | 15/18 (83.3%) | `0.5709` | `3.22` |
| `subquestion` | **0/20** | 13/18 (72.2%) | `0.5634` | `2.76` |
| `hyde` | 1/20 | **17/18 (94.4%)** | **`0.6177`** | `2.89` |

Latency: `multi-search` avg `8.05s` (`5.05–17.46s`); `/answer` avg `15.85s`
(`10.51–31.58s`). Notable wins: `Q06` (`"unused leaves nxt yr?"`) jumped from
`0` hits (`original`) to `0.6558` (`rewrite`); `Q17` (week-long vacation lead
time) moved from wrong PDF (`expense_policy.pdf`) to `leave_policy.pdf` with
`rewrite` and `step_back`; `Q20` (maternity/paternity leave) correctly refused
with empty citations.

Fixes applied from eval findings:
- **`src/company_rag/services/retrieval/chat_answer.py`:** added
  `_resolve_source_labels` to map internal document UUID `source` fields to
  original uploaded filenames (e.g., `leave_policy.pdf`) via
  `upload_repository.list_chat_uploads` before answer generation and citation
  validation, so citation pills and `chunks` display readable filenames without
  re-indexing Qdrant.
- **`frontend/src/App.tsx`:** enabled `include_hyde: true` in
  `DEFAULT_STRATEGIES` (now `rewrite` + `step_back` + `hyde` on by default;
  `subquestions` toggleable) because `hyde` delivered the highest Top-1 accuracy
  (`94.4%`).

Verification: `ruff check` + `ruff format --check` passed on `chat_answer.py`,
`pytest` passed **56/56** targeted retrieval tests (`0.98s`), `npm --prefix
frontend run build` passed (`441ms`), and `git diff --check` passed.

Still open from eval:
- `Q19` (`"What is the CEO's annual salary and phone number?"`) hit HTTP 503 on
  `/answer` during the batch run (`multi-search` succeeded 200 with 0 fallbacks).
- `Q14` (multi-part cross-document question) missed `"90 calendar days"` from
  `onboarding_policy.pdf` p.3 despite answering accurately that remote work
  starts after probation.

### Latest slice: query strategy toggles, rewrite `json_schema` fix & retrieval cleanup

Enabled side-by-side query strategy control in the UI and optimized the backend
retrieval pipeline:
- **Backend fixes & cleanup:**
  - `src/company_rag/services/query_rewrite_service.py`: switched
    `with_structured_output(QueryRewrite, ...)` from `function_calling` to
    `json_schema` (matching `step_back`, `subquestions`, `hyde`, and answer
    generation) to eliminate Qwen `ValidationError` fallbacks.
  - `src/company_rag/schemas/retrieval.py` & `controllers/retrieval.py`: raised
    `AnswerRequest.max_variants` default from `8` to `10` and applied
    `AnswerRequest` to `POST /documents/{chat_id}/answer` so JSON and streaming
    endpoints share the same defaults (`rewrite` + `step_back` enabled; all four
    toggleable per request).
  - `src/company_rag/services/retrieval/reranker.py`: added sanitized warning
    logging when `rerank_chunks` falls back to the prior order instead of
    swallowing errors silently.
  - `src/company_rag/services/retrieval/variants.py`: reused `_load_topic_hints`
    across rewrite/subquestions/HyDE resolvers and extracted
    `_deduplicate_variants` to remove duplicate boilerplate.
  - `src/company_rag/services/retrieval/chat_search.py`: avoided calling
    `validate_question()` twice in `retrieve_chat_documents_rrf`.
  - `src/company_rag/services/retrieval/answer_stream.py`: emitted the active
    strategy names in the initial streaming status message.
- **Frontend UI & strategy controls:**
  - `frontend/src/types.ts`, `queries.ts`, `App.tsx`, `ChatPane.tsx`,
    `styles.css`: added `SearchStrategies` toggle chips (`Rewrite`, `Step-back`,
    `Subquestions`, `HyDE`, and `All`) above the composer bar (persisted in
    `localStorage` under `pn_strategies` with safe boolean validation) and a
    collapsible `Retrieval (N)` breakdown panel on new assistant messages showing
    each chunk's `source`, `page`, `rrf_score`, and `matched_strategies`.
    Cleared `uploadStatus` across notebook switches/logout and guarded
    background indexing banners by active `chatId`. Added `aria-pressed`,
    `aria-controls`, `role="region"`, dynamic copy `aria-label`, `:focus-visible`
    outlines, `tabular-nums`, and mobile wrapping (`<= 640px`). Fixed CSS tokens
    to use existing `--line`, `--muted`, `--ink`, `--accent-soft`, and
    `--accent-ink`.
  - `src/company_rag/services/retrieval/answer_stream.py` & `reranker.py`:
    wrapped two `E501` lines and upgraded `_request_chunk_order` and
    `rerank_chunks` to Python 3.12 type parameter syntax (`UP047`).

Verification:
- `uv run --offline pytest`: **454 passed, 2 failed** (6.03s). All targeted
  retrieval tests passed; the 2 failures are pre-existing contract drift in
  `tests/test_memory_api.py` (`test_answer_api_with_memory_disabled_skips_stm_and_ltm`
  expects STM not saved when Mem0 is disabled; `test_answer_api_multi_turn_with_memory_enabled`
  mock `fake_save_message` lacks the `citations` kwarg).
- `npm --prefix frontend run build`: passed (`tsc -b && vite build`, 96 modules, 488ms).
- `git diff --check`: passed (13 modified files, `448 insertions(+), 75 deletions(-)`).
- `uv run --offline ruff check src/ tests/`: **0 errors** in all modified files
  (`answer_stream.py` and `reranker.py` now pass lint and format cleanly);
  3 pre-existing errors remain outside this slice (`main.py` `I001`,
  `models/database.py` `I001`, `chat_service.py` `E501`).
- Automated visual browser testing was skipped because Google Chrome (`DevToolsActivePort`) is not installed/running on this machine; live provider comparisons (`compare-rewrite`, `compare-step-back`, `compare-subquestions`, `compare-hyde`, `compare-rag`) and manual browser checks remain open. No commit or push created.

### Previous slice: original modern 2-panel responsive UI

Replaced the NotebookLM-style 3-column floating-card layout with an original,
responsive employee knowledge workspace across modular components:
- Added `frontend/src/components/Icons.tsx`, `HomeView.tsx`, `Sidebar.tsx`,
  `ChatPane.tsx`, and `StudioView.tsx`.
- Updated `frontend/index.html`, `frontend/src/AuthScreen.tsx`,
  `frontend/src/App.tsx`, and `frontend/src/styles.css` with a warm alabaster +
  deep teal palette, light/dark theme toggle (`pn_theme` in `localStorage`),
  and responsive breakpoints (`<= 960px` slide-over drawer, `<= 640px` compact
  mobile layout).
- Desktop workspace now uses a collapsible 2-panel shell (left rail with
  sources, PDF upload status, and notebook switcher; centered chat canvas with
  drag-and-drop PDF upload, starter prompt chips, auto-growing composer, copy
  confirmation, and citation pills). Disabled Studio tools moved out of the
  permanent right column to `/notebooks/:chatId/studio`.
- Preserved all auth, TanStack Query v5, React Router v7 routes, streaming
  `Generating · not yet validated` preview handling, cancellation, upload
  polling, inline rename, and 401/logout cache clearing behavior.

Verification: `npm --prefix frontend run build` passed (`tsc -b && vite build`,
95 modules, 430ms) and `git diff --check frontend/` passed. Visual browser
inspection and live end-to-end interactions remain pending. No commit or push
created.

### Previous slice: NotebookLM-style 3-pane UI and typography

Redesigned `frontend/index.html`, `frontend/src/App.tsx`, and
`frontend/src/styles.css` to match Google NotebookLM's layout and typography:
- Loaded Google Fonts `Inter` and `Plus Jakarta Sans` with readable sizing
  (`14px` base, `14.5px` chat prose, `24–32px` headings).
- Replaced the desktop single-tab view with a **3-column floating-panel
  workspace** (`Sources` | `Chat` | `Studio`) on a cool neutral canvas
  (`#edf0f4`), with rounded white cards (`16px` radius) and collapsible left/right
  sidebars (`sourcesCollapsed`, `studioCollapsed`).
- Preserved the mobile/tablet tab bar (`<= 1024px`) tied to the existing React
  Router URLs, plus all auth, TanStack Query, upload polling, streaming preview,
  citation, rename, and disabled Studio behaviors.
- Updated top bar, Home screen, Auth screen, source list, citation pills,
  streaming banner, and Studio 2-column grid with crisp cobalt/slate palette.

Verification: `npm --prefix frontend run build` passed (`tsc -b && vite build`,
90 modules, 414ms). Visual browser inspection and live interaction checks
remain pending. No commit or push created.

### Previous slice: live answer previews with final validation

**Stream endpoint defaults (2026-12-28):** Added `AnswerRequest(RRFSearchRequest)`
with `include_rewrite=True` and `include_step_back=True` and applied it to
`POST /documents/{chat_id}/answer/stream` only. `POST /documents/{chat_id}/answer`,
`/multi-search`, and `/rrf-search` keep `RRFSearchRequest`/`MultiSearchRequest`
(`False` defaults). Callers can still explicitly pass `false` to override.

**Streaming buffer fix (2026-12-28):** Fixed `generate_answer_from_chunks` in
`src/company_rag/services/policy_service.py` so live streaming no longer buffers
the entire response inside LangChain's `with_structured_output(..., include_raw=True)`
`RunnablePassthrough.assign` + `PydanticOutputParser` wrapper. When
`on_answer_preview` is set with `structured_output_method="json_schema"`, it now
binds the JSON schema directly to the raw chat model (`response_format=Answer`
for Qwen, `response_mime_type="application/json"` + `response_json_schema` for
Gemini), streams raw `AIMessageChunk` text incrementally through `parse_partial_json`,
and still validates the final complete JSON with `Answer.model_validate_json`
plus `validate_citations` before persistence. Non-streaming `/answer` is
unchanged. Verified offline with a fake 4-chunk streaming model for both Qwen
and Gemini branches (`PREVIEWS` emitted incrementally: `'Employees get '` ->
`'Employees get 20 days of leave.'`), plus `git diff --check`. Live browser and
provider streaming check remains pending.

User approved showing provisional answer text while the model generates it,
followed by final schema/citation validation. Replaced the previous post-validation
chunk delivery with live provider streaming through the shared invoke_model
telemetry boundary. The stream service uses an async generator and a bounded
queue with a worker-owned DB session; preview callbacks extract only the answer
field. Complete raw JSON must parse strictly and pass existing citation checks
before history persistence or LTM scheduling. The JSON endpoint is unchanged.

The frontend replaces provisional snapshots, labels them “Generating · not yet
validated”, hides copy actions, and shows citations only with the final answer.
Errors remove provisional text and restore the draft. Uncited output uses the
existing insufficient-context fallback. Cancellation signals stop publication
and are checked before persistence, but a racing validated write may finish.
Synchronized frontend rules, API/architecture docs, READMEs and task requirements.
The function walkthrough is in docs/frontend.md.

Verification: frontend TypeScript/Vite production build passed (90 modules),
changed Python modules passed AST parsing, and git diff --check passed. An initial
build command from the repository root failed (no package.json); rerunning in
frontend succeeded. Tests and Ruff were neither added nor run, per project rules.
No live provider request or browser end-to-end verification was performed; live
preview cadence, invalid-citation removal, persistence, cancellation and both
configured provider paths remain open acceptance. No commit or push created.
Next step: exercise those live flows with the updated backend and frontend.

### Previous slice: queries, validated streaming and client routing

Implemented TanStack Query v5 for notebook/source/message reads, create/rename/
upload/answer mutations, and indexing polling. Cache keys include account/chat;
logout and 401 clear caches. The new authenticated POST
`/documents/{chat_id}/answer/stream` sends NDJSON status, validated answer pieces,
and a complete `ChatAnswerResponse` including chunks. The existing JSON endpoint
remains available. The service owns its database session and reuses existing
answer validation and history persistence; optional LTM uses background tasks.
This is validated answer delivery, not live provider-token streaming.

React Router v7 owns `/` and `/notebooks/:chatId/{chat,sources,studio}`; an omitted
tab defaults to Chat. Sign-in preserves deep links. Unknown routes and unavailable
notebooks have explicit views. Route changes abort pending delivery and refresh
history. Stop receiving cannot guarantee server-side generation cancellation.
Production hosting requires an index.html fallback for frontend paths.

Added frontend/AGENTS.md and docs/frontend.md (contracts, architecture, function
walkthrough and hosting); synchronized root/frontend README, docs index,
architecture and task requirements. Preserved all pre-existing uncommitted work.

Verification: the pre-routing production build passed TypeScript and Vite.
Backend AST parsing and git diff whitespace checks passed before routing. Initial
npm installs failed with sandbox DNS errors; authorized retries installed the
dependencies. One build invocation from the repository root failed because the
package.json is under frontend; rerunning there succeeded. Tests and Ruff were
not run or added, per project instructions. No commit or push was created.
Final routing build passed TypeScript and Vite (90 modules). Backend AST parsing
and git diff whitespace checks also passed after the routing changes. Live
backend/frontend flows have not been exercised for this slice.

Next acceptance: exercise live streamed success/error, disconnect and history
reconciliation, auth expiry, indexing completion, deep-link refresh, back/forward
and sign-out with requests in flight. History persistence remains best effort,
and stream heartbeat/replay/idempotency and server cancellation are not provided.

### Earlier frontend integration context

Frontend is a separate React workstream for the employee knowledge workspace
that presents the RAG system. The user expanded the request to a complete
NotebookLM-inspired flow: account access, notebook home, Sources, Chat, and
Studio. The specific notebook link requires access from a different Google
account; the signed-in reference workspace was inspected using an empty
notebook. The React app in `frontend/` now has login/sign-up, Google Identity
button, a localStorage API session, notebook listing and creation, PDF upload
with job polling, chat history and answer/citation UI, plus disabled Studio
placeholders. Backend routes have been added for Google sign-in and message
history, and chat answers now save messages even when Mem0 memory is disabled.
The frontend production build passes after the desktop typography update. At
wide viewports (1100px and above), headings, body copy, controls, notebook cards,
and chat text now use larger sizes and roomier spacing. The Vite app is running
at `http://127.0.0.1:5173/`; the existing API on port 8000 responds to `/health`,
and its CORS preflight allows the frontend origin. Refreshing the app restored
the notebook list. Starting `./start` found the API port already occupied, so it
did not replace that existing process. Google sign-in, PDF upload, and chat
answer flows have not been exercised end to end. Studio actions remain
placeholders until generation routes exist. The specific shared NotebookLM link
still requires access from its owner.

The first live answer attempt exposed a backend `TypeError`: the answer flow
passed citations to `record_conversation_turn`, but the function signature
omitted that parameter. Added the citations parameter to the turn recorder so
assistant citations can be saved to message history. The updated function
signature imports successfully; the end-to-end answer request has not yet been
retried. Mem0's missing spaCy/fastembed notices are optional feature notices and
were not the cause of the 500.

See the **Frontend** section in [task.md](../task.md) for scope and planned
slices. Continue here when the user asks for frontend work.

## Backend work

The existing status and plan below track the Python RAG backend. Continue this
section only when the user asks for backend/RAG work.

### Latest implemented: Qwen3-Rerank default chunk ordering

Direct `/retrieve` now reranks its retrieved chunks with `qwen3-rerank`, and
`/answer` reranks the RRF-fused candidates before passing them to the existing
answer model. The Qwen adapter reuses the existing DashScope key and configured
regional Qwen host. It maps ranked result indices back to existing chunk objects,
preserving source/page citation data and vector/RRF scores. Missing credentials,
provider errors, and malformed responses fall back to the prior order. The
answer model is unchanged. The opt-in `/multi-search` and `/rrf-search` inspection
endpoints retain their raw ordering. The implementing agent did not make a live
provider request or run tests/Ruff. The user reported a local direct
retrieval result with the relevant skills chunk first and non-descending vector
scores, consistent with reranking. The user's `/rrf-search` response showed the
expected raw fused scores and strategy labels. The `/answer` path remains
unverified live.

### Frontend authentication and chat integration (in progress)

Added backend `/auth/google`, which verifies a Google ID token against the
configured web client ID, requires a verified email, finds or creates/links an
account, and returns the existing short-lived API JWT. Account persistence now
has a unique nullable Google subject in additive migration `0007`. Added
owner-scoped `GET /chats/{chat_id}/messages`, saved STM turns independently of
whether Mem0 is enabled, and store answer citations in message history using
additive migration `0008`. Configured FastAPI CORS for the local frontend
origin. The public client ID supplied by the user is in ignored local `.env`
files, not in tracked configuration. These routes and migrations have not yet
been integration-verified.

### Planned next: Flow 3 — chat memory (PostgreSQL STM + Mem0 LTM)

User confirmed we will use **Mem0 (`mem0ai`)** for long-term memory instead of
custom fact extraction/eviction logic. Scope:
- **PostgreSQL STM:** `messages` table (additive migration) for recent turns
  per owned chat.
- **Mem0 LTM:** dedicated Qdrant collection (e.g., `user_memories`) reusing
  `QDRANT_URL`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, and configured
  `AI_PROVIDER` credentials, scoped by `user_id=owner_id`.
- Memories stay separate from PDF chunks and must never be cited as document
  evidence.

Detailed steps 14–17 are in [task.md](../task.md). **Step 14** is implemented
in code: `mem0ai>=2.2.1` is added to `pyproject.toml` and installed in `.venv`
(alongside `posthog==8.20.1` and `protobuf==6.33.6`, with no conflict against
`qdrant-client==1.20.1`). Verified `mem0ai==2.2.1` signatures and providers:
`Memory.add` takes keyword-only `user_id`/`run_id`, `Memory.search` and
`Memory.get_all` require `filters={"user_id": owner_id}` and `top_k`, and both
`langchain` and native `gemini`/`openai`/`huggingface`/`qdrant` providers are
available. Importing `mem0` creates `MEM0_DIR` (defaults to `~/.mem0`), so
Step 15 should set `MEM0_TELEMETRY=false` (and a safe `MEM0_DIR` when needed).
`MemorySettings` (`memory_enabled=False`, `memory_collection_name="user_memories"`,
`memory_history_window=10`, `memory_top_k=5`). **Step 15** is implemented in
code: added `src/company_rag/schemas/memory_schema.py` (`MemoryItem`) and
`src/company_rag/services/memory/ltm.py` (`build_mem0_config`, lazy thread-safe
client init with `MEM0_TELEMETRY=false`, `reset_memory_client`, `add_memory`,
`search_memories`, and `get_all_memories`), scoped by `user_id=owner_id` (and
optional `run_id=chat_id`), reusing existing `QDRANT_URL`, `EMBEDDING_MODEL`,
`EMBEDDING_DIMENSIONS`, and `AI_PROVIDER` credentials, with safe `[]` fallback.
**Step 16** is implemented in code:
added `Message` SQLAlchemy model in `src/company_rag/models/database.py`,
additive Alembic migration `migrations/versions/0006_messages.py` (with role
check constraint and `ix_messages_owner_chat_created` index), `ChatMessage`
contract in `src/company_rag/schemas/memory_schema.py`, and
`src/company_rag/repositories/message_repository.py` (`save_message` and
`list_recent_messages`). **Step 17** is implemented in code: added
`src/company_rag/services/memory/context.py` (`format_memory_context`,
`load_memory_context`, `record_conversation_turn`), `answer_with_memory_prompt`
in `src/company_rag/llm/prompts.py`, optional `memory_context` parameter on
`generate_answer_from_chunks`, and opt-in wiring in
`answer_chat_documents_with_rrf` behind `memory_settings.memory_enabled`
(default `False`). Citation validation stays strictly bound to real PDF chunks.
Migration `0006` must be applied before enabling memory. Added offline API
tests in `tests/test_memory_api.py` covering disabled bypass, multi-turn STM +
LTM prompt injection, invalid memory citation rejection (HTTP 422), safe
fallback on STM/LTM failure, Mem0 `user_id` filter enforcement, and unowned
chat rejection. Verified offline: `tests/test_memory_api.py` and
`tests/test_chat_rrf_answer.py` passed (9/9), and Ruff lint and format checks
passed for all Flow 3 files. Live multi-turn verification and commits remain
pending.

### Codebase improvement work

Slice 1 of `codebase-improvement-plan.md` is implemented. Account, chat, and
upload persistence now live in separate repositories. PDF filesystem operations
moved to `pdf_storage.py`. API, CLI, worker service callers, existing test mock
targets, and the PDF inspection script use the new modules. Function bodies,
queries, transaction boundaries, and storage paths were preserved.

Verification completed with 424 offline tests passing and repository-wide Ruff
lint passing. The full format check reports only the known paused
`scripts/learning/tool_calling_exercise.py` failure. An initial lint run found
long lines introduced by renamed imports/mock targets, corrected by formatting.
The first sandboxed uv invocation could not access its cache, so verification
ran with approved cache access. Live services were not exercised.

Slice 2 is implemented. A one-query budget returns the original before loading
hints or calling expansion models. Larger budgets select at most
max_variants minus one enabled strategies, in rewrite, step-back, subquestions,
HyDE order. Selected calls remain concurrent. Queries are deduplicated and
truncated to the budget, including multi-query subquestion output. Failed calls
and invalid outputs fall back to the original. Multi-search now includes
strategy_outcomes so deduplication preserves failure visibility.

Verification for slice 2 completed with 432 offline tests passing, including
eight new budget/invalid-output cases. Existing failure coverage now asserts
outcome visibility and a single embedding of the original. Repository-wide
Ruff lint and git diff whitespace checks pass. The full formatting check still
reports only the known paused weather exercise. Live provider behavior was
not exercised. No commits were created.

Slices 3–6 now have their code and documentation implemented. Slice 6's live
advanced answer-quality acceptance remains blocked on explicit approval.

- Slice 3 moved document workflows into services/documents/, split retrieval
  into variants, chat_search, fusion, and chat_answer modules, extracted shared
  HTTP dependencies, and moved CLI comparison handlers into commands/.
  All callers and test mock targets use the new locations.
- Slice 4 added QDRANT_URL and EMBEDDING_DIMENSIONS, collection model metadata,
  validation on read/write, a non-destructive adopt-index command, and shared
  local embedding instances with construction and inference locks.
- Slice 5 centralized upload size validation, added typed error reasons, scoped
  upload/retry database sessions to their worker thread, and added a direct
  retrieval request schema. Existing recovery and cleanup behavior is covered.
- Slice 6 moved evaluation question files under evals/questions/, added portable
  expected-document labels, added compare-rag with owned/indexed expected-source
  validation and content-free metrics, and added three Bruno requests. Current
  architecture, upload, embedding, retrieval, and CLI documentation is updated.
- A final budget check reserves one slot per scheduled strategy so multiple
  subquestions cannot discard the output of a concurrently scheduled HyDE call.

Local verification completed on 2026-12-26. uv sync succeeded. The final suite
passed 450 tests. Repository-wide Ruff lint passed, all 134 Python files under
src/ and tests/ passed formatting, and git diff --check passed. The full
repository format check still flags only the pre-existing paused weather
exercise. New coverage includes index identity mismatch and legacy adoption,
concurrent embedding reuse, upload limits, direct request validation, and
evaluation ownership, missing-index, answer-failure, and privacy checks.

Intermediate refactor checks found stale mock locations, duplicated import
aliases, a test variable collision, and use of an unsupported Qdrant context
manager in a new test. These were corrected and the complete suite rerun.

Live local evidence:
- PostgreSQL, Redis, and Qdrant are running. Qdrant is version 1.20.3.
- All 33 company_policies vectors and 302 uploaded_documents vectors were
  regenerated locally from stored chunk text using the configured cached model.
  Maximum component differences were 1.04e-7 and 1.16e-7 respectively. Matching
  embedding identity metadata was then recorded. Existing points were preserved.
  Other collections were untouched.
- Before caching, model construction took 3623.7 ms initially and 25.1 ms on
  repetition. A subsequent cached run took 1981.0 ms initially and 1.01 ms on
  repetition. These are separate runs, not a controlled cold-start comparison.
  Eight concurrent requests shared one model and produced identical 384-element
  vectors for identical synthetic text.
- The previously used evaluation chat contains two owned, described documents.
  Local PDF checks identified one résumé and one employment letter.
- Direct retrieval through the real FastAPI route with an overridden identity
  dependency and live PostgreSQL/Qdrant returned HTTP 200 for Q01–Q06. This check
  exercised retrieval, while authentication remains covered by offline tests.
  Hit counts / expected-document hit counts were Q01 1/0, Q02 4/4, Q03 2/0,
  Q04 0/0, Q05 6/6, and Q06 8/8. These figures measure document selection.

Remaining acceptance:
Automatic approval review rejected the advanced live comparison because it
would send private document evidence and generated answers to an unverified
model destination without specific authorization. The configured provider is
Qwen, model qwen3.8-omni-flash, host ap-southeast-1.maas.qwencloudapi.com.
Request explicit approval for that payload and destination before retrying.
Local checks proceeded without chat-model calls.

After approval, run compare-rag on the same six questions and owned documents,
review answer support against real evidence, and record latency, ledger usage,
citation validity, failures, and expected-source selection. The command reports
citation-reference validity separately from factual support. Keep advanced
strategies opt-in. Keep codebase-improvement-plan.md until this remaining check
is complete, then delete it as requested and remove dangling references.
No Git commit or push has been performed.

### Where we are

Local startup now uses `./start` to start Compose services, apply migrations,
and run FastAPI and the BullMQ worker together. Startup and Ctrl+C shutdown
are unverified. Next check both processes locally with Docker running.

The policy RAG and protected fictional employee tools are implemented. The
FastAPI upload API saves an authenticated user’s PDF, submits its document ID
to BullMQ/Redis, and a separate worker indexes it into Qdrant. The owner can
check `GET /jobs/{job_id}`. The user reports that the local upload/worker/status
flow works. This report does not include job IDs, worker failure evidence, or a
Qdrant retrieval result.

**Earlier milestone check:** 424 offline tests passed (including 4 Step 11 tests in
`tests/test_multi_search.py`, 4 Step 12 tests in `tests/test_rrf.py`, and 3
Step 13 tests in `tests/test_chat_rrf_answer.py`); repository-wide Ruff lint
and formatting checks for all changed Python files passed (161 files
formatted; only untouched `scripts/learning/tool_calling_exercise.py` remains
flagged). A live Redis diagnostic job was added, read back in waiting state
and removed. The user reports a working local upload/worker/status flow and
a failed-job observation; the latter's exact HTTP response was not supplied.

### Next checkpoint

The BullMQ upload, worker, recovery and owner-scoped status paths are locally
implemented and covered by offline tests. Recovery returns existing waiting or
running jobs, gives 409 for completed or failed jobs, and enqueues an absent
job. Repeating indexing of the same uploaded PDF keeps the same Qdrant point
IDs. Failed worker errors are sanitized. The user reported the local happy path
works; the live diagnostic confirms Redis connectivity. No automatic job or PDF
deletion exists, so a production retention/cleanup policy remains open.

The user chose to defer B1 and move to B2. B1 remains on the to-do list: confirm
the selected chat contains the intended resume, then rerun and review its
baseline because the prior run against chat
`4fc139b8-9594-4d0f-92b6-911ba36958c1` returned empty hit lists for three resume
questions. The B2a description groundwork is now implemented in code: uploaded
PDF indexing samples bounded text from across the document, asks the configured
LLM for a short topic description, and stores it with the document in
PostgreSQL. Description status is tracked and model-generation failure does not
stop indexing. Migration 0004 must be applied before worker use. Offline tests
cover bounded sampling, validated generation, ready-description reuse and
failure handling; live provider and worker verification remain open. A shared
LLM call ledger is implemented in code; migration 0005 adds `llm_calls`, and
`invoke_model` records operation, prompt identifier, available workflow links,
provider/model, available usage, duration and outcome. It does not store prompt
or response text. Persistent telemetry needs migration 0005; live usage capture
remains unverified. The full offline suite passes (377 tests), as do repository
Ruff lint and formatting checks for changed files. **B2 Slice 1** is now
implemented in code: `list_ready_document_descriptions` fetches only `ready`
non-null topic descriptions matching both `owner_id` and `chat_id` (ordered by
document ID), and `build_description_context` / `load_chat_description_context`
normalize, deduplicate, and pack descriptions that fit within a 1,500-character
budget (skipping oversized entries so later shorter ones can still fit). **B2
Slice 2** is now implemented in code: `schemas/query_rewrite.py` defines the
bounded `QueryRewrite` output contract, `llm/query_rewrite_prompt.py` adds a
topic-independent `ChatPromptTemplate`, and `services/query_rewrite_service.py`
provides `rewrite_query` via `invoke_model`. **B2 Slice 3** is now
implemented in code: `retrieve_chat_documents` accepts opt-in
`use_query_rewrite=False` (leaving the HTTP route and default behavior
unchanged until Slice 4 review), loads authorized ready descriptions through
`_resolve_search_query`, rewrites the query while retaining owner/chat/document
Qdrant filters, and safely falls back to rewriting without hints (on context
load errors, rolling back the read transaction if supported) or to the original
question (on model/validation errors). **B2 Slice 4** is now implemented in
code: `schemas/retrieval_baseline.py` adds `RewriteComparisonItem` and
`QueryRewriteComparison`, `services/retrieval_baseline_service.py` adds
`_run_question` (also fixing the latent `point.id` -> `point.chunk_id` bug on
non-empty hits) and `compare_chat_query_rewrite`, and `cli.py` adds
`company-rag compare-rewrite --chat-id <id> --questions-file <path>`. The
comparison JSON now prints the actual `search_query` used for both `original`
and `rewritten` runs plus `rewrite_fallback` (removing repeated `question_id`
and `question` fields). A first live run on chat
`852be93d-8545-4285-9ba4-76e14250daeb` (`Q01`–`Q05`) showed stronger recall
and top scores on `Q02` (`0.455` -> `0.663`), `Q03` (`0.376` -> `0.433`), and
`Q05` (`0.501` -> `0.599`), extra hits on `Q01` (`1` -> `3`), and `0` hits on
`Q04` in both modes, with ~`3`–`6.6s` extra latency per query. A second live
run with `search_query` output (`Q01`–`Q06`) confirmed:
- `Q02` (`0.455` -> `0.749`, 4 -> 10 hits) and `Q03` (`0.376` -> `0.629`, 2 -> 7 hits, bringing the resume `3a568c88...` ahead of the offer letter `4caf2769...`) improved strongly.
- `Q05` (`0.501` -> `0.563`, 6 -> 10 hits) stayed on the offer letter (`4caf2769...`).
- `Q04` ("which company offer i accept") jumped from 0 -> 10 hits (`0.649`), but the rewrite over-stuffed the resume topic description (React.js, TypeScript, Node.js...), causing 9/10 hits to come from the resume instead of the offer letter.
- `Q01` and `Q06` triggered safe `ValidationError` fallback (`rewrite_fallback: true`) after the LLM returned (~`3.9s`), proving fallback works while revealing the schema/output validation mismatch to inspect.
- Each `query_rewrite` call took ~`2.9`–`5.9s`, and `create_embeddings()` reloaded model weights on every search call (12 loads for 6 comparisons).
Rewriting remains off by default on `POST /documents/{chat_id}/retrieve`.
Deferred improvement notes (Priorities 1–10, test checklist, and roadmap) are
saved in [improvements.md](improvements.md). Offline verification passes (394
tests, including 17 new B2 tests in `tests/test_query_rewrite.py`), as do
repository Ruff lint and formatting checks for changed files. Next: user chose to defer [improvements.md](improvements.md) and move forward
with the task plan. **B3 (Step 8: step-back question)** is now implemented in
code (opt-in): `schemas/step_back.py` defines the bounded `StepBackQuestion`
contract, `llm/step_back_prompt.py` adds a topic-independent
`ChatPromptTemplate`, `services/step_back_service.py` adds
`generate_step_back_question` via `invoke_model`,
`uploaded_document_retrieval_service.py` adds opt-in `use_step_back=False` with
safe fallback to the original question (rejecting simultaneous
`use_query_rewrite` and `use_step_back`), `retrieval_baseline.py` and
`retrieval_baseline_service.py` add `compare_chat_step_back`, and `cli.py` adds
`company-rag compare-step-back --chat-id <id> --questions-file <path>`.
Default HTTP retrieval behavior is unchanged. A first live `compare-step-back`
run on chat `852be93d-8545-4285-9ba4-76e14250daeb` (`Q01`–`Q06`) fell back on
all 6 items (`step_back_fallback: true`). Diagnosis on `qwen3.8-omni-flash`
showed `method="function_calling"` often replies with plain text
(`tool_calls=0`), producing `None` and triggering `ValidationError` (1/6
succeeded in a replay), whereas `method="json_schema"` succeeded 6/6 (and is
also recommended by the installed Gemini SDK). `step_back_service.py` is now
switched to `method="json_schema"`; the user confirmed live `compare-step-back`
now works (specific output was not pasted). **B4 (Step 9: subquestions)** is
implemented (opt-in, `method="json_schema"` + bounded `topic_hints`) with
`company-rag compare-subquestions`. A first live run on `evals/questions/questions.json`
succeeded on 5/6 items (`Q04` fell back), returning 1 subquestion per item
because all 6 questions are single-part (`Q05` score `0.501` -> `0.528`; `Q06`
ranked page 1 chunk first). After adding bounded PostgreSQL `topic_hints`
(with anti-leak guardrails and rollback fallback) and
`evals/questions/questions_subquestions.json` (`SQ01`–`SQ04`), the user confirmed live
multi-part `compare-subquestions` works (specific JSON not pasted). **B5 (Step
10: HyDE)** is implemented (opt-in, `method="json_schema"` + bounded
`topic_hints`) with `company-rag compare-hyde`. A live `compare-hyde` run on
chat `852be93d-8545-4285-9ba4-76e14250daeb` (`Q01`–`Q06`) succeeded **6/6**
(`hyde_fallback: false`), improving every question: `Q01` (`1` -> `10`,
`0.439` -> `0.680`, bringing resume `3a568c88...` to 9/10 hits), `Q02` (`4` ->
`10`, `0.455` -> `0.649`), `Q03` (`2` -> `3`, `0.376` -> `0.401`, adding a
resume hit), `Q04` (`0` -> `5`, `0.434`, all from offer letter `4caf2769...`
with no resume leakage), `Q05` (`6` -> `8`, `0.501` -> `0.526`), and `Q06`
(`8` -> `4`, `0.417` -> `0.513`, tighter top score while dropping page 1 hit
`177a88c4...`). Latency was ~`9.8`–`18.3s` per HyDE call. Verification passed:
`uv sync`, `uv run pytest` (413 passed, including 19 new tests in
`test_step_back.py`, `test_subquestions.py`, and `test_hyde.py`), `uv run ruff
check .`, `git diff --check`, and formatting on all changed files (157
formatted; only untouched `scripts/learning/tool_calling_exercise.py` flagged).
Note `query_rewrite_service.py` still uses `function_calling`, which likely
caused its `Q01`/`Q06` fallbacks (and a `ValidationError` fallback observed in
live `/answer` logs). **B6–B7 (Steps 11–13: multi-search, RRF, and answer
integration)** are now implemented in code (opt-in, preserving default
`POST /documents/{chat_id}/retrieve` and `generate_answer`):
- **Step 11 (multiple searches):** `schemas/retrieval.py` adds
  `StrategySearchResult`, `MultiSearchRequest`, and `MultiSearchResponse`;
  `vector_repository.py` adds single-connection `search_chat_documents_batch`;
  `uploaded_document_retrieval_service.py` adds `retrieve_chat_documents_multi_search`
  (loading `topic_hints` once, running enabled strategies concurrently with
  per-strategy fallback, deduplicating/capping at `max_variants`, batch-embedding
  via `embed_documents`, and filtering by `minimum_chunk_score`);
  `controllers/retrieval.py` exposes opt-in `POST /documents/{chat_id}/multi-search`.
  The user confirmed live `/multi-search` on chat `852be93d-8545-4285-9ba4-76e14250daeb`
  returned all 5 labeled lists (`rewrite` surfaced resume `Fyntune Solutions Pvt. Ltd.`
  while the other 4 surfaced `MindCraft Software Pvt. Ltd.`).
- **Step 12 (RRF):** `services/retrieval/fusion.py` adds `fuse_search_results` using
  1-based `1 / (rrf_k + rank)` fusion, deduplication, deterministic tie-breaking,
  and `limit`; `uploaded_document_retrieval_service.py` adds
  `retrieve_chat_documents_rrf`; `controllers/retrieval.py` exposes opt-in
  `POST /documents/{chat_id}/rrf-search`. The user confirmed live `/rrf-search`
  worked.
- **Step 13 (structured answer):** `services/policy_service.py` extracts
  `generate_answer_from_chunks` (fixing `user_id=owner_id` for `invoke_model`
  telemetry); `uploaded_document_retrieval_service.py` adds
  `answer_chat_documents_with_rrf` (`structured_output_method="json_schema"`
  with 0-based page conversion for citation validation); `controllers/retrieval.py`
  exposes opt-in `POST /documents/{chat_id}/answer`. The user confirmed live
  `/answer` worked (specific JSON response was not pasted).
Verification passed: `uv sync`, `uv run pytest` (424 passed, including 11 new
tests in `test_multi_search.py`, `test_rrf.py`, and `test_chat_rrf_answer.py`),
`uv run ruff check .`, `git diff --check`, and formatting on all changed files
(161 formatted; only untouched `scripts/learning/tool_calling_exercise.py`
flagged). Next: optionally switch `query_rewrite_service.py` to `json_schema`
and run a formal side-by-side baseline vs. RRF-answer evaluation, or address
deferred items in [improvements.md](improvements.md). Relevance cutoff tuning
remains open.
A7 is implemented as chat-scoped direct retrieval, per user direction.
Chat creation, chat-linked uploads, owner/chat Qdrant metadata and retrieval
are implemented in code with an additive migration. Retrieval now filters weak
matches with configurable `MINIMUM_CHUNK_SCORE` (default 0.35). See
[chat/document design](chat-document-design.md). Verification: 365 tests passed;
Ruff lint and formatting checks passed for changed files. Repository-wide format
still flags only the paused weather exercise. Existing database rows, files and
vectors were preserved.
The authenticated `GET /chats` route now lists only the current user's chats
with titles and creation times for client switching; ownership is covered by
an API test.
`GET /chats/{chat_id}/documents` now lists original filenames and document IDs
for an owned chat. Migration `0003_uploaded_filenames` persists filenames; the
user must apply migrations before using this route.
The user confirmed that a new resume appears with its original filename; two
older uploads show `upload.pdf` because those names were never persisted.
Bruno requests and a local environment template are available under
`bruno/company-rag`; the environment values and uploaded file path need local
setup. A resume question file is at `evals/questions/questions.json`.

When the user asks “what is next,” explain the next small slice and wait for
an implementation request. Write tests and run checks when requested. Commit
only when the user asks; do not push without a request. Explain changed
functions and their logic after coding.

### Milestones

| Step | Current state |
| --- | --- |
| A1–A2: shared services and policy indexing | Implemented; local indexing verified |
| A3: FastAPI health and PDF upload validation | Implemented |
| A4: local storage, accounts, JWT, ownership | Implemented; local checks recorded |
| A5a: Redis and BullMQ connection | Verified locally |
| A5b–A5c: enqueue and worker | Local flow user-reported; offline worker, queue and repeat-indexing tests pass |
| A6: owner-scoped job status and recovery | Offline route/recovery tests pass; live Redis diagnostic passes; production retention open |
| A7: uploaded PDF retrieval and end-to-end answer | Chat-scoped direct chunks implemented; user review and requested verification pending; generated answer intentionally omitted per user direction |
| B1: generic uploaded-document retrieval baseline | Deferred to to-do; confirm chat/file association and rerun the baseline |
| B2a: uploaded-document topic descriptions | Implemented and offline-tested; migration 0004 pending; live worker check open |
| LLM call ledger | Implemented and offline-tested; migration 0005 pending; live usage capture open |
| B2: query rewriting | Slices 1–4 implemented (opt-in) and offline-tested (17 tests); improvements logged in [improvements.md](improvements.md) |
| B3: step-back question | Implemented (opt-in, `json_schema`), 7 offline tests pass, Ruff clean; user reports live run works |
| B4: subquestions | Implemented (opt-in, `json_schema` + bounded `topic_hints`), 6 offline tests pass, Ruff clean; user reports live multi-part run works |
| B5: HyDE | Implemented (opt-in, `json_schema` + bounded `topic_hints`), 6 offline tests pass, Ruff clean; live `compare-hyde` 6/6 succeeded |
| B6–B7: multi-search, RRF, answer integration, and Qwen3-Rerank | Direct `/retrieve` and `/answer` now rerank by default; fallback preserves previous order; live provider behavior is unverified |
| Codebase improvement plan (slices 1–6) | Committed (`2f3936d`–`24dcc3f`); 450 offline tests and Ruff pass; live `compare-rag` against Qwen pending approval |
| Flow 3: chat memory (PostgreSQL STM + Mem0 LTM) | Planned (Steps 14–17 in `task.md`); not started yet |

### Other open work

- Live ToolMessage answer check and broader policy evaluation.
- Uploaded-document authorization in retrieval and retention/cleanup policy.
- Google sign-in, employee SQL migration and judge retries are future
  work; see [task.md](../task.md) for the agreed implementation sequence.

Historical verification and earlier decisions are in the [progress archive](reference/progress-history.md).

### Documentation and code audit — committed

The root README and docs home now point to setup, one current upload diagram,
this short tracker and architecture. Past session logs moved to
[progress history](reference/progress-history.md). Removed the obsolete
file-map, the storage-only upload flow, and the pre-implementation FastAPI/queue
plan; `docs/upload.md` now describes the running upload, worker and status path.
The long component and reference guides remain available for focused reading.

The production modules inspected are used by the CLI, API, worker, tests, or
explicit public interfaces. No production code was removed without evidence it
was unused. This cleanup changes documentation only. All 127 local Markdown links and diff whitespace were checked; application tests and Ruff were not run because the
user had not requested verification for that documentation task. Committed as
`a170d00`; no push.

### BullMQ closeout and B1 preparation

The user asked to move promptly from BullMQ to query rewriting, HyDE and related
retrieval work. The queue, worker and owner-scoped status API already exist;
their error and retention behavior is documented in the queue guide. Completed
and failed jobs, and uploaded PDF files, currently remain until manual cleanup.
This is an explicit current behavior, not production retention acceptance.

Added `company-rag baseline` for B1. It runs five fixed supported questions
through the existing validation/classifier/embedding/Qdrant path and emits JSON
with query ID, question, elapsed time, chunk ID, source, page and score. It
records collection and embedding model ID but no chunk text, prompts or keys.
The fixed questions match the historical B01–B05 policy set. The command has
not been executed; live classifier calls and Qdrant access are required. No
tests or Ruff checks were run because the user has not asked for verification.
No commit was made. A6 and A7 acceptance remain open while B1 takes priority.

### BullMQ priority restored

The user clarified that BullMQ must be finished before any query work. The B1
baseline files and CLI command remain as written but are parked; do not run or
extend them yet. The recovery endpoint now reads the existing job after checking
upload ownership. It returns the existing ID for waiting/running work, returns
409 for completed/failed jobs, and submits only when the job is absent. Invalid
stored payloads or queue failures return safe 503. This prevents the recovery
route from claiming a failed job was newly submitted. Completed/failed jobs and
PDFs remain stored indefinitely pending an explicit lifecycle policy.

This change was initially unverified. The later verification below supersedes
that status. No commit or push was made.

### BullMQ verification after recovery change

The user authorized verification. Added tests for the recovery route's absent,
waiting, active, completed, failed and unknown job states; other-owner denial
before queue access; and safe 503 on Redis errors while preserving the PDF.
Added worker success/failure checks and repeated uploaded-PDF indexing against
isolated local Qdrant storage. The repeated run kept the same chunk IDs and
point count. No live provider calls were made by these tests.

`uv sync` passed, 362 offline tests passed, Ruff lint passed, and
`git diff --check` passed. Full formatting still flags only the untouched
weather learning exercise. Live `company-rag queue-check` successfully added,
read and removed a diagnostic Redis job. Docker services were observed running.
The user previously reported that upload → worker → status works locally and
that a failure occurred during their manual check; the exact failure response
was not recorded. Local BullMQ implementation and offline verification are
ready for review. Production job/PDF retention and cleanup remain open. B1
baseline code remains parked; no query command was run. No commit or push.

### BullMQ reader guide

Rewrote the queue guide as a practical walkthrough of one upload, the functions
involved, status responses, recovery, duplicate handling, retention and local
setup. It replaces the old milestone-oriented notes in that guide. Documentation
only; no runtime code changed and no commit was made.
