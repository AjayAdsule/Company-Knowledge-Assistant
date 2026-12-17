# Company Knowledge Assistant wiki

> Learn what each component does, find its source, and see the next project task.

## Start here

| Need | Page |
| --- | --- |
| What is complete, pending and next? | [Project progress tracker](progress.md) |
| Where did an old Python file move? | [Old and current filenames](file-map.md) |
| Resume a session | [Short handoff](project-handoff.md) |
| Run the application | [Project README](../README.md) |
| Controllers/services/repositories/models design | [Backend architecture](architecture.md) |
| External project checklist | [Notion task tracker](https://app.notion.com/p/434afd1cf09b81edb06dec25318a95ac) |

`progress.md` is the single local source of current task status. Notion mirrors
milestones and acceptance criteria. Topic pages explain behavior; historical
notes preserve evidence and must not override the current tracker.

## Component guides

Read in order for the policy pipeline, or jump directly to the topic you need.
Every topic follows: summary → purpose → source → flow → inputs/outputs/settings
→ example → failure modes → progress.

| Order | Topic | What you learn |
| --- | --- | --- |
| 0 | [Models and backend layers](wiki/models.md) | Upload responsibilities and canonical Pydantic contracts |
| 1 | [PDF loading](wiki/pdf-loading.md) | PDF text, Documents and page metadata |
| 2 | [Chunking](wiki/chunking.md) | Chunk size, overlap and metadata preservation |
| 3 | [Embeddings](wiki/embeddings.md) | Document/query vectors and model consistency |
| 4 | [Indexing](wiki/indexing.md) | Qdrant payloads, deterministic IDs and repeat runs |
| 5 | [Input guardrails](wiki/input-guardrails.md) | Local schema and policy scope/injection screening |
| 6 | [Retrieval](wiki/retrieval.md) | Similarity search and relevance limitations |
| 7 | [Prompts and answers](wiki/prompting-and-answers.md) | Context, structured answers and citations |
| 8 | [Authorization and sessions](wiki/authorization-and-sessions.md) | Trusted identity versus permissions and demo context |
| 9 | [Tool calling](wiki/tool-calling.md) | Factory, execution, call IDs and ToolMessage |
| 10 | [Logging](wiki/logging.md) | API invocation events, safe errors and terminal colors |
| 11 | [FastAPI and BullMQ](wiki/fastapi-and-queues.md) | Layered upload/job/worker design; not implemented yet |

## Current system at a glance

```mermaid
flowchart TD
    PDF["Policy PDFs"] --> Load["Load → chunk → embed"]
    Load --> DB[("Local Qdrant")]
    Question["Policy question"] --> Guard["Schema + classifier"]
    Guard --> Search["Embed query → retrieve"]
    DB --> Search
    Search --> Answer["Prompt → model → citation checks"]
    User["Demo user"] --> Tool["Own-balance tool selection"]
    Tool --> Auth["Backend permission check → CSV read"]
    Auth --> Round["ToolMessage → model → checked sentence"]
```

PDF indexing and personal-record tools are separate flows. A new question does
not re-index the PDFs. HTTP uploads, queue workers and combined routing are the
next planned work, not existing links in this diagram.

## Detailed reference and evidence

| Document | Role |
| --- | --- |
| [Tool round trip](tool.md) | Detailed implemented flow and function explanations |
| [Authorization guide](authorization.md) | Permission rules, examples and CSV read boundary |
| [Input guardrail reference](input-guardrails.md) | Classifier configuration and failure behavior |
| [Baseline results](baseline-results.md) | Six manual cases, earlier errors and regression outputs |
| [Learning notes](learning-notes.md) | Observed retrieval scores and vector inspection |
| [Tool-calling history](tool-calling.md) | Incremental tool exercises and logging decisions |
| [Flow reference](flow.md) | Earlier diagrams and file walkthroughs |
| [Historical handoff](archive/project-handoff-before-wiki-2026-12-16.md) | Preserved long session record |
| [Phase 00 verification](phase-00-verification.md) | Historical setup evidence |

## Documentation rules

Use short summaries and specific source/function names. Label features as planned,
implemented offline or verified live. Keep actual output separate from expected
examples. Update the tracker after a meaningful result; do not repeat full status
histories in each page. Never include credentials or private employee documents.
