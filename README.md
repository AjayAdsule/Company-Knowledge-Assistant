# Advanced RAG Company Assistant

**Documentation:** [Wiki home](docs/README.md) · [Current progress and next tasks](docs/progress.md) · [Backend architecture](docs/architecture.md)

An advanced retrieval-augmented generation (RAG) assistant for answering
company-policy questions from local PDFs, with source citations and guarded
retrieval. It also includes protected account and document-upload API flows,
plus a fictional leave-balance tool for development. Gemini and Qwen are
supported through configurable model settings.

The project currently has two separate CLI flows:

- **Policy questions:** retrieve relevant PDF passages from local Qdrant and
  generate a structured answer with source/page citations.
- **Personal leave balances:** let the model request a narrowly scoped tool,
  enforce permissions in Python, read a fictional CSV record, and return checked
  data or a checked conversational answer.

These flows are developed incrementally. They are not yet combined into one
router or exposed through an API. Demo employee selection is not authentication.

## Current capabilities

| Area | Implemented behavior |
| --- | --- |
| PDF ingestion | Extract text with pypdf; retain source and zero-based page metadata. No OCR. |
| Chunking | RecursiveCharacterTextSplitter with 250-character chunks and a target overlap of 40. |
| Local embeddings | Configurable Hugging Face model, CPU inference and normalized vectors. |
| Vector storage | Local Qdrant, a separate `company_policies` collection, 384-dimensional cosine vectors and UUID5 chunk IDs. |
| Repeat indexing | Upsert unchanged chunks with stable IDs, preserving existing unrelated collections. |
| Retrieval | Embed the question using the same model and retrieve up to three nearest chunks. |
| Policy screening | Pydantic type/length validation and a separately configured scope/injection classifier before retrieval. |
| Policy answers | ChatPromptTemplate, structured Pydantic output and exact retrieved source/page citation checks. |
| Leave permissions | Employees may read their own leave records; HR may read all leave records through the backend reader. |
| Own-balance tool | Model arguments cannot supply an employee ID or role; the tool uses backend-supplied context. Even HR's own-balance tool reads only their own record. |
| Tool conversation | Preserve model history and call ID, return a matching ToolMessage, and check the final answer against the authorized balance. |
| Diagnostics | Colored terminal logs for model invocation start/return/failure, duration and safe error metadata. |

## Architecture and request flows

The policy question flow below shows the planned advanced retrieval steps. Step-back,
query rewriting, and HyDE expansion are not connected to the current answer path yet.

```mermaid
flowchart TD
    PDF["Local policy PDFs"] --> Load["Load and chunk documents"]
    Load --> Embed["Create local embeddings"]
    Embed --> Store[("Qdrant policy collection")]
    Question["Policy question"] --> Guard["Validate and screen question"]
    Guard --> Expand["Planned: rewrite, step-back and HyDE queries"]
    Expand --> Search["Retrieve evidence for each query"]
    Store --> Search
    Search --> Merge["Combine and deduplicate results"]
    Merge --> Prompt["Build evidence context"]
    Prompt --> LLM["Gemini or Qwen"]
    LLM --> Check["Validate answer and citations"]
    Check --> Answer["Structured policy answer"]
```

The leave-balance flow reads fictional records and applies backend permissions.

```mermaid
flowchart TD
    Demo["Demo employee ID"] --> Session["Resolve CSV identity and role"]
    Session --> Select["Model selects own-balance tool"]
    Question["Personal balance question"] --> Select
    Select --> Validate["Validate tool name, arguments and call ID"]
    Validate --> Permission["Check backend permission"]
    Permission --> Read["Read authorized CSV balance"]
    Read --> Message["Return matching ToolMessage"]
    Message --> Final["Model produces structured answer"]
    Final --> Verify["Check answer against authorized data"]
    Verify --> Display["Display checked answer"]
```

See the [architecture guide](docs/architecture.md) for backend and ingestion details.

## Technology stack

