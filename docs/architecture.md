# Backend structure: FastAPI, services, repositories and BullMQ

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

## Current decision

The user prioritized project structure before upload routes and selected BullMQ
for background indexing. The CLI now uses shared ingestion, retrieval,
policy and leave services. Repositories handle local policy paths, Qdrant and
the fictional employee CSV. The tree also shows future HTTP and queue components.

FastAPI will use controllers built with APIRouter. Controllers handle HTTP;
services coordinate work; repositories access storage; models define schemas.
The official BullMQ Python client supports asynchronous queues/workers, so a
Node.js service is not required. Redis is the selected queue backend for this
design. Dependencies and compatibility must be verified before installation.

## Target layout

```text
src/company_rag/
├── main.py                         # Future FastAPI app factory and lifespan
├── controllers/
│   ├── documents.py                # POST /documents: upload PDF
│   ├── jobs.py                     # GET /jobs/{id}: authorized status lookup
│   └── questions.py                # Future policy question endpoint
├── models/
│   └── database.py                 # SQLAlchemy account and ownership tables
├── schemas/
│   ├── document.py                 # Document metadata and upload response
│   ├── job.py                      # Job payload/status response
│   ├── query.py                    # Question input
│   ├── answers.py                  # Answer and citation schemas
│   └── user.py                     # Trusted user-context schema
├── services/
│   ├── ingestion_service.py        # Load → chunk → embed → persist
│   ├── document_service.py         # Save upload → enqueue document ID
│   ├── retrieval_service.py        # Guard, embed and search
│   ├── policy_service.py           # Retrieve → answer → validate
│   └── leave_service.py            # Authorize → read → validate balance
├── repositories/
│   ├── document_repository.py      # Local policy IDs, future upload storage
│   ├── vector_repository.py        # Qdrant collection/query/upsert operations
│   ├── employee_repository.py      # Current CSV; later PostgreSQL
│   └── job_repository.py           # Read queue job state for permitted caller
├── ingestion/
│   ├── pdf_loader.py
│   ├── chunking.py
│   └── embeddings.py
├── cli.py                         # Current terminal commands
├── guardrails/                    # input.py, scope.py, output.py
├── llm/                           # provider.py, prompts.py and tool modules
├── workers/
│   └── indexing_worker.py         # BullMQ worker calls ingestion service
└── core/
    ├── config.py
    ├── logger.py
    └── authorization.py                # Independent permission enforcement
```

API schemas are Pydantic models in schemas/. They are distinct from SQLAlchemy ORM
models; SQLAlchemy persistence models now live in models/database.py for accounts and document ownership.
The queue job itself has a separate typed payload, not a whole HTTP request.

## Responsibilities

| Layer | Owns | Must delegate |
| --- | --- | --- |
| Controller | UploadFile handling, HTTP validation/status codes, dependencies | Ingestion and persistence to services/repositories |
| Service | Application workflow and authorization decisions | Storage mechanics and client transport |
| Repository | Stored paths, CSV/database reads, vector operations | HTTP responses and LLM reasoning |
| Schema | Pydantic inputs, outputs and domain contracts | Network calls and storage |
| Model | SQLAlchemy table mappings | HTTP and workflows |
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

## Advanced retrieval flow (planned)

The next retrieval improvements are step-back prompting, query rewriting and
HyDE (hypothetical document embedding) queries. They are planned strategies and are not part of the
current answer path yet. The intended flow is:

```mermaid
flowchart TD
    Question["User question"] --> Guard["Validate and screen question"]
    Guard --> Rewrite["Rewrite query and generate step-back question"]
    Rewrite --> Queries["Original + rewritten + step-back + HyDE queries"]
    Queries --> Search["Retrieve chunks for each query"]
    Search --> Merge["Deduplicate and combine ranked results"]
    Merge --> Context["Build evidence context"]
    Context --> Answer["Generate structured answer with citations"]
    Answer --> Check["Validate answer and citation membership"]
```

Each query should retain chunk IDs and source/page metadata through result
combination so citations remain traceable. The progress tracker defines the
implementation order and evaluation checks before this flow becomes current.

## Implemented boundaries

The [ingestion guide](components/indexing.md) shows the single-file and batch paths.
The company-rag command delegates to shared services through cli.py.
The policy repository currently resolves local policy IDs. A future upload
repository must associate server-generated IDs with owners and durable paths
before those uploads can safely join the searchable corpus. See the
[progress tracker](progress.md) for remaining work.

References: [FastAPI multiple-file applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
and [BullMQ Python introduction](https://docs.bullmq.io/python/introduction).

Account authentication and PostgreSQL ownership are implemented; see [authentication](components/authentication.md). HTTP users remain independent of demo employee contexts.
