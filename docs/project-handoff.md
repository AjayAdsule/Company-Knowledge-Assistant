# Resume this project

> Current handoff, reviewed 2026-12-16. Start with the progress tracker.

1. Read [progress.md](progress.md) for completed work, open acceptance and next tasks.
2. Read [README.md](README.md) for the documentation map and [architecture.md](architecture.md) for the target backend layers.
3. Inspect Git status and current code before editing; preserve unrelated work.

## Where we are

Policy PDFs are indexed and queryable. Five policies produced 33 stable points.
The six-case policy regression passed. Protected CSV leave tools and their
ToolMessage answer flow are implemented; the latest full flow is tested offline,
with live conversational verification pending. See [tool.md](tool.md).

## User's current direction

Finish documentation organization and synchronize the Notion tracker, then
prioritize a clean controller/service/repository/model structure before FastAPI
upload routes and Python BullMQ/Redis ingestion workers. The folders currently
contain package scaffolding only; existing runtime modules have not migrated.
No API/queue dependency or service was added during the structure/docs step.

Next implementation task: **A1 in [progress.md](progress.md)**, followed by the
reusable single-document ingestion service and the upload/job lifecycle. Keep
API and worker callers on shared services. Explain purpose, problem solved,
source location and a concrete example for important concepts.

## Verification and limits

Last application check: 270 tests passed, sync and lint passed. Full formatting
flags the paused weather exercise; source/test formatting passes. Never run paid
model calls inside unit tests or commit credentials/private documents. Demo
employee selection is not authentication. Scope classification is not access
control. Citation membership is not proof of factual support.

## Earlier evidence

The former long handoff is preserved in
[the historical session record](archive/project-handoff-before-wiki-2026-12-16.md).
Baseline results and learning notes remain in their original files. Their old
next-step statements are history; current task order is only in progress.md.