| Purpose | Current implementation |
| --- | --- |
| Runtime and packaging | Python 3.12, uv, src layout, pyproject.toml and uv.lock |
| Model interfaces | langchain-core, langchain-google-genai and langchain-openai for Qwen's compatible endpoint |
| PDF processing | pypdf and langchain-text-splitters |
| Embeddings | langchain-huggingface and sentence-transformers |
| Vector database | Local Qdrant through qdrant-client directly |
| Configuration and schemas | pydantic-settings and Pydantic |
| Verification | pytest and Ruff |

Exact resolved dependencies are recorded in [uv.lock](uv.lock).

## Local setup

### 1. Install the project environment

Prerequisites: Python 3.12, uv, and Docker with Compose. Both PostgreSQL and
Qdrant are provisioned by this repository’s compose.yaml.

From a checkout's repository root:

```bash
uv sync
cp -n .env.example .env
```

Copy the environment template only when creating a new local `.env`; preserve
existing credentials and settings when resuming. All commands below run from the
repository root because settings load `.env` from the working directory.

### 2. Configure models

Fill in the existing [.env.example](.env.example) template locally. Chat model
IDs have no guessed defaults: choose IDs available to your account and region
with the tool/function-calling support required by the command you run.

| Variable | Purpose |
| --- | --- |
| `AI_PROVIDER` | Main model provider: `gemini` or `qwen`. |
| `GEMINI_ENABLED` | Setting `false` overrides the main provider selection to Qwen; it does not implement automatic quota failover. |
| `GOOGLE_API_KEY`, `GEMINI_MODEL` | Required when the selected model uses Gemini. |
| `DASHSCOPE_API_KEY`, `QWEN_MODEL`, `QWEN_BASE_URL` | Required when the selected model uses Qwen. Use your regional Model Studio HTTPS compatible endpoint. |
| `GUARDRAIL_PROVIDER`, `GUARDRAIL_MODEL` | Separate policy scope/injection classifier provider and model. It reuses that provider's credentials. |
| `EMBEDDING_MODEL` | Local embedding model ID, independent of the chat provider. The template uses `sentence-transformers/all-MiniLM-L6-v2`. |
| `MAX_QUESTION_LENGTH` | Maximum question characters after trimming; default 2000. |
| `JUDGE_MODEL` | Reserved for a later phase; no judge runs today. |

For Qwen main-model calls, set `AI_PROVIDER=qwen` and fill the three Qwen fields.
To disable Gemini, also set `GEMINI_ENABLED=false`. For Gemini main-model calls,
set `AI_PROVIDER=gemini`, `GEMINI_ENABLED=true` and fill the Gemini fields.

Credentials are required for the provider used by each operation. For example,
a Gemini answer model plus a Qwen classifier needs both providers configured.
The template selects Qwen for the classifier; configure it deliberately. A
Gemini classifier is blocked when Gemini is disabled. The leave-tool commands do
not require classifier or embedding settings.

The current Qdrant collection is configured for **384-dimensional** embeddings.
Use the same embedding model for indexing and retrieval. Matching dimensions
alone do not make two models interchangeable. The first embedding run may
download model files; subsequent embedding inference runs locally.

### 3. Provide local fictional data

Document and fixture contents are intentionally ignored by Git. A fresh checkout
contains directory placeholders, not the PDFs or employee CSV used in the demo.
Provide your own fictional learning data before running data-dependent commands.

```text
data/
├── policies/    # Text PDFs: leave, expenses, security, onboarding, remote work
├── forms/       # Local blank forms; no form-download tool is implemented yet
└── fixtures/
    └── employees.csv
```

The current leave demo needs these CSV columns:

```csv
employee_id,role,annual_remaining,sick_remaining
E002,employee,24,1
```

This is a minimal fictional example, not a fixed entitlement or required balance.
IDs must be unique strings; supported roles are `employee` and `hr`; remaining
days must be nonnegative integers. Full local fixtures can contain other columns,
but balance responses return only the requested ID, remaining days and source.

### 4. Start local databases

Set `POSTGRES_PASSWORD`, `DATABASE_URL` and `JWT_SECRET` in your local `.env`
following the [authentication guide](docs/components/authentication.md).
Then start both databases and apply the account migration:

