# Architecture

[Docs home](README.md) · [Upload flow](upload.md) · [Current progress](progress.md)

## Main idea

FastAPI accepts requests. Services decide what work to do. Repositories read or
write stored data. Pydantic schemas define inputs and outputs. A separate worker
indexes PDFs so the upload request can return after queue submission.

| Code location | Responsibility |
| --- | --- |
| `src/company_rag/controllers/` | HTTP routes, authentication dependencies and responses |
| `src/company_rag/services/` | Upload, indexing, retrieval, policy and leave workflows |
| `src/company_rag/repositories/` | PDF files, PostgreSQL rows, BullMQ reads and Qdrant vectors |
| `src/company_rag/schemas/` | Pydantic API, queue and domain contracts |
| `src/company_rag/models/` | SQLAlchemy account and upload-owner tables |
| `src/company_rag/ingestion/` | PDF loading, text splitting and local embeddings |
| `src/company_rag/workers/` | Separate BullMQ indexing process |
| `src/company_rag/llm/`, `guardrails/` | Model prompts/tools and input/output checks |
| `src/company_rag/core/`, `integrations/` | Settings, security, logging and client setup |
| `src/company_rag/cli.py`, `main.py` | CLI and FastAPI entry points |

## Data paths

**Upload:** `POST /upload-document` → validate and save PDF → record owner in
PostgreSQL → enqueue document ID in Redis → return 202 → worker loads, chunks and
embeds PDF → write vectors to Qdrant `uploaded_documents` → owner polls
`GET /jobs/{job_id}`. See the [flow diagram](upload.md).

Uploaded-document indexing also selects bounded excerpts from across the
extracted PDF text and asks the configured model for a short topic description.
The description and its status are stored on the PostgreSQL upload row for
future chat-aware query rewriting; it is not answer evidence. A description
generation failure does not stop chunk indexing.

**Uploaded-document query rewriting (planned):** use a topic-independent system
prompt for every chat. At query time, load only `ready` descriptions belonging
to uploaded documents in the authenticated user's requested chat. PostgreSQL's
document row maps each description to its document, owner and chat; Qdrant keeps
the searchable text chunks. Put the descriptions in a small, explicit context
budget and tell the model they can clarify terminology but are not evidence and
must not introduce facts. If context is missing or over budget, omit descriptions
that do not fit; if rewriting fails or returns an invalid/empty query, search
with the original question. Search remains scoped to the same chat and owner,
and the original question—not the rewrite—is used to form the final answer from
real retrieved chunks. Compare original and rewritten retrieval before adopting
rewriting as the default.

**Policy question:** validate and classify question → embed question → search
Qdrant `company_policies` → generate a structured answer from real chunks →
check citations and output before display. Uploaded-document search is not
connected to this answer path yet.

**Protected employee tool:** authenticate or select a demo context as appropriate,
check backend authorization, read only permitted fictional data, preserve the
ToolMessage call and response, and validate the final answer. Demo identity
selection does not authenticate an HTTP user.

**LLM call ledger:** `invoke_model` is the shared boundary for model requests.
It records one `llm_calls` row with trigger source, stage/operation, prompt name
and version, available user/chat/document/job links, provider/model, token usage,
duration and success/failure. It does not store rendered prompts or responses.
Token fields stay null when the provider does not expose usage. Telemetry writes
are best effort and must not change the model call's result or failure behavior.

## Boundaries that matter

- The queue contains internal document IDs, not PDF bytes or caller paths.
- The API and worker need access to the same durable upload files.
- The job-status service checks document ownership before reading BullMQ.
- HTTP 202 means queued, not indexed. Failed jobs remain visible while retained.
- Policy and uploaded-document vectors are in different Qdrant collections.
- Topic descriptions are PostgreSQL metadata for rewrite context, not Qdrant
  evidence; retrieved PDF chunks remain the source for answers.
- `llm_calls` is operational telemetry, not conversation history; it stores
  prompt identifiers and usage metadata without prompt or response content.
- Queue job retries are separate from any future answer-judge retries.
