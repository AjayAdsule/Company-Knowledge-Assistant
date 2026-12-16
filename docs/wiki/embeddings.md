# Embeddings

> Convert text into normalized numerical vectors for similarity search.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Similar questions and policy passages need comparable representations even when they use different wording.

## Source and responsibility

`src/company_rag/embeddings.py: create_embeddings()`

Current source paths are authoritative; the layered folders are only scaffolded.

## Flow

```text
EMBEDDING_MODEL → HuggingFaceEmbeddings on CPU → embed_documents(texts) or embed_query(question).
```

## Inputs, outputs and settings

embed_documents takes a list of chunk strings and returns one vector per chunk. embed_query takes one question and returns one vector. Current collection uses 384 dimensions.

## Try it

```text
uv run python -m company_rag.embeddings
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

The first run may download weights. Use the same embedding model for documents and questions; matching dimensions alone is insufficient. Gemini/Qwen chat models do not replace this embedding model.

## Progress

Implemented local inference; model ID comes from environment. Migration target ingestion/embeddings.py.