```bash
docker compose up -d
uv run alembic upgrade head
```

Qdrant is at **http://localhost:6333**, with its [dashboard](http://localhost:6333/dashboard).
PostgreSQL binds to **localhost:5433**. Both use persistent named volumes.
Fresh clones create their own volumes; no other project or existing container is required.
The policy collection `company_policies` is populated by indexing your local PDFs.
Private PDFs are not included in Git, so a fresh database starts without policy content.

Use `docker compose stop` to stop the services while retaining data.
If another container already owns port 6333, stop it before starting this Qdrant.
To reuse existing Qdrant data safely, see [local database setup](docs/components/local-databases.md).

## Run the assistant

### Check model connectivity

```bash
uv run company-rag smoke
```

Makes one live request and reports the selected provider and configured model
ID. This checks connectivity, not retrieval or the complete tool round trip.

### Find a command or inspect a PDF

Use `uv run company-rag --help` to list commands. The old per-module entry
points have been retired. Add `--help` after a command for its arguments.

The following learning examples use the local security policy without writing
to Qdrant. The vector preview needs the configured embedding model.

```bash
uv run python scripts/learning/inspect_pdf.py pages
uv run python scripts/learning/inspect_pdf.py chunks
uv run python scripts/learning/inspect_pdf.py vectors
```

### Index one policy PDF

```bash
uv run company-rag index --document policies/leave_policy.pdf
```

Use an existing policy ID relative to `data/`. This reads only the selected
PDF. The final count covers the entire collection. See the [ingestion guide](docs/components/indexing.md).

### Index all policy PDFs

```bash
uv run company-rag index
```

Finds `data/policies/*.pdf`, loads/chunks/embeds each file, and writes points to
Qdrant. Prints per-file counts and the collection total. Repeating unchanged
indexing should keep the count stable. Changed text or chunk boundaries create
new IDs; stale-chunk deletion is not implemented.

Inspect one stored vector without modifying the collection:

```bash
uv run python scripts/inspect_qdrant.py
```

### Ask a policy question

```bash
uv run company-rag ask
```

For example, ask `What is the minimum password length?`.

The policy flow screens the question, retrieves evidence, requests an answer and
validates citations before printing JSON. Citation pages start at 1; stored page
indices start at 0. Example response from the fictional security policy:

The answer includes citations to the source document and page. Exact policy
content depends on the PDFs you provide locally.

To inspect the retrieved context and prepared prompt instead of requesting an
answer:

```bash
uv run company-rag prompt
```

Prompt preview still makes a live classifier request. The retrieval module also
has a fixed demonstration question:

```bash
uv run company-rag retrieve
```

### Ask for your fictional leave balance

```bash
uv run company-rag leave --demo-user E002
```

Ask: `How much annual leave do I have left?`

On a successful round trip, the CLI prints a checked sentence and source. Use
`--json` to inspect the structured result:

```bash
uv run company-rag leave --demo-user E002 --json
```

The sentence format is deliberately narrow: both remaining balances, singular or
plural day units, and no extra claims. A changed number, employee ID, source or
unsupported sentence causes validation failure. This version can reject a
paraphrase that would be acceptable to a human.

The earlier teaching commands remain available:

| Command | Behavior |
| --- | --- |
| `uv run company-rag session E002` | Resolve a demo ID and stored role; no model call. |
| `uv run company-rag balance --demo-user E002` | Read that user's balance with permission checks; no model call. |
| `uv run company-rag balance --demo-user E002 --target E001` | Check explicit cross-employee access; denied for the demo employee E002. |
| `uv run company-rag tool-preview --demo-user E002` | One model selection request; validate the proposal without executing it. |
| `uv run company-rag tool-execute --demo-user E002` | One selection request; execute at most once and return checked balance JSON. |

### Model calls and data flow

| Path | Normal successful model invocations |
| --- | --- |
| Provider smoke | 1 |
| Indexing / direct CSV balance lookup | 0 |
| Policy prompt preview / retrieval demo | 1 classifier request |
| Policy answer generation | 1 classifier + 1 answer request |
| Leave tool preview / execution | 1 selection request |
| Conversational leave tool answer | 1 selection + 1 final-answer request |

