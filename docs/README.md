# Company Knowledge Assistant documentation

This is the documentation home. Start with the roadmap, then follow the flow
that matches the work you are doing.

## Start here

| Need | Page |
| --- | --- |
| Current status and next task | [Progress tracker](progress.md) |
| Resume a session | [Progress tracker](progress.md) and [task instructions](../task.md) |
| System boundaries | [Architecture](architecture.md) |
| Old filename lookup | [File map](file-map.md) |
| Run the project | [Project README](../README.md) |

## Application flows

These pages explain how data moves through the application.

| Flow | Description |
| --- | --- |
| [System flow](flows/system-flow.md) | PDF indexing, question answering and protected tools |
| [Upload flow](flows/upload-flow.md) | Upload validation, local storage and the future queue boundary |
| [Tool call flow](flows/tool-call-flow.md) | Tool selection, authorization, ToolMessage and checked output |

## Components

Each component page explains its purpose, source files, flow, inputs and outputs,
validation, examples, limits and current status.

| Component | Page |
| --- | --- |
| Models and contracts | [models](components/models.md) |
| PDF loading | [pdf-loading](components/pdf-loading.md) |
| Chunking | [chunking](components/chunking.md) |
| Embeddings | [embeddings](components/embeddings.md) |
| Indexing and Qdrant | [indexing](components/indexing.md) |
| Input and scope guardrails | [input-guardrails](components/input-guardrails.md) |
| Retrieval | [retrieval](components/retrieval.md) |
| Prompts and answers | [prompting-and-answers](components/prompting-and-answers.md) |
| Ingestion queue connection | [queue guide](components/ingestion-queue.md) |
| Local database containers | [local databases](components/local-databases.md) |
| Authentication and ownership | [authentication](components/authentication.md) |
| Authorization and sessions | [authorization-and-sessions](components/authorization-and-sessions.md) |
| Tool calling | [tool-calling](components/tool-calling.md) |
| Logging | [logging](components/logging.md) |

## Reference evidence

These pages record observed outputs and learning history. They do not define the
current roadmap.

| Reference | Page |
| --- | --- |
| Manual answer cases | [baseline results](reference/baseline-results.md) |
| Vector inspection and retrieval notes | [learning notes](reference/learning-notes.md) |
| Earlier guardrail explanation | [input guardrail notes](reference/input-guardrail-notes.md) |
| Earlier authorization explanation | [authorization notes](reference/authorization-notes.md) |
| Tool-calling history | [tool-calling history](reference/tool-calling-history.md) |
Only [progress.md](progress.md) is the active roadmap.
