# B2 & retrieval improvements backlog

Deferred improvement notes from the B2 review. Pick up items one small slice at
a time when requested. For current status, see [progress.md](progress.md).

## Priorities

### Priority 1 — Fix query rewriting quality (`query_rewrite_prompt.py`)

**Problem:** In the live comparison on chat `852be93d-8545-4285-9ba4-76e14250daeb`
for `Q04` (`"which company offer i accept"`), the rewrite introduced unrelated
technical skills from the resume's topic description:

| Metric | Original | Rewritten |
| --- | ---: | ---: |
| Retrieved chunks | 0 | 10 |
| Highest similarity | — | 0.649 |
| Resume chunks | 0 | 9 |
| Offer letter chunks | 0 | 1 |

Similarity rose, but most retrieved chunks came from the wrong document.

**Why:** The current prompt lets the model use topic hints to clarify terminology
without strictly limiting how much information from those hints it may add.

**Recommended improvement:** Tighten the generic system prompt so it:
- Rewrites with the minimum changes necessary to improve semantic search.
- Uses document topic hints only when they directly clarify an ambiguity in the
  original question.
- Does not combine unrelated document topics or introduce unrelated names,
  technologies, skills, dates, or details from topic descriptions.
- Preserves uncertainty and the original intent; returns the question unchanged
  if already clear.

Preferred examples:

| Original question | Preferred rewrite |
| --- | --- |
| `which company offer i accept` | `Which company's job offer did I accept?` |
| `my technical skills` | `What technical skills do I have?` |
| `what is my joining date` | `What is my joining date?` |
| `unused leaves next yr` | `Can unused leave carry forward into next year?` |

Keep the prompt generic for any uploaded document. Do this before step-back
questioning.

### Priority 2 — Investigate rewrite validation failures

**Files:** `query_rewrite.py`, `query_rewrite_service.py`,
`uploaded_document_retrieval_service.py`

**Problem:** In the live comparison run, `Q01` and `Q06` returned from the LLM
and then hit `ValidationError` (2 out of 6 falling back to the original query).
Fallback worked, but logs only showed `error=(ValidationError)` without telling
us why (possible causes: missing `rewritten_query`, empty response, extra field,
response over 500 chars, or incompatible structured output).

**Recommended improvement:**
- Log sanitized Pydantic diagnostics using only approved field names and error
  types (`include_input=False`), never question text, model responses, or
  private document content.
- Example log fields: `operation=query_rewrite`, `error=ValidationError`,
  `field=rewritten_query`, `type=string_too_long`, `fallback=true`.
- Clearly distinguish provider failure, output validation failure, missing
  document context, and successful rewrite.

### Priority 3 — Reuse the embedding model (`uploaded_document_retrieval_service.py`)

**Problem:** `create_embeddings().embed_query(search_query)` constructs a fresh
`HuggingFaceEmbeddings` instance on every search (12 weight loads for 6
original + rewritten comparisons). This grows worse with advanced retrieval
(up to 7 searches per question across original, rewrite, step-back,
subquestions, and HyDE).

**Recommended improvement:** Load the embedding model once per process or
retrieval session and reuse it (for example, `functools.lru_cache` keyed by the
configured embedding model name, matching `cached_property` in
`pdf_indexing_service.py`). Later, batch compatible query embeddings for
multi-search.

### Priority 4 — Improve retrieval evaluation (`retrieval_baseline_service.py`)

**Problem:** Similarity score alone does not establish relevance (`Q04` proved
this). There is no labeled expected evidence per question.

**Recommended improvement:**
- Optionally extend evaluation questions with manually confirmed
  `expected_sources` and `expected_pages`.
- Calculate Hit@1, Hit@3, MRR, Recall@K, fallback rate, and latency to compare
  rewriting, step-back, HyDE, and RRF fairly.

### Priority 5 — Separate retrieval timing from model loading (`retrieval_baseline_service.py`)

**Problem:** `elapsed_ms` currently combines database queries, model loading,
rewriting, embedding, and Qdrant search into one number (and cold-start overhead
distorts the first original search).