Rejected requests and missing evidence can stop a flow before later calls. There
are no retry loops. Live requests can incur provider charges. Policy passages
are sent to the answer provider; the conversational leave flow sends the validated
balance to the selected provider for its second request. API keys and dataset
contents must stay out of commits and diagnostic logs.

## Repository map

```text
src/company_rag/
├── cli.py                    # All company-rag subcommands
├── core/                     # Settings, logging and authorization
├── models/                   # SQLAlchemy database models
├── schemas/                  # Pydantic contracts
├── guardrails/               # Question validation, scope and citation checks
├── ingestion/                # PDF loading, chunking and local embeddings
├── repositories/             # Policy files, employee CSV and Qdrant
├── services/                 # Ingestion, retrieval, policy answers and leave reads
└── llm/                      # Provider setup, prompts and controlled tools

tests/                       # Offline tests with mocks and synthetic fixtures
docs/                        # Flow diagrams, learning notes and handoff
scripts/                     # Vector inspection and paused learning exercise
data/                        # Ignored local documents and fixtures
```

## Logging and troubleshooting

Model invocations log start, return/failure and elapsed milliseconds to stderr.
Terminal colors distinguish starts, returned responses, warnings and errors.
Redirected logs are plain; `NO_COLOR=1` or `TERM=dumb` disables colors. JSON and
answer output stay on stdout.

Errors report safe diagnostic facts such as exception type, HTTP status and
known provider code when available. Prompts, balances, credentials, raw provider
bodies and local-variable values are omitted. A returned invocation is not proof
that subsequent output validation passed.

| Symptom | What to check |
| --- | --- |
| Qdrant connection refused | Existing container status and localhost port 6333 mapping. |
| Missing PDF/CSV | Local files are not distributed with the repository; check paths and required columns. |
| Provider 404/model-not-found | Configured model ID, regional endpoint and account access. |
| Provider 400 | Model support for the requested tool/function-calling mode and endpoint compatibility. |
| Provider 429 | Provider quota/rate limits; the application does not retry automatically. |
| Structured-output error | Failure stage and whether the result satisfies the schema; no valid result is fabricated on error. |
| Own-balance answer rejected | Returned fields or sentence differ from the authorized tool result. |

## Development and verification

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Tests use mocks and temporary fictional records; unit tests make no live API
calls. The most recent implementation check passed **297 tests**, sync and lint.
Full formatting currently flags the pre-existing paused weather exercise at
`scripts/learning/tool_calling_exercise.py`; source/test formatting passes. That exercise
keeps its original logic and formatting with updated imports.

To format application source and tests:

```bash
uv run ruff format src tests
```

## Known limitations

- Policy PDFs and employee fixtures must be supplied locally. The sample leave
  record is fictional and is not an entitlement or policy statement.
- Citation checks confirm that cited pages were retrieved. They do not establish
  that every answer claim is correct or complete.
- Demo employee selection is not authentication. Use the API authentication
  flow for protected account and upload routes.
- Model availability, output quality and live calls depend on your provider,
  credentials and model configuration.

## Project guides

- [Application flows and file explanations](docs/flows/system-flow.md)
- [Tool round trip](docs/flows/tool-call-flow.md)
- [Component documentation](docs/README.md)
- [Manual baseline questions and results](docs/reference/baseline-results.md)
- [Indexing and retrieval learning notes](docs/reference/learning-notes.md)
- [Current checkpoint and session handoff](docs/project-handoff.md)

Contributor and assistant scope rules are in [AGENTS.md](AGENTS.md). This README
explains the application as it exists today; the guides retain the incremental
learning history and unfinished acceptance work.

For local PostgreSQL registration/login, JWT authentication and protected uploads, see [authentication setup](docs/components/authentication.md).

Redis for document ingestion is included in Compose. Verify its BullMQ connection
with `uv run company-rag queue-check`; see [queue guide](docs/components/ingestion-queue.md).
See the queue guide for current ingestion status.
