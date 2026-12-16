# Chunking

> Split page Documents into smaller searchable Documents while retaining metadata.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Searching a whole PDF as one vector can mix unrelated subjects and hide the specific passage a question needs.

## Source and responsibility

`src/company_rag/chunking.py: split_chunks(documents)`

Current source paths are authoritative; the layered folders are only scaffolded.

## Flow

```text
Page Documents → RecursiveCharacterTextSplitter → chunk Documents.
```

## Inputs, outputs and settings

Current size: 250 characters; overlap target: 40 characters. Overlap preserves nearby context but actual overlap depends on separators.

## Try it

```text
uv run python -m company_rag.chunking
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

chunk_size is characters, not tokens. A list of chunks has no page_content attribute; access each chunk. Very small chunks can separate conditions from rules.

## Progress

Implemented. Migration target ingestion/chunking.py; tuning belongs in measured baseline comparisons.
