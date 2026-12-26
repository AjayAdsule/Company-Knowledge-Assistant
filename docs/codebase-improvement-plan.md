# Codebase improvement plan

This is a temporary implementation handoff for the Company RAG application. Work through the six slices in order. Read `AGENTS.md`, `docs/progress.md`, and `task.md` before starting. Follow the project’s discussion and verification workflow for each slice. Record progress and blockers in `docs/progress.md`. Delete this handoff as the final step described below.

## 1. Give each repository a clear responsibility

Start in `repositories/user_repository.py`. Move account creation and email lookup to `account_repository.py`, chat creation and chat lookups to `chat_repository.py`, and upload ownership, listings, and document descriptions to `upload_repository.py`. Rename the existing filesystem repository `document_repository.py` to `pdf_storage.py`. A developer tracing a filename should find it in the upload repository and the PDF bytes in file storage.

Update API, CLI, worker, and test imports, including mock targets. Preserve the SQL queries, ownership predicates, transaction boundaries, and file paths during the move. This slice requires no database migration. Check registration, chat listing, upload metadata, worker description updates, and chat-scoped retrieval through their existing entry points.

## 2. Enforce the query budget before calling the model

In `services/uploaded_document_retrieval_service.py`, the original question occupies the first slot. Today, enabling every expansion strategy with `max_variants=1` can launch four model calls whose outputs are discarded. Return the original query before loading topic hints or scheduling expansion in this case.

For larger budgets, define a deterministic strategy order and bound scheduling by the remaining slots. Account for subquestions returning several queries. Keep query deduplication and the original-question fallback. Record strategy outcomes separately from searched queries so that a failed rewrite remains visible in comparison results even when its fallback duplicates the original. Preserve existing response fields and keep diagnostic logs free of prompt and document text.

Check the one-slot case for zero expansion calls, mixed strategies for a bounded query count, and failed or duplicate variants for a single search of the original question.

## 3. Organize workflows around the jobs they perform

Use this target layout within `src/company_rag/`. Existing packages such as `schemas/`, `models/`, `llm/`, `guardrails/`, and `workers/` retain their current responsibilities.

```text
cli.py                         Installed company-rag entry point
commands/retrieval_evaluation.py Baseline and comparison command handlers
controllers/dependencies.py    Shared current-user and database dependencies
services/documents/            Upload, metadata, descriptions, and PDF indexing
services/retrieval/
    variants.py                Strategy selection, generation, and deduplication
    chat_search.py             Owned-chat lookup and scoped chunk search
    fusion.py                  Existing reciprocal rank fusion
    chat_answer.py             Answer generation from selected evidence
repositories/
    account_repository.py
    chat_repository.py
    upload_repository.py
    pdf_storage.py
```

Move one workflow at a time. Preserve command names, route paths, worker startup, and response contracts. Keep the owner, chat, and source-document filters together in the vector repository. Verify that every strategy uses them, fusion preserves stable chunk IDs and pages, and answers use the original question and cited document chunks. Keep generated HyDE passages out of answer evidence.

## 4. Align embedding configuration with the vector index

Inspect `ingestion/embeddings.py`, `repositories/vector_repository.py`, and `core/config.py`. The embedding model is configurable, while collection creation specifies 384 dimensions and the client uses a fixed localhost URL. Move the URL into settings with the existing local default. Associate each index with its embedding model and dimensions and verify compatibility during indexing and retrieval. Two models can produce vectors of the same size with different meanings.

Define an upgrade path for existing collections whose model identity was never recorded. Preserve their data and report mismatches clearly. Measure embedding initialization across repeated requests and worker jobs, then reuse a process-local model where the measurements and concurrency behavior support it. Check a matching index, a mismatched index, and an existing collection without model metadata.

## 5. Make upload and retrieval request contracts explicit

Share the 10 MiB upload limit between the controller’s bounded read and the service validator. Use typed validation reasons for the existing HTTP error mapping. Keep synchronous ownership checks and database writes in a clearly scoped session on the thread performing the work. Keep file cleanup on a failed ownership write, and retain the stored upload when Redis submission is uncertain so the existing retry route can recover it.

Give direct retrieval a Pydantic body with a required question. Check the existing client payload and validation responses. Exercise a valid upload, an oversized upload, an unsupported media type, another owner’s chat, and an unconfirmed enqueue followed by retry. Verify the public status codes and response fields against the existing API.

## 6. Make retrieval quality reproducible and update the navigation

Move `questions.json` and `questions_subquestions.json` into `evals/questions/` and update active command examples and file references. Preserve the CLI’s ability to accept a caller-supplied path. Label expected documents or pages for questions with known answers. Use the same authorized chat and indexed files for direct and advanced retrieval. Confirm that the expected documents are present before interpreting an empty result.

Compare relevant chunks in the top results, citation support, latency, and model calls. Include the existing offer-letter question that retrieved mostly résumé chunks. Keep advanced strategies opt-in while their quality is being evaluated. Store shareable results without private PDF content or employee data.

Update `docs/architecture.md` to match the implemented rewriting flow and new module paths. Add Bruno examples for multi-search, RRF search, and chat answers using the existing authentication and environment conventions. Check that a developer can follow one request from its Bruno example through the controller and service to the scoped vector search.

## Verification and final cleanup

Use the existing pytest suite and the project’s Ruff lint and format checks. Record the commands, actual outcomes, and any known pre-existing failures in `docs/progress.md`. Preserve the paused learning exercise. Distinguish offline checks from live API, worker, database, and model observations. For each completed slice, explain the changed functions and user-visible behavior as required by `AGENTS.md`.

**After all six slices are complete, their checks are recorded, and the lasting architecture and usage documentation is current, delete `docs/codebase-improvement-plan.md` itself.** If a slice or acceptance check is still pending, keep this file for the next agent. After deletion, check for dangling references to this handoff. The progress page and permanent documentation carry the final record.