**Recommended improvement:** Keep total latency and add per-stage timings:
`database_ms`, `rewrite_ms`, `embedding_ms`, `qdrant_ms`, and `total_ms`.

### Priority 6 — Improve document description selection (`document_description_service.py`)

**Problem:** Descriptions are ordered by document ID. In a chat with many PDFs
(e.g., 50), the 1,500-character budget could fill with unrelated descriptions.

**Recommended improvement:** Only after prompt tightening and evaluation show a
need, select relevant authorized descriptions for the question before applying
the character budget.

### Priority 7 — Prevent failed indexing from influencing rewriting (`pdf_indexing_service.py`)

**Problem:** Description generation runs and saves `description_status = "ready"`
before Qdrant embedding/upsert. If Qdrant indexing fails, a document can have a
`ready` description while having no searchable chunks in Qdrant.

**Recommended improvement:** As a separate migration task, track
`indexing_status` (`pending`, `processing`, `completed`, `failed`) separately
from `description_status` (`pending`, `ready`, `failed`), and only select
descriptions when both `indexing_status == "completed"` and
`description_status == "ready"`. Plan migration for existing uploads.

### Priority 8 — Improve API input and error handling (`controllers/retrieval.py`)

**Problem:** `retrieve_documents_in_chat` takes `question: dict[str, str]` and
catches every `ValueError` as HTTP 422 (which could mask unrelated errors such
as malformed Qdrant payloads).

**Recommended improvement:** Reuse the existing `QuestionInput` Pydantic schema
for Swagger docs, strict validation, and unexpected-field rejection, and narrow
exception handling so non-input `ValueError` errors are not misreported as
invalid questions.

### Priority 9 — Review CLI ownership assumptions (`retrieval_baseline_service.py`)

**Problem:** The local comparison CLI fetches a chat via `find_chat` and reads
`chat.owner_id` directly. This is fine for a trusted local dev tool, but not for
user-facing access.

**Recommended improvement:** Keep this explicitly restricted to trusted local
development usage. If comparison becomes user-facing, authenticate the caller
and enforce `find_owned_chat()`. (The HTTP retrieval route already does this.)

### Priority 10 — Update documentation and project tracking

Known inconsistencies to clean up:
- `README.md`: Shows an outdated `baseline` command without required arguments;
  add `compare-rewrite --chat-id <chat-id> --questions-file evals/questions/questions.json`.
- `docs/architecture.md`: Still describes query rewriting as planned.
- `docs/progress.md`: Reconcile historical test counts under current status and
  retrieval authorization wording.
- `task.md`: Opening summary still describes B2 as the next implementation.

## What to keep unchanged

- Separate BullMQ worker
- PostgreSQL for ownership and descriptions
- Qdrant for searchable chunks
- Deterministic chunk IDs
- Owner, chat, and document filters
- Topic-independent rewrite prompt structure
- Pydantic structured output
- Original question fallback
- Shared `invoke_model` boundary
- Query rewriting disabled by default during evaluation
- Thin controllers and service separation

## B2 test coverage checklist

Covered in `tests/test_query_rewrite.py`:
- Another owner's descriptions excluded
- Another chat's descriptions excluded
- Oversized description followed by a short description (short included)
- Duplicate descriptions removed
- Missing descriptions (rewrite using question alone)
- Invalid model output (original question used)
- Model failure (original question used)
- Rewrite disabled (no rewrite model invocation)
- Rewrite enabled (rewritten text embedded)
- Empty chat (no model or vector search)
- Successful comparison (correct chunk IDs and search queries)
- Rewrite fallback (correct fallback flag)
- Rewritten search (same ownership filters preserved)

## Recommended order

| Order | Task | Priority |
| ---: | --- | --- |
| 1 | Improve query rewrite prompt | High |
| 2 | Add safe validation diagnostics | High |
| 3 | Reuse embedding model | High |
| 4 | Add expected evidence and retrieval metrics | Medium |
| 5 | Add B2 tests and run verification | High (offline tests added) |
| 6 | Repeat the live comparison | High |
| 7 | Update documentation and progress | Medium |
| 8 | Address indexing and description consistency | Medium |
| 9 | Start B3 step-back questioning | Next milestone |
