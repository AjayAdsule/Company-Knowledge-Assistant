# Backend structure: FastAPI, services, repositories and BullMQ

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

## Current decision

The user prioritized project structure before upload routes and selected BullMQ
for background indexing. Empty package boundaries are created under company_rag;
existing working modules have not yet been migrated. The files in the tree below
are the target layout, not claims that API or queue functionality exists.

FastAPI will use controllers built with APIRouter. Controllers handle HTTP;
services coordinate work; repositories access storage; models define schemas.
The official BullMQ Python client supports asynchronous queues/workers, so a
Node.js service is not required. Redis is the selected queue backend for this
design. Dependencies and compatibility must be verified before installation.

## Target layout

```text
src/company_rag/
├── app.py                          # Future FastAPI app factory and lifespan
├── controllers/
│   ├── documents.py                # POST /documents: upload PDF
│   ├── jobs.py                     # GET /jobs/{id}: authorized status lookup
│   └── questions.py                # Future policy question endpoint
├── models/
│   ├── document.py                 # Document metadata and upload response
│   ├── job.py                      # Job payload/status response
│   ├── query.py                    # Query/answer/citation schemas
│   └── user.py                     # Trusted user-context schema
├── services/
│   ├── ingestion_service.py        # Load → chunk → embed → persist
│   ├── document_service.py         # Save upload → enqueue document ID
│   ├── policy_service.py           # Guard → retrieve → answer → validate
│   └── leave_service.py            # Authorize → read → validate balance
├── repositories/
│   ├── document_repository.py      # Safe stored PDF paths and metadata
│   ├── vector_repository.py        # Qdrant collection/query/upsert operations
│   ├── employee_repository.py      # Current CSV; later PostgreSQL
│   └── job_repository.py           # Read queue job state for permitted caller
├── ingestion/
│   ├── pdf_loader.py
│   ├── chunking.py
│   └── embeddings.py
├── integrations/
│   ├── llm.py                     # Gemini/Qwen model construction
│   └── bullmq.py                  # Queue producer and connection handling
├── workers/
│   └── indexing_worker.py         # BullMQ worker calls ingestion service
└── core/
    ├── settings.py
    ├── logging.py
    └── security.py                # Independent permission enforcement
```

API schemas are Pydantic models. They are distinct from future SQLAlchemy ORM
models; the current project does not have an ORM/database model layer yet.
The queue job itself has a separate typed payload, not a whole HTTP request.

## Responsibilities

| Layer | Owns | Must delegate |
| --- | --- | --- |
| Controller | UploadFile handling, HTTP validation/status codes, dependencies | Ingestion and persistence to services/repositories |
| Service | Application workflow and authorization decisions | Storage mechanics and client transport |
| Repository | Stored paths, CSV/database reads, vector operations | HTTP responses and LLM reasoning |
| Model | Validated inputs, outputs and domain records | Network calls and storage |
| Integration | BullMQ or model SDK setup and shutdown | Application decisions |
| Worker | Job dispatch, lifecycle and failures | Ingestion algorithm to the service |
| Core | Configuration, logging and shared security infrastructure | Route-specific behavior |

Do not duplicate business logic between API handlers, CLI commands and workers.
All entry points call the same services. Workers are separate processes; CPU
embedding work must not block FastAPI's event loop.

## Upload/indexing flow

```mermaid
flowchart TD
    Client["Client uploads PDF"] --> Controller["Document controller"]
    Controller --> Service["Document service: validate and authorize"]
    Service --> Files["Document repository: safe server-generated path"]
    Files --> Queue["BullMQ: enqueue typed document ID"]
    Queue --> Accepted["HTTP 202: document ID and job ID"]
    Queue --> Worker["Separate Python indexing worker"]
    Worker --> Pipeline["Ingestion service"]
    Pipeline --> Load["PDF loader → chunker → embeddings"]
    Load --> Vectors["Vector repository → Qdrant"]
    Vectors --> Done["Job completed or failed"]
    Client --> Status["Job status controller → access check → job state"]
    Done --> Status
```

The API response means queued, not indexed. If enqueueing fails, do not report
success; retain a recoverable document record or clean up the newly saved upload.
The worker reads a shared mounted storage location. A temporary upload stream
that disappears when the request ends cannot be used as a durable queue payload.

Queue payloads contain internal document IDs and permitted metadata, not PDF
bytes, credentials, user-selected roles or arbitrary filesystem paths. The worker
resolves the ID through the document repository. Uploaded filenames do not select
storage paths. Limit upload size, validate PDF content, reject unreadable/empty
documents, and enforce ownership for upload and job-status access. The demo user
selector is not suitable as an authenticated HTTP identity.

BullMQ may redeliver jobs after worker failures. Repeated ingestion must reuse
stable document/chunk IDs; existing deterministic upserts provide a starting
point, but changed-document cleanup and concurrent writes still need tests.
Queue retries are ingestion infrastructure, distinct from the deferred LangGraph
answer-judge retry phase. Keep queue retry policy explicit rather than inheriting
an untested default.

## Migration order

1. Move Pydantic schemas into models; retain import compatibility where needed.
2. Move loader/chunker/embeddings into ingestion; update tests and imports.
3. Extract Qdrant, file and employee persistence into repositories.
4. Extract workflows into services; make existing CLI commands call them.
5. Verify existing behavior and model-call counts after migration.
6. Add FastAPI app/controllers with health and bounded PDF upload schemas.
7. Add BullMQ/Redis and shared file storage through local Compose, with a worker
   entry point, bounded jobs and status endpoints. Preserve existing Qdrant data.
8. Test upload → enqueue → worker → Qdrant and error/status paths with mocks and
   controlled integration checks. Never call live LLMs in unit tests.

The current step establishes package boundaries and this design. Runtime code
still lives at its existing paths until the migration steps are implemented;
no new FastAPI/BullMQ dependencies or services are installed in this step.

References: [FastAPI multiple-file applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
and [BullMQ Python introduction](https://docs.bullmq.io/python/introduction).
