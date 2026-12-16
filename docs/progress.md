# Project progress tracker

> Single local source of current task status. Reviewed 2026-12-16.

[Wiki home](README.md) · [Architecture](architecture.md) · [Notion tracker](https://app.notion.com/p/434afd1cf09b81edb06dec25318a95ac)

## Current checkpoint

Policy RAG and protected fictional leave-record tools are implemented. The
ToolMessage conversational flow passes offline tests; live verification is still
pending. The user now prioritizes a layered FastAPI upload backend with BullMQ.
Only package boundaries and the architecture design exist for that backend.

## Completed and evidenced work

| Area | Status | Evidence / practical limit |
| --- | --- | --- |
| Python foundation | Complete | Python 3.12, uv, src layout, lockfile, settings, Ruff and pytest |
| Provider configuration | Implemented | Gemini and Alibaba Qwen; explicit model IDs; selected provider credentials |
| Fictional local dataset | Prepared locally | Five policy PDFs, two forms, 50 employees and 30 questions; contents ignored by Git |
| PDF loading/chunking/embedding | Implemented | pypdf, 250/40 character splitter settings, local normalized embeddings |
| Multi-PDF indexing | Verified live | All five policy PDFs; 33 points on two unchanged-input runs |
| Vector inspection | Verified live | 384 dimensions, finite values, norm 1.0 and payload metadata |
| Retrieval | Verified examples | Correct top match for four questions; all three matches are not always relevant |
| Policy input checks | Implemented | Strict schema/length and separate classifier before Qdrant; mocked rejection/error tests |
| Policy answer/citations | Implemented + manual regression | Five grounded cases and one abstention passed after prompt change; earlier failures retained |
| Backend leave permissions | Implemented and tested | Own record allowed, cross-employee denied, HR reader allowed; not authentication |
| Demo session / CSV balance reader | Implemented | Stored ID/role, permission before balance read, minimal typed result |
| Own-balance tool | Implemented and tested | Empty arguments, per-user closure, no model identity overrides |
| Tool preview / direct execution | Verified live | E002 selected the tool; execution returned 24 annual and 1 sick day in the observed fixture |
| Conversational ToolMessage round trip | Implemented offline | Two model requests, matching ID/history, output fact/sentence checks; live output pending |
| Model-call logging | Implemented; logs verified live | Start/return/error, duration, safe metadata; terminal colors checked offline |
| Layered backend folders | Scaffold only | controllers/models/services/repositories/ingestion/integrations/workers/core exist; runtime code not migrated |
| Wiki and tracking | Documentation update | Topic wiki, short handoff and this tracker; Notion reconciliation is reported separately |

No completion percentage is used: implementation, test coverage and acceptance
are different measures. The full 30-question evaluation has not run. Notion's
original phase numbers remain useful for traceability, not an instruction to
claim later phases are complete because helper functions exist.

## Next tasks — current priority order

- [ ] **A1: Migrate existing modules into the layered layout.** Move schemas to
  models, PDF components to ingestion, persistence to repositories and workflows
  to services. Update imports/CLI/tests. Acceptance: existing CLI behavior and
  model-call counts still pass; no broken imports or duplicated implementations.
- [ ] **A2: Extract reusable single-document ingestion.** Take a server-resolved
  document ID/path rather than scanning every policy PDF. Reuse loading, chunking,
  embedding and deterministic upserts. Acceptance: two files retain separate
  source/page IDs, empty PDFs fail clearly, repeat unchanged ingestion is stable.
- [ ] **A3: Add FastAPI application/controllers.** Health, bounded PDF upload and
  typed responses; configure app lifecycle. Check official APIs/package resolution
  before adding fastapi, uvicorn and multipart support.
- [ ] **A4: Add document repository and access boundary.** Server-generated paths,
  persistent file storage, upload/job ownership and explicit local-auth boundary.
  No demo role/ID selection as public authentication. Acceptance: traversal,
  invalid/oversized/empty PDFs and unauthorized access are rejected.
- [ ] **A5: Add Python BullMQ + local Redis worker.** Use Compose and shared file
  storage; preserve existing Qdrant data. Queue document IDs, not bytes or caller
  paths. Return HTTP 202 only after enqueue succeeds; handle enqueue failure.
- [ ] **A6: Add authorized job status.** GET /jobs/{id}; safe completed/failed/
  missing states and ownership checks. Acceptance includes duplicate delivery,
  worker failure, cleanup/retention and API/worker storage visibility.
- [ ] **A7: End-to-end upload acceptance.** Upload → enqueue → worker → load →
  chunk → embed → Qdrant → completed status → relevant retrieval, plus regression
  tests. Mock external calls in unit tests; record actual integration evidence.

FastAPI and BullMQ are authorized next scope; they are not installed or running
in this repo. Do not add an unrelated query queue, UI, autonomous agents or cloud
deployment as part of upload ingestion.

## Open acceptance and deferred work

- [ ] User live check of `uv run python -m company_rag.tool_answer --demo-user E002`.
- [ ] Broader policy baseline with run/model metadata and the applicable evaluation set.
- [ ] Three-relevant-chunk acceptance, collection/model compatibility and stale-chunk policy.
- [ ] Integrate scope/injection screening with the combined record/policy flow.
- [ ] Real token/session authentication and full independent document authorization.
- [ ] General sensitive-data checks and semantic faithfulness evaluation.
- [ ] PostgreSQL/SQLAlchemy and read-only employee/form tools beyond the CSV demo.
- [ ] Step-back, rewriting, decomposition, HyDE/RRF and reranking with measured comparisons.
- [ ] Separate judge and LangGraph feedback retries: at most three after the initial attempt.
- [ ] Full 30-question evaluation, tracing and API production acceptance.

## Verification record

Most recent application verification: **270 offline tests passed**; uv sync and
Ruff lint passed. Full formatting fails only on the paused weather exercise at
scripts/tool_calling_exercise.py; application source/test formatting passes.
No live LLM calls were made by the assistant during documentation work. The
weather exercise remains unchanged. New doc links and navigation are checked
separately. This documentation update reran the suite: 270 passed in 1.32s,
sync and lint passed, and all 131 local Markdown link targets across 27 documents
resolved. Full formatting still flags only the unchanged weather exercise.
Do not treat an expected example as a live test result.

## Where tracking lives

- This file: authoritative local completion status and next-task order.
- Notion: external milestone/acceptance mirror; retain original phase history.
- Notion was reconciled on 2026-12-16: current checkpoint, phase evidence and
  the A1–A7 API/BullMQ priority queue are saved; mentor-reference notes preserved.
- baseline-results.md and learning-notes.md: observed evidence, not a second roadmap.
- project-handoff.md: short resume pointer; historical sessions are archived.
