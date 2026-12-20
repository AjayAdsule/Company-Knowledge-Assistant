# Project progress

This is the single current status page. [Project setup](../README.md) · [Upload flow](upload.md) · [Architecture](architecture.md) · [Detailed task plan](../task.md) · [Past session notes](reference/progress-history.md)

## Where we are

The policy RAG and protected fictional employee tools are implemented. The
FastAPI upload API saves an authenticated user’s PDF, submits its document ID
to BullMQ/Redis, and a separate worker indexes it into Qdrant. The owner can
check `GET /jobs/{job_id}`. The user reports that the local upload/worker/status
flow works. This report does not include job IDs, worker failure evidence, or a
Qdrant retrieval result.

**Latest offline check:** 351 tests passed. Ruff lint and formatting pass for
new/changed application and test files. Repository-wide lint still finds three
older long lines in `controllers/upload_document.py`,
`services/pdf_indexing_service.py`, and `tests/test_indexing.py`. Full formatting
also flags `services/document_service.py` and the paused weather exercise.
The weather exercise is intentionally untouched.

## Next checkpoint

Discuss and verify the remaining A6 failure and retention cases: missing/failed
jobs, duplicate delivery, what stays in Redis, and when uploaded files are
cleaned up. The user reported a failed job during a local check; its exact HTTP
response and recovery behavior were not recorded. Do not mark these cases as
accepted without evidence. Then begin A7: upload → completed job → Qdrant
vectors → owner-authorized retrieval from that PDF → supported answer.

When the user asks “what is next,” explain the next small slice and wait for
an implementation request. Write tests and run checks when requested. Commit
only when the user asks; do not push without a request. Explain changed
functions and their logic after coding.

## Milestones

| Step | Current state |
| --- | --- |
| A1–A2: shared services and policy indexing | Implemented; local indexing verified |
| A3: FastAPI health and PDF upload validation | Implemented |
| A4: local storage, accounts, JWT, ownership | Implemented; local checks recorded |
| A5a: Redis and BullMQ connection | Verified locally |
| A5b–A5c: enqueue and worker | Code and offline tests pass; failure/duplicate acceptance open |
| A6: owner-scoped job status | Code and offline tests pass; user reports local flow works; remaining acceptance open |
| A7: uploaded PDF retrieval and end-to-end answer | Not implemented |
| B1–B7: advanced retrieval strategies | Planned, after A7 |

## Other open work

- Live ToolMessage answer check and broader policy evaluation.
- Uploaded-document authorization in retrieval and retention/cleanup policy.
- Google sign-in, employee SQL migration, reranking and judge retries are future
  work; see [task.md](../task.md) for the agreed implementation sequence.

Historical verification and earlier decisions are in the [progress archive](reference/progress-history.md).

## Documentation and code audit (uncommitted)

The root README and docs home now point to setup, one current upload diagram,
this short tracker and architecture. Past session logs moved to
[progress history](reference/progress-history.md). Removed the obsolete
file-map, the storage-only upload flow, and the pre-implementation FastAPI/queue
plan; `docs/upload.md` now describes the running upload, worker and status path.
The long component and reference guides remain available for focused reading.

The production modules inspected are used by the CLI, API, worker, tests, or
explicit public interfaces. No production code was removed without evidence it
was unused. This cleanup changes documentation only. All 127 local Markdown links and diff whitespace were checked; application tests and Ruff were not run because the
user has not requested verification for this documentation task. No commit.
