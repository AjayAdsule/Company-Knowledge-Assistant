# Task: build the RAG system step by step

## Workstreams

Frontend and backend work are separate slices. When the user asks to work on
the frontend, read and continue only the **Frontend** section below and the
Frontend section in `docs/progress.md`. When the user asks to work on the
backend/RAG system, read and continue the **Backend** section below and the
Backend section in `docs/progress.md`. Keep each stream's requirements and
status under its own heading; do not treat a completed slice in one stream as
completion of the other.

## Frontend: React employee knowledge workspace

Build the React interface as a separate frontend app that will serve the
existing employee assistance and document RAG system. Match the signed-in
NotebookLM layout: a notebook home, a notebook header, and Sources, Chat, and
Studio sections. Use the existing FastAPI APIs through a frontend API client.
Keep authentication, persistence, and backend contract changes under Backend
below so the two workstreams remain separately tracked.

Frontend slice status:

1. Sign-in and sign-up screens with Google Identity Services and the existing
   email/password endpoints. Store the API JWT in localStorage, clear it on
   logout or expiry, and send it only as a bearer header to the API.
2. Notebook home and detail shell with Sources, Chat, and Studio tabs, based on
   the user-provided signed-in NotebookLM reference.
3. Owned notebook creation and selection, PDF upload, indexing status, and
   source listing through the existing owner-scoped backend APIs.
4. Conversation history and answer generation through the citation-validated
   `/documents/{chat_id}/answer/stream` API (the JSON `/answer` route remains
   available). Display source and page citations.
5. Use TanStack Query for notebook/source/history reads, writes and job polling.
   Stream chat through `/documents/{chat_id}/answer/stream`, preserving the
   backend payload. Show live provisional answer text with a not-yet-validated
   label, then replace it with the validated final result/citations. Remove it on
   error and persist only validated answers. See `docs/frontend.md` and
   `frontend/AGENTS.md`.
6. Use client-side routes for notebook home and notebook Chat/Sources/Studio,
   preserving deep links through sign-in and supporting browser back/forward.
7. Studio view shell. Keep generated study-material actions unavailable until
   the backend has corresponding capabilities.

Keep the interface accessible and responsive. A mock/demo interaction must be
visibly demo data and must not imply that a file was uploaded or an answer came
from the live RAG backend. Record frontend decisions and verification in the
Frontend section of `docs/progress.md`. The user's public Google OAuth web
client ID must be authorized for the local frontend origin before live Google
sign-in works.

## Backend: upload and advanced RAG flow

The steps below describe the Python RAG backend. Continue them only when the
user asks for backend/RAG work. Frontend tasks are tracked separately above.

### Frontend integration API slices

1. Verify Google ID tokens server-side against the configured web client ID,
   create or link a verified account, and return the app's short-lived bearer
   token. Apply additive identity migration `0007`.
2. Persist chat turns for display even while long-term Mem0 memory is disabled;
   expose owner-scoped message history and preserve answer citations. Apply
   additive migration `0008`.
3. Allow the configured local frontend origin through CORS while keeping bearer
   authorization and existing owner checks on every protected route.

### Backend implementation brief

