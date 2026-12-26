# Upload a PDF and check its job

[Docs home](README.md) · [Current progress](progress.md)

## What happens

```mermaid
flowchart TD
    A["POST /upload-document<br/>controllers/upload_document.py"] --> B["Validate PDF and save it<br/>services/documents/upload.py"]
    B --> C["data/uploads/{document_id}.pdf<br/>repositories/pdf_storage.py"]
    B --> D["Record owner in PostgreSQL<br/>repositories/upload_repository.py"]
    D --> E["Queue index-{document_id}<br/>services/queue_service.py"]
    E --> F["BullMQ / Redis"]
    E --> G["HTTP 202: document_id + job_id"]
    F --> H["Separate worker<br/>workers/indexing_worker.py"]
    H --> I["Load → chunk → embed<br/>services/documents/indexing.py"]
    I --> J["Qdrant: uploaded_documents<br/>repositories/vector_repository.py"]
    G --> K["GET /jobs/{job_id}<br/>controllers/jobs.py"]
    K --> L["Check owner, read BullMQ state<br/>services/job_status_service.py"]
```

The API validates a text-based PDF up to 10 MiB, stores it under a generated
UUID, records the owner, and queues only the document ID. HTTP 202 means the job
was submitted; the worker indexes it separately. BullMQ stores the job state,
not the PDF bytes. The status route returns waiting, running, completed, or
failed only to the owner. Uploaded PDFs are indexed into `uploaded_documents`;
the current policy answer search uses `company_policies`. Uploaded-document
retrieval for answers remains A7 work.

## Try it locally

1. Configure `.env` as described in [project setup](../README.md).
2. Run `docker compose up -d --wait` and `uv run alembic upgrade head`.
3. Start the API: `uv run uvicorn company_rag.main:create_app --factory --reload`.
4. In another terminal, start the worker: `uv run company-rag worker`.
5. At `http://127.0.0.1:8000/docs`, register, log in, and authorize with the
   access token. Upload a text-based PDF with `POST /upload-document`.
6. Copy `job_id` from the 202 response into `GET /jobs/{job_id}`. A different
   user's token gets 404 for this job.

If Redis cannot confirm submission, the API returns 503 with the saved document
ID. The owner can retry submission with `POST /documents/{document_id}/enqueue`.
It returns an existing waiting/running job ID without adding a second job.
A completed or failed job returns 409 instead of silently appearing resubmitted.
Job/file retention and cleanup are still open; see [progress](progress.md).

## Upload session and validation behavior

upload_document runs in FastAPI's synchronous worker thread. It opens a dedicated
database session on that thread, verifies chat ownership, reads at most the
shared upload limit plus one byte, and calls upload_and_enqueue_pdf. The queue
coroutine runs on that same thread with asyncio.run. The session closes and the
uploaded file closes on every exit. retry_enqueue similarly owns its session for
the complete recovery operation.

store_pdf checks the media type, byte count, and searchable PDF content before
saving the file and returning metadata. UploadValidationError carries a typed
reason. The controller maps media_type to 415, too_large to 413, and invalid_pdf
to 400. The shared MAX_UPLOAD_BYTES value is 10 MiB.

store_owned_pdf commits the upload's owner and chat after saving the file. A
database failure rolls back and removes the new file. upload_and_enqueue_pdf
performs that synchronous work on its caller's worker thread, then enqueues the
internal ID and returns queued metadata. Uncertain queue submission preserves
the upload and returns its ID for recovery. retry_document_enqueue reads owned
metadata on the same thread before checking the queue, preserving existing
pending-job and finished-job behavior.
