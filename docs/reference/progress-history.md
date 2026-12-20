# Progress history (archived)

Historical session notes below preserve earlier evidence. For current status and next work, see [progress.md](../progress.md).

# Project progress tracker

> Single local source of current task status. Reviewed 2026-12-20.

[Wiki home](../README.md) · [Architecture](../architecture.md) · [Notion tracker](https://app.notion.com/p/434afd1cf09b81edb06dec25318a95ac)

## Current checkpoint

Policy RAG and protected fictional leave-record tools are implemented. The
ToolMessage conversational flow passes offline tests; live verification is still
pending. The user now prioritizes a layered FastAPI upload backend with BullMQ.
A1–A2, A3a–A3b, and A4 storage/authentication slices are implemented.
The user explicitly authorized PostgreSQL accounts, registration/login and JWT
verification, superseding the earlier SQL deferral for this account scope only.
Docker PostgreSQL and the auth/document-owner flow are verified locally.
A5a is verified. A5b upload enqueue/recovery and A5c worker code are written;
their failure and retry acceptance remains open. The A6 job-status route has
offline tests and the user reports the local flow works. Next: review remaining
A6 failure/retention acceptance before A7 end-to-end retrieval. Google sign-in
is a future requirement.

Documentation is organized into application flows, component guides and
reference evidence. This file remains the only active roadmap.

## Learning and implementation agreement

Implement one small, reviewable checkpoint per session/request, not the entire
pipeline in one section. First explain the concept, the problem it solves, where
it fits, its inputs/outputs and one concrete example. Then implement that slice,
explain the result before proceeding to the next
checkpoint with the user. Do not automatically implement all A/B tasks at once.
When asked “what is next,” explain the next slice, what it solves and why it is
needed, then wait for the user to request implementation. Write test cases and
run verification when the user requests them. Commit only on an explicit request.
Update this tracker at agreed documentation checkpoints. Preserve the paused
learning exercise. No push is authorized.

The immediate destination is **PDF upload → durable storage → BullMQ/Redis →
separate worker → load/chunk/embed → Qdrant → job status**.

See [single-document ingestion](../components/indexing.md) for the completed prerequisite.
Resume with A6 job-status contracts and ownership design. Keep A5b/A5c acceptance
open until verification provides the required evidence. See the latest session record below.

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
| Layered backend migration | A1 complete | Shared models, ingestion, repositories and services with a unified CLI |
| Single-policy ingestion | A2 verified locally | One PDF produced 8 points twice, all five produced 33 in isolated Qdrant |
| Wiki and tracking | Documentation update | Topic wiki, short handoff and this tracker; Notion reconciliation is reported separately |

No completion percentage is used: implementation, test coverage and acceptance
are different measures. The full 30-question evaluation has not run. Notion's
original phase numbers remain useful for traceability, not an instruction to
claim later phases are complete because helper functions exist.

## Next tasks — current priority order

- [x] **A1a: Explain upload layers and move existing Pydantic contracts.** Canonical
  classes live in schemas/user.py, query.py, answers.py, guardrails.py, leave.py
  and tools.py. Use direct model imports. Configuration is in core/config.py. See [models wiki](../components/models.md).
- [x] **A1b** Move the loader, chunker and embedding factory into ingestion/.
- [x] **A1c** Extract policy file, Qdrant and employee CSV repositories.
- [x] **A1d** Share ingestion, retrieval, policy and leave services across callers.
- [x] **A1** Verify CLI compatibility, guard ordering and model-call counts.
- [x] **A2** Process one local policy by its data-relative document ID. Verify
  separate sources, page metadata, invalid files and unchanged repeat indexing.
- [x] **Pre-API cleanup** Remove legacy wrappers and consolidate CLI commands,
  guardrails, model integrations and exercises. See the [command guide](../../README.md).
- [x] **A3a** App factory and GET /health verified with FastAPI TestClient.
- [x] **A3b** `/upload-document` validates multipart type, size and readable PDF text with typed response. Full suite passed 301 tests.
- [x] **A4 storage slice** Saves valid uploads under server-generated UUIDs in `data/uploads/` and returns the document ID. Authentication and ownership are now implemented in A4.
- [ ] **A3: Add FastAPI application/controllers.** Health, bounded PDF upload and
  typed responses; configure app lifecycle. Check official APIs/package resolution
  before adding fastapi, uvicorn and multipart support.
  Learn separately: **A3a** app factory + GET /health; **A3b** upload contracts
  and bounded multipart validation, completed with A4 storage/access checks.
  Do not claim a document is queued/indexed before those stages are connected.
- [x] **A4: Add document repository and access boundary.** Server-generated paths,
  persistent file storage, upload ownership and authenticated local login. Job ownership is deferred to A6.
  No demo role/ID selection as public authentication. Acceptance: traversal,
  invalid/oversized/empty PDFs and unauthorized access are rejected.
- [x] **A5a: Redis/Compose and BullMQ connection lifecycle.** Live diagnostic job read back in waiting state and removed; no worker yet.
- [ ] **A5: Add Python BullMQ + local Redis worker.** Use Compose and shared file
  storage; preserve existing Qdrant data. Queue document IDs, not bytes or caller
  paths. Return HTTP 202 only after enqueue succeeds; handle enqueue failure.
  Learn separately: **A5a** local Redis/Compose and connection lifecycle;
  **A5b** producer + upload enqueue handoff; **A5c** separate worker calling the
  A2 service. Explain each boundary and verify it before adding the next.
- [ ] **A6: Add authorized job status.** GET /jobs/{id}; safe completed/failed/
  missing states and ownership checks. Acceptance includes duplicate delivery,
  worker failure, cleanup/retention and API/worker storage visibility.
- [ ] **A7: End-to-end upload acceptance.** Upload → enqueue → worker → load →
  chunk → embed → Qdrant → completed status → relevant retrieval, plus regression
  tests. Mock external calls in unit tests; record actual integration evidence.

FastAPI, Uvicorn, SQLAlchemy, psycopg, Alembic, pwdlib/Argon2 and PyJWT are installed. BullMQ is installed and producer/worker code is written; acceptance remains open. Do not add an unrelated query queue, UI, autonomous agents or cloud
deployment as part of upload ingestion.

## After A7 — advanced retrieval, one strategy at a time

Reference: [mentor repository](https://github.com/piyushgarg-dev/advance-rag-pipeline/tree/3b8528262f3cb21087c626bbe6b119b7e101dcf0).
Static review found that `retrieveChunks()` defines the advanced strategies,
but the running worker calls single-query `answerQuery()` instead. Our acceptance
must verify the selected strategy is connected to the actual answer workflow.

- [ ] **B1: Record the original-query baseline.** Use a fixed supported policy
  question set and source/page evidence; record retrieval quality and timing.
- [ ] **B2: Query rewriting only.** Explain clearer wording versus changed
  intent; add ChatPromptTemplate + Pydantic output, bounded validation and safe
  fallback. Compare original versus rewritten retrieval before continuing.
- [ ] **B3: Step-back only.** Add one broader question; compare its real retrieved
  evidence with the original. Broader context must not replace specific rules.
- [ ] **B4: Decomposition only.** Generate bounded, distinct subquestions for a
  multi-part question; retrieve each and preserve chunk IDs/source/page metadata.
- [ ] **B5: HyDE only.** Generate and embed a hypothetical passage to search
  existing document vectors. Never store/cite it as policy evidence or feed it
  to the answer as an established fact. Compare with baseline retrieval.
- [ ] **B6: Combine searches with RRF.** Explicitly include original-query
  retrieval, deduplicate by stable chunk ID and sum `1 / (rrf_k + rank)` using
  one-based ranks. Bound variants/searches/results; preserve provenance and
  matched labels. Test ranking arithmetic, duplicates, empty lists and limits.
- [ ] **B7: Connect and evaluate advanced answers.** Original question + selected
  real chunks → existing structured answer/citation/output checks. Verify the
  real service/CLI path, compare quality, latency and model usage, and document
  observed limits before changing the default retrieval strategy.

These are planned steps, not implementation evidence. Reuse configured
Gemini/Qwen and existing compatible document/query embeddings. Do not copy the
mentor's OpenAI dependencies or chunk settings by default. RRF combines ranks;
CrossEncoder reranking, judge/LangGraph retries, SQL, UI and query queues remain
outside these steps. Unit tests mock external APIs; live checks are separate.

## Open acceptance and deferred work

- [ ] User live check of `uv run company-rag leave --demo-user E002`.
- [ ] Broader policy baseline with run/model metadata and the applicable evaluation set.
- [ ] Three-relevant-chunk acceptance, collection/model compatibility and stale-chunk policy.
- [ ] Integrate scope/injection screening with the combined record/policy flow.
- [x] Local HTTP account authentication and owner-scoped upload metadata.
- [ ] Extend ownership to future job routes and any uploaded-document retrieval; Google sign-in.
- [ ] General sensitive-data checks and semantic faithfulness evaluation.
- [ ] PostgreSQL/SQLAlchemy and read-only employee/form tools beyond the CSV demo.
- [ ] Advanced retrieval acceptance: B1–B7 above; separate reranking remains deferred.
- [ ] Separate judge and LangGraph feedback retries: at most three after the initial attempt.
- [ ] Full 30-question evaluation, tracing and API production acceptance.

## Verification record

Most recent application verification: **270 offline tests passed**; uv sync and
Ruff lint passed. Full formatting fails only on the paused weather exercise at
scripts/learning/tool_calling_exercise.py; application source/test formatting passes.
No live LLM calls were made by the assistant during documentation work. The
weather exercise remains unchanged. New doc links and navigation are checked
separately. The 2026-12-16 documentation update reran the suite: 270 passed in 1.32s,
sync and lint passed, and all 131 local Markdown link targets across 27 documents
resolved. Full formatting still flags only the unchanged weather exercise.
Do not treat an expected example as a live test result.
The 2026-12-17 update changes the learning plan and handoff only; no new runtime
feature or live integration acceptance is claimed. Checks for this edit: uv sync
passed, 270 offline tests passed in 1.31s, Ruff lint and `git diff --check` passed.
Full formatting still fails only on the unchanged paused weather exercise.
Initial uv commands could not write the external cache; approved reruns passed
except for that known formatting failure. No live model calls were made.

## Where tracking lives

- This file: authoritative local completion status and next-task order.
- Notion: external milestone/acceptance mirror; retain original phase history.
- Notion was reconciled on 2026-12-16: current checkpoint, phase evidence and
  the A1–A7 API/BullMQ priority queue are saved; mentor-reference notes preserved.
- The 2026-12-17 learning pace and A/B milestones were mirrored in Notion;
  all newly planned implementation/acceptance steps remain unchecked.
- baseline-results.md and learning-notes.md: observed evidence, not a second roadmap.
- Session startup: read this file and task.md; AGENTS.md contains project rules.

## A1a verification — 2026-12-17

Moved eight existing Pydantic contracts into six models modules, preserving
validation and schema names. Application imports use canonical locations; old
public paths re-export the same classes. No settings/workflows were moved.
uv sync passed; all 278 offline tests passed (including eight import-identity
checks); lint and source/test formatting passed. Full formatting still flags only
the untouched weather exercise. No dependencies, live model calls or commits.

## A1b–A2 verification — 2026-12-17

The first migration run exposed a stale mock in the prompt test. The unintended
classifier connection failed. Corrected the target and added a suite-wide socket
block. The final suite passed 290 offline tests. Sync, Ruff lint and source/test
formatting passed. Full formatting still flags the paused weather exercise.

Real policy PDFs and the cached embedding model were checked against isolated
in-memory Qdrant. Leave produced 8 points twice. The full set produced 33.
The Docker collection was not modified. Upload IDs, ownership and the worker
remain future work. The Notion mirror was unavailable for this checkpoint.


## Pre-API cleanup verification

The ten CLI commands share `company_rag/cli.py`. Canonical packages now hold
the implementation. Nine obsolete compatibility tests were replaced by 16 CLI
checks. The offline suite passed 297 tests. The weather exercise moved to
`scripts/learning/` with updated imports and its original formatting.
At the cleanup checkpoint the next task was A3a. No live provider, HTTP or queue acceptance is claimed.


## A4 PostgreSQL authentication verification — 2026-12-17

User authorized Docker PostgreSQL, registration/login and JWT now; employee SQL
migration remains deferred. Added explicit Alembic migration 0001, account and
upload-owner tables, normalized unique emails, Argon2 hashes, bounded HS256 access
JWTs with issuer/audience/expiry/purpose validation and active-user lookup.
POST /auth/register, POST /auth/login, GET /auth/me; authenticated uploads return
201 (stored), and GET /documents/{id} checks ownership. Ownership-write failures
roll back and remove the new file. Request errors omit secret inputs; SQL failures
return safe 503. See [authentication guide](../components/authentication.md).

309 offline tests passed; uv sync and Ruff lint passed. Full formatting flags only
the untouched weather exercise. Live Docker PostgreSQL migration and API checks
passed: registration, duplicate account, correct/incorrect login, JWT /me, a real
generated text PDF upload, owner metadata access and other/anonymous denial.
Temporary verification accounts and PDF were cleaned up; PostgreSQL remains running.
Existing Qdrant data was preserved. Generated local secrets remain in ignored .env.
No live LLM calls, commits or pushes. Google login, refresh/revocation, email
verification, password recovery, throttling and production acceptance remain open.
Filesystem/database crash reconciliation and retention remain A6 work.


## Self-contained database provisioning — 2026-12-17

Replaced docker-compose.auth.yml with compose.yaml defining PostgreSQL and Qdrant.
Fresh clones create project-owned persistent volumes. An ignored local
compose.override.yaml reuses this machine's existing external Qdrant volume; the
old container remains stopped and preserved. Both project containers run locally.
Qdrant read-only verification found all three existing collections and 33 points
in company_policies. Default Compose configuration without the override and local
merged configuration both validate. See [database setup](../components/local-databases.md).
uv sync, 309 offline tests, Ruff lint and diff whitespace checks passed; full
formatting flags only the unchanged weather exercise. No live LLM calls or commits.
A5a Redis remains next; this provisioning change does not implement queues.


## Schema/model separation — 2026-12-17

User selected schemas/ for Pydantic contracts. Moved all eight contract modules
there and updated application/test imports and active docs. models/database.py
retains SQLAlchemy Base, Account and UploadedDocument; migrations are unchanged.
Configuration remains in core/config.py. No schema/database behavior changes.

Verification: uv sync and lint passed; 309 offline tests passed. Full formatting
still flags only the untouched paused weather exercise. No live APIs, database
migrations, commits or pushes were needed for this import-only refactor.


## A5a verification — 2026-12-17

Added Redis 7 with dedicated persistent volume, localhost binding, health check,
AOF and noeviction. Installed official BullMQ 3.7.1 (Redis client 8.1.0 transitively).
Added configurable async producer connection and company-rag queue-check. Live
Redis check read back a waiting diagnostic job, removed it, and closed cleanly.
315 offline tests passed; sync and lint passed. Formatting flags only the unchanged
weather exercise. PostgreSQL/Qdrant volumes preserved. Next is A5b; uploads remain
storage-only, with no worker or queue acceptance claimed.
See [queue guide](../components/ingestion-queue.md).


## Pause / resume — 2026-12-17

User requested a break and separate commits for the completed work. A5a is
complete; resume at A5b: save authenticated upload, enqueue its internal document
ID, return document/job IDs with 202 only after successful enqueue, and handle
enqueue failure. A5b is explained, not implemented. Worker follows in A5c.
Password minimum is 8 characters; maximum remains 128. Latest checks: 315 offline
tests, sync and lint pass; known weather formatting failure remains unchanged.

## A5b payload schema slice — 2026-12-19

Added IngestionJobPayload in schemas/job.py with a required UUID document_id
and forbidden extra fields. JSON-mode serialization produces a string ID for
BullMQ. Validation checks the ID format only; storage lookup and ownership
remain separate responsibilities. No producer, upload enqueue or worker is wired
yet. Next slice is the producer function returning a job ID.

Verification: uv sync and Ruff lint passed; 326 offline tests passed, including
11 payload checks for JSON round trip, missing/invalid IDs and extra fields.
Full formatting fails only on the unchanged paused weather exercise. No live
services or model calls were needed. A5b acceptance remains open. This small
schema slice has not been mirrored to Notion.


## Pause / resume — 2026-12-19

A5b and A5c code is written, with acceptance still unchecked. The upload route
returns 202 after enqueue confirmation. A timeout or queue error returns safe 503
with the saved document ID and retains file/ownership. Owner-only
POST /documents/{document_id}/enqueue recovers submission with job ID
index-{document_id}. Jobs are retained on completion/failure to prevent duplicate
submission while they exist. Recovery returns submitted and does not restart a
failed worker job. Removing a job removes this deduplication protection.

The worker command is uv run company-rag worker. It validates payloads and uses
asyncio.to_thread for PDF indexing, concurrency 1, one processing attempt, one
allowed stalled-job recovery, and graceful SIGINT/SIGTERM shutdown. The API and
worker must share local upload storage. No worker startup or live indexing was
performed. Shutdown has no forced deadline. Retention cleanup remains open.

Renamed ingestion_service.py to pdf_indexing_service.py and clarified its names
(PdfIndexingService, PdfIndexingResult, index_policy_pdf, index_uploaded_pdf,
open_pdf_indexer). Shared PDF processing writes uploads to uploaded_documents;
existing policy search remains confined to company_policies. Owner-authorized
upload retrieval is still required for A7. Each standalone indexing call creates
a fresh service and loads its embedding model when needed.

Latest executed checks were at the early producer slice: 336 offline tests passed,
sync and lint passed. Full formatting flagged only the unchanged weather exercise.
Those results predate upload wiring, deterministic IDs, recovery, worker and naming
changes. No new tests/check suites were run after the user deferred testing.
The producer test still expects job ID 42 and old options, so it must be updated
before verification. Upload/recovery/worker behavior needs additional coverage.
Do not report the current tree as passing.

Next implementation is A6, beginning with job-status schemas and ownership checks.
Later verification must cover queue recovery/concurrency, invalid jobs, worker
shutdown, repeat indexing, collection separation and the full upload flow. Keep
A5 and A7 incomplete until evidence exists. Notion has not been updated for this
session. Older evidence sections and some guides retain historical names/status.

## Session workflow and verification — 2026-12-20

Rewrote AGENTS.md with session startup, the installed stack, layer boundaries,
coding standards and the completion workflow. At that checkpoint, agent.md and
project-handoff.md were pointers; the subsequent simplification below removes
them. New sessions read this tracker and task.md.
The user authorizes local commits grouped by task/purpose at completion, after
documentation updates and checks. No push is authorized. Earlier test deferral
and handoff-maintenance instructions above are historical and superseded.

Checks on the existing application during this documentation task:

- `uv sync`: passed.
- `uv run pytest`: **334 passed, 2 failed**. The upload-owner test still expects
  201 and receives 503 with its current queue setup; the producer test supplies
  job ID `42`, conflicting with deterministic `index-{document_id}` validation.
- `uv run ruff check .`: failed with three E501 long lines in
  controllers/upload_document.py, services/pdf_indexing_service.py and
  tests/test_indexing.py.
- `uv run ruff format --check .`: failed for those three files plus
  services/document_service.py and the paused scripts/learning/tool_calling_exercise.py.
- `git diff --check`: passed. No application code or tests changed in this task.

A5b/A5c acceptance remains open; this run does not verify live queue/worker
behavior. Next implementation checkpoint remains A6 job-status schemas and
ownership, with the above test setup/expectation failures and formatting issues
recorded for the next application slice. Preserve the paused weather exercise.
No live model or integration checks were performed. No milestone acceptance
changed and no Notion update was made for this local workflow revision.

## Simplified project instructions — 2026-12-20

Reduced AGENTS.md to project overview, stack, coding standards, context management
and task completion rules. Removed duplicate agent.md and docs/project-handoff.md;
updated README and flow-guide links to this tracker. Fixed one stale indexing
service link found by validation. Task.md now follows the relevant-checks workflow.

Verification: all 61 local Markdown links in the five edited Markdown files
resolved after correcting that stale link; git diff --check passed. Documentation
only: application tests were not rerun. The earlier 334 passing / 2 failing test
result and lint/format failures remain the latest application evidence. A6 remains
next, and A5b/A5c acceptance stays open. No Notion milestone changes or push.

## Learning pace correction — 2026-12-20

The user clarified the workflow: first explain the next task, the problem it
solves, why it matters, its place in the flow and an example. Wait for an explicit
implementation request before coding. Write test cases and run checks when the
user asks. Commit only when explicitly requested. AGENTS.md and task.md reflect
this. Earlier statements authorizing automatic implementation, testing and
commits are superseded. A6 remains the next task; no A6 code was retained from
the interrupted attempt. No commit was created in that attempt.

## A6 first code slice — job contract and ownership

At the user's explicit request to start coding, added `JobStatusResponse` with
job ID, document ID and bounded public states. Added `authorize_job` to derive
the document UUID from a canonical `index-{document UUID}` job ID and check its
database ownership before a future BullMQ read. Invalid IDs and other owners
receive the same safe not-found error. This does not change HTTP behavior yet;
GET /jobs/{id} and BullMQ state mapping are the next A6 slice.

No tests or Ruff checks were run, following the user's instruction to do so
when requested. A6 acceptance remains unverified. No commit was made.

## A6 job-status API code

Added `GET /jobs/{job_id}`. After authentication, the service checks upload
ownership in PostgreSQL before the repository reads the retained BullMQ job.
The route returns only job ID, document ID and waiting/running/completed/failed.
It maps BullMQ wait, waiting, delayed, prioritized and waiting-children to
waiting; active to running; completed/failed directly. Missing/expired jobs or
other owners return 404. Queue errors, invalid payloads and unknown states return
safe 503 without exposing worker errors or paths. The job payload's document ID
must match the owned document before a status is returned.

Implementation is written but unverified. Per the user's learning workflow,
no test cases or checks were run and no commit was made. Next: discuss and,
when requested, write tests for authorization, state mapping, missing jobs and
queue failures; then verify the route. A5b/A5c and A6 acceptance remain open.

## A6 automated status tests

At the user's request, added offline FastAPI tests for all eight BullMQ-to-public
state mappings, authentication, ownership-before-queue-read, missing jobs, queue
failures, invalid payloads and unknown states. The tests use an isolated SQLite
database and a mocked queue read; they do not call Redis or a live worker.
Added local manual steps to the queue guide for the user to verify upload,
worker processing and status in Swagger.

Verification: the 13 new tests pass. Full pytest: 347 passed, 2 failed in the
previously recorded upload-owner and producer tests. Ruff lint and formatting
pass for the five new/changed job-status files. Live local flow has not been
observed in this session, so A5b/A5c and A6 acceptance remain open. No commit.

## Pause after local status check — 2026-12-20

The user reports the local upload/worker/job-status flow is working. This is
user-reported live evidence; no specific job IDs, observed transitions, failure
case or Qdrant result were provided, so those details are not claimed here.
Added offline repository tests for present/missing jobs and queue closure.
Updated stale upload and producer tests to expect HTTP 202 and the deterministic
`index-{document_id}` job ID. These tests mock BullMQ and do not use live Redis.

Verification after the test updates: **351 offline tests passed**. Ruff lint and
formatting pass for all new/changed application and test files. Repository-wide
lint still reports three older long lines in upload_document.py,
pdf_indexing_service.py and test_indexing.py. Repository-wide formatting still
flags those files, document_service.py and the paused weather exercise.
`git diff --check` passed. No commit or push was made.

Resume by discussing the remaining A6 checks: failed/missing job behavior,
duplicate delivery, retention and file cleanup. Then proceed to A7 full upload
to Qdrant to retrieval acceptance when requested. A5b/A5c/A6 remain open for
those unverified cases; do not mark the whole flow complete from the report alone.
