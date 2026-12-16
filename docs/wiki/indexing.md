# Indexing and Qdrant

> Persist chunks, vectors and source/page metadata in the project collection.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Retrieval needs precomputed vectors; users should not reload and embed every PDF for every question.

## Source and responsibility

`src/company_rag/indexing.py: main()`

Current source paths are authoritative; the layered folders are only scaffolded.

## Flow

```text
data/policies/*.pdf → load → split → embed → deterministic UUID5 points → Qdrant upsert.
```

## Inputs, outputs and settings

Payload: text, relative source, zero-based page and chunk_index. Collection company_policies uses cosine similarity and 384 dimensions.

## Try it

```text
uv run python -m company_rag.indexing
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

Qdrant must run at localhost:6333. Repeated unchanged input reuses IDs; changed content/chunk boundaries can leave stale points. Existing collection compatibility is not explicitly validated.

## Progress

User verified five PDFs and 33 points on both indexing runs. Current main() is CLI orchestration, not yet a reusable upload service. Extract service and repository before API wiring.
