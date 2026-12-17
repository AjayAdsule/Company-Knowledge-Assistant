# Resume this project

> Paused at user request on 2026-12-17. Resume with A5b after reading progress.md.

1. Read [progress.md](progress.md) for completed work, open acceptance and next tasks.
2. Read [README.md](README.md) for the documentation map and [architecture.md](architecture.md) for the target backend layers.
3. Inspect Git status and current code before editing; preserve unrelated work.
4. Use [the agent task brief](../task.md) for the complete flow and implementation
   expectations; the progress tracker still owns task order and completion.

## Where we are

Policy PDFs are indexed and queryable. Five policies produced 33 stable points.
The six-case policy regression passed. Protected CSV leave tools and their
ToolMessage answer flow are implemented; the latest full flow is tested offline,
with live conversational verification pending. See [tool call flow](flows/tool-call-flow.md).

## User's current direction

Teach and implement **one small checkpoint at a time**, not the whole pipeline
in one session. Explain why it is needed, where it fits, inputs/outputs and a
concrete example; implement the slice, verify it and walk through the result
before continuing with the user. Preserve the paused learning exercise.

**Completed through A2.** The shared ingestion service indexes a selected local
PDF or processes a batch. See [the indexing guide](components/indexing.md). Repositories
own local policy resolution, CSV reads and Qdrant. The CLI delegates workflows
to services. SQLAlchemy models remain in models/; Pydantic contracts now live in schemas/.

**Pre-API cleanup complete.** Run `uv run company-rag --help` for the unified
commands. Use `scripts/learning/inspect_pdf.py` for PDF previews. The old
module commands and compatibility imports have been removed.

**A3a, A3b and A4 storage/authentication are complete locally.** The user
explicitly authorized PostgreSQL user accounts now. Docker PostgreSQL, Alembic,
Argon2 registration/login and JWT verification are implemented. Uploads require
login, persist ownership and return HTTP 201 (stored). Owner-only metadata is at
GET /documents/{id}. See [authentication setup](components/authentication.md).
309 offline tests and live Docker PostgreSQL auth/upload-owner checks passed.
Use docker compose up -d for PostgreSQL (localhost:5433) and Qdrant (localhost:6333).
Both are running; Qdrant retains its 33 policy points through an ignored local
volume override. Fresh clones get their own volumes. Secrets are in ignored .env.
A5a is complete: Redis is running, BullMQ connection lifecycle and a real diagnostic
job are verified. Run `uv run company-rag queue-check`. 315 offline tests pass.
**Resume at A5b: upload enqueue handoff.** Authenticate → validate PDF → save
file and owner → enqueue internal document ID → return document ID and job ID.
Return HTTP 202 only after enqueue succeeds; define cleanup/recovery for Redis
failure and verify the uploaded document has a waiting job. A5c then adds the
separate indexing worker. A5b has been explained but no code has been written.
The user requested a break and separate commits for the completed work.
Minimum password length is now 8 (maximum 128). Google sign-in remains future work;
accounts are independent of the fictional employee/demo role system.

After upload acceptance (A7), follow B1–B7 for baseline, rewriting, step-back,
decomposition, HyDE, RRF and answer integration, one strategy at a time. Mentor
code review is complete, not implementation: its worker uses `answerQuery()`;
advanced `retrieveChunks()` is not wired into that answer path. HyDE text is a
search aid only; final answers use real chunks and the original question. Keep
configured Gemini/Qwen, existing embeddings, provenance and guardrails. No query
queue, UI, SQL, reranker or LangGraph expansion in these steps.

## Verification and limits

Latest verification: 315 offline tests passed, sync and lint passed.
Cached model and in-memory Qdrant gave 8 → 8 → 33 points for leave, repeat and batch. Full formatting
flags the paused weather exercise; source/test formatting passes. Never run paid
model calls inside unit tests or commit credentials/private documents. Demo
employee selection is not authentication. Scope classification is not access
control. Citation membership is not proof of factual support.

## Earlier evidence

Baseline results and learning notes remain in their original files. Their old
next-step statements are history; current task order is only in progress.md.
