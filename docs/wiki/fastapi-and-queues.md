# FastAPI upload and BullMQ plan

> Expose HTTP controllers and move ingestion to a separate Python BullMQ worker.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Uploading should return a job reference while CPU-heavy PDF embedding runs outside the API event loop.

## Source and responsibility

`src/company_rag/Target: controllers/, models/, services/, repositories/, ingestion/, integrations/, workers/, core/`

Current source paths are authoritative; the layered folders are only scaffolded.

## Flow

```text
POST /documents → validate/authorize → save durable PDF → enqueue document ID → HTTP 202 → worker ingestion → Qdrant → GET /jobs/{id}.
```

## Inputs, outputs and settings

Controllers own HTTP. Services own workflows. Repositories own persistence. Models validate contracts. BullMQ uses Redis in the chosen design; worker and API need shared document storage.

## Try it

```text
No API or worker command exists yet. Do not run the planned paths as if implemented.
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

Demo IDs cannot authenticate HTTP requests. Bound upload sizes, reject invalid PDFs, use server paths, authorize job polling, handle enqueue failures and make duplicate delivery idempotent.

## Progress

User authorized FastAPI uploads and selected BullMQ. Only package scaffolding and architecture design exist; runtime migration, dependencies, Redis/Compose, routes and worker are pending. Read ../architecture.md.
