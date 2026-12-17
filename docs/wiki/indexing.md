# Index one policy or the whole directory

> Each policy has a stable ID. A single-file run reads just that PDF. A batch
> run reuses one embedding model and Qdrant connection across all policies.

[Wiki home](../README.md) · [Progress](../progress.md) · [Architecture](../architecture.md)

## Why this matters

Adding a sixth policy should not require re-embedding the first five. The CLI
and a future worker can use the same Python function without copying indexing logic.

## Flow and source files

```mermaid
flowchart TD
    CLI["indexing.py"] -->|no flag| List["document_repository.py · list_policy_ids"]
    List -->|each ID| Service["ingestion_service.py · IngestionService.ingest_document"]
    CLI -->|--document| Service
    Call["ingestion_service.py · ingest_document(id)"] --> Service
    Service --> Path["document_repository.py · resolve_policy"]
    Path --> Load["ingestion/pdf_loader.py · load_pdf"]
    Load --> Split["ingestion/chunking.py · split_chunks"]
    Split --> Embed["ingestion/embeddings.py · create_embeddings + embed_documents"]
    Embed --> Store["vector_repository.py · ensure_collection + upsert_chunks"]
    Store --> DB[(Qdrant)]
```

## Try it

With local Qdrant running and EMBEDDING_MODEL configured, choose one command.

```bash
uv run python -m company_rag.indexing --document policies/leave_policy.pdf
uv run python -m company_rag.indexing
```

The standalone Python entry point manages its own connection. Both commands
above use the same service method as this example.

```python
from company_rag.services.ingestion_service import ingest_document

result = ingest_document("policies/leave_policy.pdf")
print(result.source, result.pages, result.chunks)
```

## Inputs, outputs and settings

- The ID is relative to data/. The repository resolves a direct PDF child of
  data/policies/. The later upload service must resolve owned server IDs.
- Pages count nonempty pages. Stored page indexes preserve original PDF positions,
  including gaps for blank pages. Citations display one-based pages.
- The payload includes text, source, page and chunk_index. UUID5 uses the source,
  page, chunk index and exact text. Identical text in different files gets distinct IDs.
- Qdrant uses company_policies at localhost:6333 with 384-dimensional cosine
  vectors. The CLI prints the whole collection count after successful writes.

## Failures and limits

Empty files, unreadable PDFs and individual PDFs without searchable text fail.
Batch indexing skips textless PDFs. There is no OCR. Repeating unchanged content
overwrites the same IDs. Changed text can leave old points behind. Existing
collection compatibility is not checked explicitly. These commands do write to
the configured local collection. They do not call Gemini or Qwen.

## Verification

With the cached model and isolated in-memory Qdrant, the leave policy produced
8 points from 3 pages. Repeating it kept 8 points. All five policies together
produced 33. The offline tests also exercise temporary on-disk Qdrant with
synthetic PDFs and fake vectors. HTTP uploads and worker execution remain pending.
