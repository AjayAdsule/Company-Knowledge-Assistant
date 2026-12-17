# Resume this project

> Current handoff, reviewed 2026-12-17. Start with the progress tracker.

1. Read [progress.md](progress.md) for completed work, open acceptance and next tasks.
2. Read [README.md](README.md) for the documentation map and [architecture.md](architecture.md) for the target backend layers.
3. Inspect Git status and current code before editing; preserve unrelated work.
4. Use [the agent task brief](../task.md) for the complete flow and implementation
   expectations; the progress tracker still owns task order and completion.

## Where we are

Policy PDFs are indexed and queryable. Five policies produced 33 stable points.
The six-case policy regression passed. Protected CSV leave tools and their
ToolMessage answer flow are implemented; the latest full flow is tested offline,
with live conversational verification pending. See [tool.md](tool.md).

## User's current direction

Teach and implement **one small checkpoint at a time**, not the whole pipeline
in one session. Explain why it is needed, where it fits, inputs/outputs and a
concrete example; implement the slice, verify it and walk through the result
before continuing with the user. Preserve the paused learning exercise.

**Completed through A2.** The shared ingestion service indexes a selected local
PDF or processes a batch. See [the indexing wiki](wiki/indexing.md). Repositories
own local policy resolution, CSV reads and Qdrant. The CLI delegates workflows
to services. Models remain in models/.

**Pre-API cleanup complete.** Run `uv run company-rag --help` for the unified
commands. Use `scripts/learning/inspect_pdf.py` for PDF previews. The old
module commands and compatibility imports have been removed.

**Next is A3a** when requested. Check package compatibility, then add the FastAPI app
factory and GET /health. Upload, durable storage, authorization, BullMQ/Redis,
worker and status endpoints are still pending.

After upload acceptance (A7), follow B1–B7 for baseline, rewriting, step-back,
decomposition, HyDE, RRF and answer integration, one strategy at a time. Mentor
code review is complete, not implementation: its worker uses `answerQuery()`;
advanced `retrieveChunks()` is not wired into that answer path. HyDE text is a
search aid only; final answers use real chunks and the original question. Keep
configured Gemini/Qwen, existing embeddings, provenance and guardrails. No query
queue, UI, SQL, reranker or LangGraph expansion in these steps.

## Verification and limits

Cleanup verification: 297 offline tests passed, sync and lint passed.
Cached model and in-memory Qdrant gave 8 → 8 → 33 points for leave, repeat and batch. Full formatting
flags the paused weather exercise; source/test formatting passes. Never run paid
model calls inside unit tests or commit credentials/private documents. Demo
employee selection is not authentication. Scope classification is not access
control. Citation membership is not proof of factual support.

## Earlier evidence

The former long handoff is preserved in
[the historical session record](archive/project-handoff-before-wiki-2026-12-16.md).
Baseline results and learning notes remain in their original files. Their old
next-step statements are history; current task order is only in progress.md.
