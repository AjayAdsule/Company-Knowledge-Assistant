# How PDF uploads use BullMQ

[Documentation home](../README.md) · [Upload diagram](../upload.md)

Imagine several employees uploading long policy PDFs at the same time. Each
PDF needs to be read, split into smaller pieces, converted into vectors, and
saved in Qdrant. Doing all of that before replying to the upload request would
make users wait and keep the API busy.

Our API saves the PDF and submits a job. It can then reply with a job ID while
a separate worker handles indexing. BullMQ coordinates that background work.
It does not make embedding faster; it lets the API and indexing work run
independently and gives us a way to track the result.

## The four pieces

| Piece | What it does in this project |
| --- | --- |
| Producer | The API code that asks for a PDF to be indexed |
| Queue | The list of jobs waiting to be processed; ours is named `document-ingestion` |
| Redis | Stores BullMQ's jobs and their states |
| Worker | A separate Python process that takes a job and runs our indexing code |

The original PDF stays on disk. PostgreSQL records who owns it. Qdrant stores
its text chunks and vectors after indexing. Redis holds the job information.

## Follow one upload

Suppose Alice uploads `leave-policy.pdf`.

```mermaid
flowchart TD
    Upload["Alice uploads a PDF"] --> Save["Validate and save PDF<br/>Record Alice as its owner"]
    Save --> Queue["Add indexing job to BullMQ / Redis"]
    Queue --> Response["Return 202 with document_id and job_id"]
    Queue --> Worker["Worker picks up the job"]
    Worker --> Read["Read PDF → split text → create vectors"]
    Read --> Qdrant["Save chunks and vectors in Qdrant"]
    Qdrant --> Done["Job becomes completed"]
    Worker -->|Processing error| Failed["Job becomes failed"]
    Response --> Poll["Alice checks GET /jobs/{job_id}"]
    Poll --> Status["Verify ownership, then read queue state"]
```

**First, the API validates and saves the file.** The request must belong to a
signed-in user. The PDF must be no larger than 10 MiB, readable, and contain
searchable text. The server creates a document UUID and saves the file as
`data/uploads/{document_id}.pdf`. It records Alice's ownership in PostgreSQL.

**Next, the API creates the job.** Our application chooses the job ID by putting
`index-` before the document ID. For example:

```json
{
  "document_id": "9e2a6fe3-4331-4a7c-a86f-e364cf514480"
}
```

That is the job's payload. Its job ID would be
`index-9e2a6fe3-4331-4a7c-a86f-e364cf514480`, and its job type is
`index-document`. The file bytes are not copied into Redis. After BullMQ confirms
submission, the API returns **202 Accepted** with both IDs. This means the job
was submitted; it does not mean the PDF has finished indexing.

**Then the worker indexes the document.** It reads the document ID from the
job, locates the saved PDF, extracts text, splits it into chunks, creates local
embeddings, and writes the results to Qdrant's `uploaded_documents` collection.
The current worker processes one job at a time. Indexing runs in a thread so
that the worker can keep communicating with Redis while it works.

**Finally, Alice checks the result.** `GET /jobs/{job_id}` checks that she owns
the document before reading Redis. It returns only the job ID, document ID and
status. Another user cannot use Alice's job ID to read its status.

A successful indexing job does not yet connect the uploaded PDF to our answer
flow. The existing policy question flow searches `company_policies`; retrieval
from uploaded documents is still separate work.

## Where the code lives

Paths below are relative to `src/company_rag/`.

| File and function | Logic to follow |
| --- | --- |
| `controllers/upload_document.py` → `upload_document()` | Receives the file, calls the upload service, and returns an HTTP response |
| `services/document_service.py` → `upload_and_enqueue_pdf()` | Saves the PDF and owner first, then asks the queue service to submit its ID |
| `repositories/document_repository.py` → `save_upload()` | Generates the document ID and writes the PDF to its server-controlled path |
| `repositories/user_repository.py` → `record_upload()` | Saves the document-to-owner relationship in PostgreSQL |
| `services/queue_service.py` → `enqueue_document()` | Builds the stable job ID, submits the payload, and checks the returned ID |
| `integrations/ingestion_queue.py` → `open_queue()` | Opens a BullMQ connection and closes it when the operation ends |
| `workers/indexing_worker.py` → `process_document()` | Validates the job, calls indexing, and reports a safe failure if processing raises an error |
| `services/pdf_indexing_service.py` → `index_uploaded_pdf()` | Finds the stored PDF and runs loading, chunking, embedding and vector storage |
| `services/job_status_service.py` → `get_job_status()` | Checks ownership and converts BullMQ's state into the public API status |
| `repositories/job_repository.py` → `find_job_state()` | Looks up the job in Redis; returns its payload and state, or `None` if absent |
| `services/document_service.py` → `retry_document_enqueue()` | Checks an owned upload's existing job before recovering submission |

