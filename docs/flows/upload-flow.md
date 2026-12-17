# PDF upload flow

## Purpose

This flow accepts one PDF through FastAPI, validates it, stores it with a
server-generated ID and prepares the document boundary that BullMQ will use
later. The current route does not enqueue a job.

## Flow

```mermaid
flowchart TD
    Client[POST /upload-document] --> Controller[controllers/upload_document.py]
    Controller --> Auth[Verify bearer JWT and active account]
    Auth --> Read[Read at most 10 MiB + 1 byte]
    Read --> Service[services/document_service.py]
    Service --> Type[Check application/pdf]
    Type --> Parse[pypdf parses bytes]
    Parse --> Text[Require searchable page text]
    Text --> Repository[repositories/document_repository.py]
    Repository --> ID[Generate UUID]
    ID --> Disk[data/uploads/<document_id>.pdf]
    Disk --> Owner[Record owner in PostgreSQL]
    Owner --> Response[201 stored response]
```

## Source files

| Responsibility | Source |
| --- | --- |
| HTTP route and status mapping | `src/company_rag/controllers/upload_document.py` |
| Upload validation and workflow | `src/company_rag/services/document_service.py` |
| Response contract | `src/company_rag/schemas/document.py` |
| Server path and UUID storage | `src/company_rag/repositories/document_repository.py` |
| Ignored local storage | `data/uploads/` and `.gitignore` |

## Validation

- The multipart content type must be `application/pdf`.
- The request is read with a one-byte limit sentinel above 10 MiB.
- Empty content is rejected.
- `pypdf.PdfReader` must parse the bytes.
- At least one page must contain searchable text.
- The original filename is response metadata. It never selects the storage path.
- The storage path uses a repository-generated UUID and always ends in `.pdf`.

## Example

```bash
uv run uvicorn company_rag.main:create_app --factory --reload
curl -X POST \
  -H "Authorization: Bearer <access-token>" \
  -F "file=@data/policies/security_policy.pdf" \
  http://127.0.0.1:8000/upload-document
```

The response contains `document_id`, `filename`, `content_type`, `size_bytes`
and `status: "stored"`.

## Current boundary

The file is stored locally; PostgreSQL records its owner. Login/JWT verification
and owner-only metadata checks are implemented. See [authentication](../components/authentication.md)
for registration, login and Swagger instructions. Cleanup policy and job status
remain A6 work. BullMQ will
receive the internal document ID in A5. The API must return a queued status only
after that enqueue operation succeeds.

## Status

A3a health and A3b upload validation are verified by the test suite. The A4
storage/authentication slices pass offline and live PostgreSQL checks. Worker processing is pending.
