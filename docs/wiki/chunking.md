# Chunking

> Split page Documents into smaller searchable Documents while retaining metadata.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Searching a whole PDF as one vector can mix unrelated subjects and hide the specific passage a question needs.

## Source and responsibility

`src/company_rag/ingestion/chunking.py: split_chunks(documents)`

## Flow

```text
Page Documents → RecursiveCharacterTextSplitter → chunk Documents.
```

## Inputs, outputs and settings

Current size: 250 characters; overlap target: 40 characters. Overlap preserves nearby context but actual overlap depends on separators.

## Try it

```text
uv run python scripts/learning/inspect_pdf.py chunks
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

chunk_size is characters, not tokens. A list of chunks has no page_content attribute; access each chunk. Very small chunks can separate conditions from rules.

## Progress

Implemented in the ingestion package. Tuning belongs in measured baseline comparisons.
