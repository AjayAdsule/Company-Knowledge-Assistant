# Retrieval

> Find the nearest stored chunks for a validated policy question.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

The answer model needs relevant evidence rather than an entire company document collection.

## Source and responsibility

`src/company_rag/retrieval.py: retrieve_chunks(question)`

Current source paths are authoritative; the layered folders are only scaffolded.

## Flow

```text
guard_question → local question embedding → Qdrant query_points(limit=3, with_payload=True) → scored points.
```

## Inputs, outputs and settings

Returns up to three matches with readable text and metadata. Similarity is not a confidence percentage or proof the answer exists.

## Try it

```text
uv run python -m company_rag.retrieval
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

The module uses a fixed demo question. Lower-ranked results can be unrelated. Connection refused indicates local Qdrant availability, not a classifier rejection.

## Progress

Implemented; the correct top match was manually checked for four security questions. Three relevant results for every question are not demonstrated.
