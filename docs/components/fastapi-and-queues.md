# FastAPI upload and BullMQ plan

> Expose HTTP controllers and move ingestion to a separate Python BullMQ worker.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Uploading should return a job reference while CPU-heavy PDF embedding runs outside the API event loop.

## Source and responsibility

`Planned under src/company_rag/ — controllers/ and workers/`

## Flow

```text
POST /documents → validate/authorize → save durable PDF → enqueue document ID → HTTP 202 → worker ingestion → Qdrant → GET /jobs/{id}.
```

## Inputs, outputs and settings

Controllers own HTTP. Services own workflows. Repositories own persistence. Models validate contracts. BullMQ uses Redis in the chosen design; worker and API need shared document storage.

## Try it

```text
uv run uvicorn company_rag.main:create_app --factory --reload
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

Demo IDs cannot authenticate HTTP requests. Bound upload sizes, reject invalid PDFs, use server paths, authorize job polling, handle enqueue failures and make duplicate delivery idempotent.

## Progress

User authorized FastAPI uploads and selected BullMQ. The shared ingestion service handles local policies. The application factory registers health and upload controllers. Open `http://127.0.0.1:8000/health` or `/docs` for Swagger. Accepted PDFs are saved under server-generated IDs in `data/uploads/`. Authentication, ownership and worker processing are pending. See [architecture](../architecture.md).