Reuse our working PDF loading, chunking, embedding, Qdrant indexing and answer
code. Connect it to an upload API and BullMQ worker, then add the advanced
retrieval techniques from [this GitHub repository](https://github.com/piyushgarg-dev/advance-rag-pipeline/tree/3b8528262f3cb21087c626bbe6b119b7e101dcf0).

Finish the BullMQ upload, worker, status and recovery section before resuming
advanced retrieval. A7 chat-scoped direct retrieval is implemented. The user
has deferred B1, the generic uploaded-document baseline, to the to-do list. Its
first run returned no hits for three resume questions, so when resumed, confirm
the selected chat has the resume before drawing conclusions. B2a is implemented
in code: the indexing worker samples bounded PDF text, asks the configured LLM
for a short topic description, and stores it in PostgreSQL with a status. Apply
migration 0004 before using the updated worker. Offline tests cover bounded
sampling, validated generation, ready-description reuse and failure handling;
the full local suite and Ruff pass. Live provider/worker verification remains
open. B2 query rewriting is next; use authorized descriptions as bounded chat
context, validate the rewrite, and fall back to the original question when
needed.
The shared LLM invocation boundary records operational metadata in the
PostgreSQL `llm_calls` table. It stores prompt name/version rather than rendered
prompt content, plus provider/model, available workflow links, token counts,
latency and outcome. Offline tests and Ruff pass. Apply migration 0005 before
expecting persistent call logs; live provider usage capture remains to be
observed.

The user subsequently authorized completing all six codebase-improvement slices
together, including full verification. That authorization applies to the cleanup
plan. Progress and remaining acceptance checks are recorded in docs/progress.md.

**Teach and implement one small step at a time:**

Explain it → implement it → walk through the result → review with me
before moving to the next step. Do not implement this whole file in one session.
Complete routine work within the agreed step without repeatedly asking permission.
When the user asks what is next, explain the next small slice and wait for their
instruction to implement. First discuss what it solves, why it is needed and how
it fits. Write test cases and run verification when the user asks. Commit only
when explicitly requested; keep acceptance unverified until checks actually pass.
At each agreed documentation checkpoint, update docs/progress.md and any changed
task requirements here. See progress.md for current status.
Use services/documents/indexing.py and its explicit index_policy_pdf and
index_uploaded_pdf names when continuing.

Read [AGENTS.md](AGENTS.md) and [progress](docs/progress.md) at session startup.
Read [architecture](docs/architecture.md) before structural/API work.
This file explains the flow; progress.md remains the only completion tracker.
Use the existing layered design and shared services. Reuse and move working code
where needed; do not rewrite the indexing pipeline or turn the learning flow
into a large unrelated refactor. Check actual code before starting a step.

### Flow 1: upload a PDF and index it automatically

We already have load → chunk → embed → Qdrant. Now connect that code:

```text
Upload PDF through an API
          ↓
Save PDF on disk
          ↓
Add an indexing job to BullMQ / Redis
          ↓
A separate worker picks up the job
          ↓
Worker calls our existing indexing code
          ↓
Load → chunk → embed → save in Qdrant
          ↓
Job becomes completed or failed
```

### Step 1: create the PDF upload route

Use the implemented `POST /upload-document` route in FastAPI. Receive one PDF, validate it and save it
in durable storage with a server-generated document ID and safe path.

**Check:** upload a valid PDF and verify the saved document. Reject invalid,
empty and oversized files. A filename or MIME type alone is not PDF validation.
Explain that this first step saves a document; it does not queue or index it yet.

### Step 2: connect BullMQ with local Redis

Add local Redis through Compose and the official Python BullMQ client after
checking current official APIs and package compatibility. Explain a producer
(adds jobs), queue (holds jobs) and worker (processes jobs).

**Check:** add a small test job and verify that it appears in the queue. Preserve
existing Qdrant data and Docker volumes. Close connections cleanly.

### Step 3: connect the upload route to the queue

After saving the PDF, enqueue its internal document ID. Return the document ID
and job ID with HTTP 202 only after enqueue succeeds.

**Check:** upload a PDF and find its queued job. If Redis/enqueue fails, return
a safe failure and handle the saved file/record through cleanup or documented
recovery. HTTP 202 means queued, not indexed.

### Step 4: create the indexing worker

Run a separate Python worker. It receives the document ID, resolves the stored
PDF and calls our existing load/chunk/embed/index workflow through a shared
service. The API and worker must see the same durable file storage.

**Check:** one queued upload produces real chunks in Qdrant. Reprocessing the
same document/job must not duplicate chunks. Preserve source/page metadata and
deterministic IDs. Set explicit operational retry/backoff limits and show safe
failure behavior. Keep CPU embedding work out of the API request handler.

### Step 5: create the job-status route

Create `GET /jobs/{id}` so the uploader can see waiting, running, completed or
failed status. Use a documented mapping from BullMQ states.

The route and offline tests are written. The user reports the local status flow
works. Recovery now distinguishes absent, pending and finished jobs; repeat
indexing, safe failures and ownership have offline coverage. The local BullMQ
section is ready for review. Automatic retention and cleanup remain future
production lifecycle work. See progress.md for verification evidence.

**Check:** cover pending, completed, failed and missing/expired jobs. Enforce
ownership for upload/document/job access and return safe errors without server
paths or raw exceptions. Demo employee/role selection is not authentication.
Document retention and file cleanup behavior.

### Step 6: verify the complete upload flow

Upload one PDF → wait for its worker job → confirm completion → retrieve
information from that PDF using our existing retrieval code.

**Check:** record observed integration results, including duplicate delivery and
worker failure behavior. A mocked result alone does not prove the live flow.

### Flow 2: search using advanced retrieval

Our current search:

```text
Question → embed → Qdrant search → chunks → answer
```

The advanced search we want:

```text
Original question
       ↓
Generate different search texts
       ↓
Embed each search text
       ↓
Search Qdrant with each vector
       ↓
Combine retrieved chunks using RRF
       ↓
Original question + selected real chunks
       ↓
Generate and validate the answer
```

A question searches existing document vectors. It does not load, chunk or index
the PDF again. Keep existing input checks and backend access restrictions around
this flow. Before changing retrieval, record original-query results for a
small, fixed question set relevant to one uploaded-document chat so each
strategy can be compared fairly.

### Step 7: query rewriting

Make the question clearer without changing its meaning. This is one general
rewriting behavior for all chats; do not hardcode a subject such as science,
resumes or company policy into the system prompt. A chat may contain a book,
several unrelated documents, or a file whose name gives no useful clue about
its contents.

The B2a groundwork stores a very short topic description on each upload's
PostgreSQL row. The row already links the description to its document, owner and
chat. The worker chooses a bounded sample from across extracted PDF text and
asks the configured LLM for a short description; headings or document structure
may be absent, so sampling must work without them. This description is only a
topic hint for rewriting, never answer evidence. Searchable PDF chunks remain
in Qdrant. Description generation failure must not prevent PDF indexing.

For each rewrite, fetch only ready descriptions for documents in the requested
chat that belongs to the authenticated user. Pass the original question and a
strictly bounded description context to the rewrite model. The general prompt
should preserve intent and important names, dates and constraints; use the
descriptions only to clarify likely terminology; and never add unsupported
facts. Do not send full PDFs or full document summaries on every question. If
there are more descriptions than fit, include only those that fit the context
budget; relevance-based selection can be considered after a simple capped first
version is evaluated. If no usable descriptions exist, rewrite from the
question alone.

Example: “unused leaves next yr?” → “Can unused annual leave carry forward into
next year?” A chat about an introductory science book could instead use its
stored topic hint to clarify “what does it say about cells?” without changing
the system prompt for that chat.

**Implementation slices:**

1. Load authorized, ready document descriptions by owner and chat, and enforce
   a small context budget. PostgreSQL is the metadata source; do not search the
   summary as if it were a Qdrant evidence chunk.
2. Add a topic-independent ChatPromptTemplate and bounded Pydantic rewrite
   output. Preserve the user's intent and constraints; reject empty, malformed
   or excessively long rewrites.
3. Integrate rewriting immediately before uploaded-document retrieval. Search
   with the validated rewrite while retaining existing owner/chat Qdrant
   filters. On model or validation failure, search with the original question.
   Keep the original question for the final answer, which must use real chunks.
4. Compare original-query and rewritten-query retrieval using chunk IDs,
   sources, pages, scores and latency. Do not make rewriting the default until
   results are reviewed. B1's earlier baseline remains deferred and must not be
   described as complete evidence for this comparison.

**Check:** use ChatPromptTemplate and validated Pydantic output. Verify that
descriptions from another user's chat cannot enter the prompt, that context and
rewrite lengths are bounded, and that missing descriptions or malformed/failed
rewrites safely fall back to the original query. Compare rewritten retrieval
with the original before moving to step 8.

### Step 8: step-back question

Generate a broader question to find useful background.

Example: “What are the annual leave carry-forward rules?”

Implemented in code (opt-in `use_step_back=False`, `method="json_schema"`)
with `company-rag compare-step-back --chat-id <id> --questions-file <path>`.
7 offline tests (`tests/test_step_back.py`) and Ruff pass; user confirmed live
run works after switching to `json_schema`.

**Check:** retrieve its real chunks and compare them with original-query results.
Broader background must not replace specific policy limits or requirements.

### Step 9: subquestions

Split a question containing several parts into focused questions.

Example: “Can I carry leave forward and how much?” becomes “Is carry-forward
allowed?” and “What is the maximum?”

Implemented in code (opt-in `retrieve_chat_documents_by_subquestions`,
`method="json_schema"` with bounded `topic_hints`) with
`company-rag compare-subquestions --chat-id <id> --questions-file <path>`.
User confirmed live multi-part run works (`evals/questions/questions_subquestions.json`);
6 offline tests (`tests/test_subquestions.py`) and Ruff pass.

**Check:** generate a bounded number of distinct questions, remove empty or
duplicate variants, retrieve each and preserve chunk IDs and source/page metadata.

### Step 10: HyDE

Generate an imaginary answer passage, embed it and use that vector to find
similar real document passages. This searches using document-like wording.

Implemented in code (opt-in `retrieve_chat_documents_with_hyde`,
`method="json_schema"` with bounded `topic_hints`) with
`company-rag compare-hyde --chat-id <id> --questions-file <path>`. Live
`compare-hyde` succeeded 6/6 on `Q01`–`Q06` (`Q04`: 0 -> 5 offer-letter hits;
`Q01`: 1 -> 10 with resume hits); 6 offline tests (`tests/test_hyde.py`) and
Ruff pass.

**Check:** compare its retrieved real chunks with the baseline. The imaginary
passage is only a search aid: never index it as policy content, cite it or pass
it into the final answer as real evidence. Do not present invented policy facts.

### Step 11: multiple searches

Combine the techniques: search using the original question and selected rewritten,
step-back, subquestion and HyDE texts. Each search returns its own ranked chunks.

Implemented in code (opt-in `retrieve_chat_documents_multi_search`,
`search_chat_documents_batch`, and `POST /documents/{chat_id}/multi-search`)
with concurrent bounded variant generation, single-batch `embed_documents`,
and preserved owner/chat Qdrant filters. 4 offline tests
(`tests/test_multi_search.py`) and Ruff pass; user confirmed live run works on
chat `852be93d-8545-4285-9ba4-76e14250daeb`.

**Check:** batch compatible embeddings and bound variants, concurrency and hits
per search. Keep labels showing which search found each chunk. Preserve document
access restrictions and use the same compatible embedding model as the index.

### Step 12: combine results with RRF

Merge the ranked lists by stable chunk ID. Chunks ranking well across several
searches tend to rise in the final list. RRF adds `1 / (rrf_k + rank)` for each
list containing a chunk, using one-based ranks.

Implemented in code (`services/retrieval/fusion.py` `fuse_search_results`,
`retrieve_chat_documents_rrf`, and opt-in `POST /documents/{chat_id}/rrf-search`).
4 offline tests (`tests/test_rrf.py`) and Ruff pass; user reports live run
works.

**Check:** test fusion arithmetic, repeated chunk IDs, empty lists, deterministic
ties and final result limits. Preserve real text and source/page citations.
RRF combines rankings; it is not a separate model checking factual correctness.

### Step 13: connect advanced retrieval to the final answer

Pass the selected real chunks and the original question into our existing
structured answer code. Keep schema, citation and applicable output checks before
display; return the existing insufficient-evidence response when appropriate.

Implemented in code (`generate_answer_from_chunks` in `services/policy_service.py`,
`answer_chat_documents_with_rrf`, and opt-in `POST /documents/{chat_id}/answer`).
3 offline tests (`tests/test_chat_rrf_answer.py`) and Ruff pass; user reports
live run works. Formal side-by-side latency/usage/quality comparison remains
open.

**Check:** verify the actual service/CLI answer path uses the selected strategy.
Compare original and advanced retrieval on the same questions: evidence relevance,
answer support, citations, latency and model usage/cost when available. Do not
change the query-generation strategy merely because helper functions run.

### Default chunk reranking with Qwen3-Rerank

Use `qwen3-rerank` as the final ordering stage for direct document retrieval and
chat answers. Keep the selected answer model unchanged. Reranking receives the
user's question and only the already retrieved, owner/chat-scoped chunk text;
it reorders those same chunks and preserves their IDs, source/page data, vector
scores, and RRF metadata. Reuse the existing Qwen API key and regional host.
If the service is unavailable or returns invalid positions, retain the prior
vector/RRF order so retrieval remains available.

The opt-in `multi-search` and `rrf-search` inspection endpoints continue to
show their raw strategy/fusion ordering. The direct `/retrieve` endpoint and
`/answer` endpoint use the reranker by default.

**Check:** validate returned chunk indices and preserve real chunk citations.
Do not send PDF text outside the configured Qwen provider. The answer model
must remain unchanged.

The GitHub repository defines advanced retrieval in `retrieveChunks()`, but its
worker calls the basic `answerQuery()` instead. Our implementation must connect
the advanced functions to the actual answer flow.

### Flow 3: add chat memory (PostgreSQL STM + Mem0 LTM)

Add conversation memory using **PostgreSQL** for short-term message history
(STM) and **Mem0 (`mem0ai`)** backed by a dedicated **Qdrant** collection for
long-term user memory (LTM). Do not hand-roll custom LTM extraction,
deduplication, or eviction when Mem0 provides it. Never mix memories with
uploaded PDF chunks or cite memories as document evidence.

```text
User message (owner_id, chat_id)
          ↓
Load recent chat messages from PostgreSQL (STM)
Search user memories in Mem0 / Qdrant (LTM, scoped by user_id=owner_id)
Search real document chunks in Qdrant (RAG)
          ↓
Generate and validate answer (cite PDF chunks only)
          ↓
Save turn to PostgreSQL + store durable facts via Mem0
```

### Step 14: check `mem0ai` compatibility and add memory settings

Verify `mem0ai` compatibility with Python 3.12 and the installed
`qdrant-client`, `langchain-*`, and embedding packages before adding it.
Add `MemorySettings` to `core/config.py` (collection name, enabled flag,
history window) reusing `QDRANT_URL`, `EMBEDDING_MODEL`,
`EMBEDDING_DIMENSIONS`, and configured `AI_PROVIDER` credentials.

**Check:** confirm resolved dependency versions, separate Qdrant collection
name (e.g., `user_memories`), and no hardcoded keys or endpoints.

### Step 15: wrap Mem0 in a thin memory service

Create a dedicated memory service (e.g., `services/memory/`) wrapping
`Memory.from_config` with `add_memory`, `search_memories`, and safe fallback
on failure so a memory outage never breaks chat or retrieval.

**Check:** scope every Mem0 call by `user_id=owner_id` (and optional `run_id=chat_id`),
never log memory contents or prompts, and keep offline tests mocked.

### Step 16: add PostgreSQL short-term memory (STM)

Add a `messages` table (with an additive Alembic migration) and an
owner/chat-scoped repository to save user/assistant turns and load the most
recent `N` messages per chat.

**Check:** enforce ownership on read/write, keep bounds on loaded history, and
preserve existing database rows and migrations.

### Step 17: integrate STM and Mem0 LTM into chat answers

Connect STM and Mem0 LTM to the opt-in chat answer flow while keeping memories
separate from cited PDF evidence. Optionally evaluate background `memory.add`
(e.g., via worker) and Neo4j/episodic/prefetching enhancements only after the
basic flow is verified.

**Check:** verify that another user's memories or messages cannot enter a
prompt, that PDF citations still reference only real retrieved chunks, and that
answers still work when Mem0 is disabled or fails.

### Backend notes for the implementing agent

- Reuse Python 3.12, uv, existing local embeddings, Qdrant, configured Gemini/Qwen
  and environment-supplied model IDs. Do not copy the mentor's OpenAI setup or
  chunk defaults unnecessarily.
- Controllers handle HTTP, services coordinate workflows, repositories handle
  persistence and Pydantic models define contracts. API/CLI/worker reuse services.
  Follow the existing migration prerequisites in progress.md in small slices.
- Queue internal document IDs, not PDF bytes, caller paths or credentials. Resolve
  files on the server. Preserve authorization, provenance and deterministic IDs.
- No query queue, UI, cloud deployment, SQL expansion, CrossEncoder or LangGraph
  implementation as part of these steps. Queue retries are ingestion retries.
- Preserve unrelated work, secrets, private PDFs, employee fixtures and the paused
  weather exercise. Commit only when explicitly asked; do not push unless requested.
  Never log prompts, credentials, balances or raw errors.
- Mock external APIs in unit tests. Separate live integration evidence from
  offline tests. When the user requests verification, run `uv sync`, `uv run pytest`,
  `uv run ruff check .` and `uv run ruff format --check .`; report real failures, including the known
  formatting failure in `scripts/learning/tool_calling_exercise.py` without changing it.
- At the end of each agreed step, explain what changed, how to use it and what
  passed/failed. Update docs/progress.md and any changed requirements in task.md; mirror milestone changes
  in the linked Notion tracker. Mark acceptance complete only with evidence.