For example, `find_job_state()` takes a job ID, opens the queue, and waits for
BullMQ's lookup within the configured timeout. If there is no job, it returns
`None`. Otherwise it returns the stored payload and the result of `getState()`.
The connection closes on exit. The service above it handles authorization and
turns connection failures into safe API errors.

## Understand the status and error responses

| Situation | What the API returns |
| --- | --- |
| Job is waiting, delayed or waiting on other work | `waiting` |
| BullMQ says the job is active | `running` |
| Worker finished successfully | `completed` |
| Worker raised an error | `failed` |
| No valid login token | HTTP 401 |
| Job is missing, or belongs to another user | HTTP 404 |
| Queue lookup fails or stored job data is invalid | HTTP 503 |

A failed job is still a successful status lookup: the status endpoint returns
HTTP 200 with `status: "failed"`. HTTP 503 means the API could not reliably
obtain the status. Raw worker errors and server paths are not returned.

## Recover an upload when Redis was unavailable

Sometimes the API saves a PDF but cannot confirm that Redis accepted its job.
It returns HTTP 503 with the saved document ID and keeps the file and owner
record. A timeout can happen after Redis accepted the job, so deleting the file
immediately would be unsafe.

The owner can call `POST /documents/{document_id}/enqueue` after Redis recovers:

- If a waiting or running job exists, the API returns its ID with 202.
- If there is no job, the API submits one using the same ID and returns 202.
- If the job already completed or failed, the API returns 409. It does not
  restart that job; use the status endpoint to inspect its state.
- If Redis still cannot be reached, the API returns 503 and keeps the upload.

This endpoint recovers uncertain submission. It is not a retry button for a
failed indexing job.

## Duplicate jobs, retries and stored files

Using the same job ID prevents a second queued job with that ID while the
original remains in Redis. Indexing also uses stable Qdrant point IDs: processing
the same unchanged document again updates the same points instead of adding
another copy. Uploading the same PDF twice creates two new document IDs, however;
we do not currently detect duplicate file contents.

Each job has one processing attempt. The worker allows one stalled-job recovery,
which is separate from retrying an ordinary indexing failure. A stopped worker
can leave jobs waiting until a worker starts again. On Ctrl+C, our worker waits
for active indexing to finish before closing.

Completed and failed jobs are retained. Uploaded PDFs are also retained. There
is **no automatic cleanup schedule**. This keeps status history and source files
available, but storage will grow. Before deployment, we need to decide retention
periods and coordinate deletion of jobs, files, ownership records and vectors.
Deleting a retained job also removes its job-ID duplicate protection.

## Run it locally

Use the existing `.env` from [project setup](../../README.md). From the project
root, start the services and API:

```sh
docker compose up -d --wait
uv run alembic upgrade head
uv run uvicorn company_rag.main:create_app --factory --reload
```

In a second terminal, start the worker:

```sh
uv run company-rag worker
```

Open `http://127.0.0.1:8000/docs`, register or log in, and click **Authorize**
with your access token. Upload a text-based PDF, copy its job ID, and check
`GET /jobs/{job_id}`. A short job may already be completed on the first check.
The API and worker must use the same upload directory and queue settings.

These settings are in `.env`:

| Setting | Default |
| --- | --- |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` |
| `INGESTION_QUEUE_NAME` | `document-ingestion` |
| `QUEUE_OPERATION_TIMEOUT_SECONDS` | `5` |

For a quick Redis connection check, run `uv run company-rag queue-check`. It
adds, reads and removes a temporary job in `document-ingestion-diagnostics`.
It does not prove that PDF indexing works.

If jobs stay waiting, check that the worker is running with the same queue
name. If jobs fail, check Qdrant and the embedding model configuration. If upload
returns 503 with a document ID, use the recovery endpoint once Redis is healthy.
Stop local containers with `docker compose stop` to preserve their volumes.

The current automated checks cover status mapping, ownership, recovery,
worker error handling and repeated indexing. See [progress](../progress.md)
for the latest observed results and remaining limits.
