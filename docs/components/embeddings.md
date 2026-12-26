# Embeddings

> Convert text into normalized numerical vectors for similarity search.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Similar questions and policy passages need comparable representations even when they use different wording.

## Source and responsibility

`src/company_rag/ingestion/embeddings.py: create_embeddings()`

## Flow

```text
EMBEDDING_MODEL → HuggingFaceEmbeddings on CPU → embed_documents(texts) or embed_query(question).
```

## Inputs, outputs and settings

embed_documents takes a list of chunk strings and returns one vector per chunk. embed_query takes one question and returns one vector. Current collection uses 384 dimensions.

## Try it

```text
uv run python scripts/learning/inspect_pdf.py vectors
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

The first run may download weights. Use the same embedding model for documents and questions; matching dimensions alone is insufficient. Gemini/Qwen chat models do not replace this embedding model.

## Progress

Implemented local inference; model ID comes from environment.

## Shared model and index identity

EMBEDDING_DIMENSIONS defaults to 384 and must match the selected embedding model.
QDRANT_URL defaults to http://localhost:6333. New collections record the model
name, dimensions, and normalization setting in collection metadata. Indexing and
retrieval verify that identity and the collection's vector configuration.
Query and document vector lengths are also checked before use. Metadata is a
supported collection configuration field. [Qdrant collection metadata](https://qdrant.tech/documentation/manage-data/collections/)

create_embeddings reads settings and returns a process-local cached model.
A construction lock prevents duplicate concurrent initialization. LocalEmbeddings
constructs the CPU model with normalization enabled. Its embed_documents and
embed_query methods serialize inference through a lock and return the underlying
vectors. Model loading and inference failures propagate to the calling workflow.
_cached_embeddings retains one configured model, replacing the cached entry when
the configured model changes.

embedding_identity builds the expected metadata. validate_collection reads the
collection and raises IndexCompatibilityError for missing identity, a different
model, dimensions, or distance. ensure_collection creates compatible metadata
for a new collection and validates existing collections. upsert_chunks validates
identity and vector lengths before writing deterministic point IDs. search and
search_chat_documents_batch perform the same checks before querying. The latter
keeps owner, chat, and source filters on every query. connection reads QDRANT_URL
and closes its client on success or failure.

## Existing collections

An older collection without metadata needs its original model verified before
adoption. Confirm its indexing configuration or compare stored vectors against
fresh embeddings of their original text. The adoption command records the
confirmed identity and preserves existing points.

```sh
uv run company-rag adopt-index --collection uploaded_documents \
  --model sentence-transformers/all-MiniLM-L6-v2 --dimensions 384
```

Use the model and dimensions actually verified for that collection.
adopt_collection rejects confirmation that differs from current settings,
incompatible vector configuration, and an existing conflicting identity.
When the model differs, restore the matching configuration or build a new index
from the original PDFs. Adoption cannot convert vectors between models.
