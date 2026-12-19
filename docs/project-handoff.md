# Resume this project

Paused at user request on 2026-12-19. Read [progress.md](progress.md), the sole
roadmap, then [task.md](../task.md) and [architecture.md](architecture.md). Inspect
Git status before editing and preserve unrelated work.

## Current code

A5a was verified previously. A5b upload enqueue/recovery and A5c worker code are
written but unverified. POST /upload-document stores the authenticated upload
and owner, enqueues its UUID and returns 202 with document/job IDs. Queue errors
return 503 with the saved document ID. Owner-only POST /documents/{id}/enqueue
recovers submission using index-{document_id}; retained jobs prevent duplicates.
It does not restart completed/failed processing jobs.

The worker entry point is `uv run company-rag worker`. It runs one job at a time,
uses process_document() and index_uploaded_pdf(), and waits for active indexing
on SIGINT/SIGTERM. It has not been started during this session. API and worker
need the same upload directory.

The indexing file is now services/pdf_indexing_service.py. Its public names are
PdfIndexingService, PdfIndexingResult, index_policy_pdf, index_uploaded_pdf and
open_pdf_indexer. Upload vectors go into uploaded_documents. Existing policy
search uses company_policies. Upload retrieval with ownership is still pending.

## Resume agreement

Explain and implement one small slice at a time. The user wants “what is next”
to trigger implementation after a short explanation. They want plain names and
function-by-function teaching. Tests remain deferred until the task is complete.
This pause authorizes task/handoff updates and commits grouped by purpose, with
no push. Future commits still require authorization.

Next implementation checkpoint is A6 job status, starting with its schemas and
ownership checks. Keep A5b/A5c acceptance open. Latest full test result was 336
passing at the early producer slice, before the subsequent changes. The producer
test has stale ID/options expectations. Do not claim the current code passes.
Worker lifecycle, queue recovery and full upload integration still need tests
and live verification when testing resumes. The known weather formatting failure
remains untouched. No live model calls were made.

Documentation was updated for this pause; older guides may still use the old
ingestion names or describe uploads as storage-only. Notion was not mirrored.
See progress.md for all outstanding acceptance and deferred work.
