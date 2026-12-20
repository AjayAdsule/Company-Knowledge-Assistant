# Upload a PDF and check its job

[Docs home](README.md) · [Current progress](progress.md)

## What happens

```mermaid
flowchart TD
    A["POST /upload-document<br/>controllers/upload_document.py"] --> B["Validate PDF and save it<br/>services/document_service.py"]
    B --> C["data/uploads/{document_id}.pdf<br/>repositories/document_repository.py"]
    B --> D["Record owner in PostgreSQL<br/>repositories/user_repository.py"]
    D --> E["Queue index-{document_id}<br/>services/queue_service.py"]
    E --> F["BullMQ / Redis"]
    E --> G["HTTP 202: document_id + job_id"]
    F --> H["Separate worker<br/>workers/indexing_worker.py"]
    H --> I["Load → chunk → embed<br/>services/pdf_indexing_service.py"]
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
