> Historical session record. Current status: [progress tracker](../progress.md).

# Company Knowledge Assistant: progress and file-by-file guide

Latest steering: the user prioritized a clean layered backend structure before
FastAPI routes and selected BullMQ for ingestion jobs. See
[architecture.md](../architecture.md). Controllers/models/services/repositories,
ingestion/integrations/workers/core packages are scaffolded with __init__.py;
the existing working modules remain in place. Next is a tested migration into
those boundaries, then FastAPI routes and a Python BullMQ/Redis worker. This is
structure preparation, not a completed API or queue implementation. The earlier
wiki/Notion tracking request remains pending; no Notion edits were made in this
structure-first turn.

Last reviewed: 2026-12-16. This is the starting document for our next session.

For diagrams followed by file/function explanations, read [flow.md](../flow.md).

**Resumed on 2026-12-16:** the user explicitly requested the full tool-answer
code and a guide. Read [tool.md](../tool.md) for the complete current flow.
`tool_answer.py` now uses retained original messages/AIMessage and a matching
ToolMessage, executes once through existing authorization, makes the second
model call and validates the structured answer against the actual balance.
The CLI prints a checked sentence and source, with optional --json output.

This version deliberately requires an exact sentence format to reject changed
numbers or additional unsupported prose. It sends the authorized fictional
balance to the configured provider for the second call. The preview and direct
JSON execution commands retain their prior behavior. The weather exercise is
still paused and unchanged. Authentication, combined routing, PostgreSQL,
retries and agents remain deferred.

Next: have the user run `uv run python -m company_rag.tool_answer --demo-user E002`
and inspect the live result and two invocation logs. Offline verification passed
270 tests; no live round-trip request has been made by the assistant. Do not claim
the live conversation is verified until the user supplies its output.

## 1. Where we stopped

We can index all five policy PDFs, retrieve policy chunks, screen user questions
and generate structured answers with schema and citation checks. Two unchanged
indexing runs each reported 33 stored points.

**The user completed a six-question live regression round: five correct policy
answers with supporting citations and one insufficient-evidence abstention with
empty citations.** See [baseline-results.md](../baseline-results.md) for exact
questions, outputs, earlier errors and remaining run-metadata fields.

The user resumed and began independent backend authorization. A standalone
`UserContext` schema and `authorize_leave_read()` helper now exist in
`authorization.py`, with 22 offline permission tests. See
[authorization.md](../authorization.md) for purpose, examples and boundaries.
Employees may read their own leave records; HR may read all leave records.
`session.py` now completes the user's demo CSV lookup: `load_demo_user()` returns
the selected fixture ID and stored role. Its CLI defaults to the user's E002
demo choice or accepts an explicit ID. This is not authentication. There is no
authenticated-session resolver. `leave_balances.py` now provides
`get_leave_balance(user, target_id)`, calling authorization before opening its
CSV balance source and returning only validated remaining days plus provenance.
Its separate CLI uses demo identity and does not change policy answer generation.
`tools.py` now defines `create_leave_balance_tool(user)`, returning the
`get_my_leave_balance` tool. Its empty Pydantic input schema rejects extra fields;
the closure uses the backend user and always targets that user's own ID. It
calls the existing authorized reader. Thirteen local tests cover schema,
user isolation, HR own-record scope, invalid contexts and error propagation.
`tool_preview.py` now adds a separate model-binding/selection exercise. It binds
only the own-balance tool to the configured Gemini/Qwen model, validates one
proposed name with empty arguments, and displays checked selection metadata with
`executed=false`. It never invokes the tool or reads a balance. The demo identity
loader still reads the local fixture for ID/role. See
[tool-calling.md](../tool-calling.md) for the command and boundaries. The user verified
one live selection for E002: “How much annual leave do I have left?” produced
get_my_leave_balance with empty arguments and executed=false. No tool execution,
question routing or policy-classifier changes were made at that checkpoint.
On resuming, `tool_execution.py` adds `run_leave_tool(question, user)` and a
separate CLI. It reuses the preview's checked selection, executes the known
own-balance tool at most once, validates the returned LeaveBalance and checks
that the employee ID matches the current user. It returns that data directly.
The preview remains unchanged; no ToolMessage/conversational answer round trip
or integration into policy answering was added. The user verified live E002
execution with executed=true, 24 annual days, 1 sick day and source
fixtures/employees.csv. These are observed fixture values, not defaults.
The user paused the separate weather exercise and returned to the project.
Next learning topic: return validated tool data as a ToolMessage and produce a
checked conversational answer, keeping authentication and combined routing
separate. Explain the extra model request and matching tool_call_id first.
While inspecting IDs, a debug print used key 'call' instead of 'id', causing a
local KeyError after the API response. The user corrected it and verified the
call ID. The temporary prints are now safe post-validation logs on stderr.
`llm_logging.py` records start/return/failure and elapsed time for all four project
model-call paths (smoke, scope classifier, answer generation, tool selection).
Errors include class, HTTP status/known code if available, and safe source
location; raw error bodies, request/response data and credentials are omitted.
The logger does not retry or change tool execution. No live call was made by the
assistant for this logging change. The ToolMessage round trip remains pending.
The user then verified the logger in a live tool preview. Terminal-only colors
were added to llm_logging.py: cyan information/start, green returned/checked,
yellow warning and red error. Redirected stderr, TERM=dumb or NO_COLOR disable
colors; JSON stdout remains plain. The color change passed all 243 offline tests,
sync and lint, plus manual simulated-terminal checks for colors/plain output.
Full formatting still flags only the untouched paused weather exercise.
See [tool-calling.md](../tool-calling.md) for the command and flow.
The ToolMessage statements above describe the earlier checkpoint. The resumed
implementation at the top of this file and docs/tool.md supersedes them:
`select_leave_tool()` returns a LeaveToolSelection retaining model/tool/history
and original response. `execute_leave_tool_calls()` shares the checked reader
with both commands. `answer_leave_question()` constructs the matching ToolMessage,
requests LeaveToolAnswer, validates exact facts and sentence, then returns it.
First teach these checks, then agree on the next integration step. Explain why
each important concept is needed, what problem it solves, where it applies and
a concrete example.
`uv run python -m company_rag.prompts` currently prints the prepared SYSTEM and
HUMAN messages. It calls the classifier model to screen the question, but does
not call a model to answer it.

`generate_answer(question) -> Answer` now exists in `answer_generation.py`.
Run that module to ask a question and request a checked JSON answer. The existing
`prompts` command still previews messages without requesting an answer.

We are learning incrementally. Explain the purpose of each small change before
moving on; avoid implementing the remaining application in one step.

## 2. The main idea: two different flows

There are two jobs:

1. **Indexing:** read the PDF and prepare its chunks for search.
2. **Question processing:** search the stored chunks for a new question.

**A new question does not run the PDF loader or chunker again.** It searches
vectors that indexing already stored. Importing an existing function from a
module does not execute that module's `if __name__ == "__main__":` demo.

### Flow A: prepare a document for search

Command: `uv run python -m company_rag.indexing`

```mermaid
flowchart TD
    A["indexing.py: loop over data/policies/*.pdf"] --> B["document_loader.py: load_pdf"]
    B --> C["One Document per nonempty page: text + source + page index"]
    C --> D["chunking.py: split_chunks"]
    D --> E["Smaller Documents retaining source/page metadata"]
    E --> F["embeddings.py: create_embeddings"]
    F --> G["embed_documents: one vector per chunk text"]
    G --> H["indexing.py: create stable IDs and payloads"]
    H --> I["Qdrant upsert into company_policies"]
```

For the original security PDF and the completed multi-PDF indexing exercise:

```text
security_policy.pdf → 3 nonempty pages → 7 chunks → 7 vectors → 7 stored points
all 5 policy PDFs → 33 chunks → 33 vectors → 33 stored points on both runs
```

Each stored point contains:

```text
id:      deterministic UUID identifying the chunk
vector:  384 numbers used for similarity search
payload:
    text:         the chunk's readable text
    source:       policies/security_policy.pdf
    page:         zero-based page index
    chunk_index:  index of the chunk within this document's chunk list
```

### Flow B: process a new question today

Command: `uv run python -m company_rag.prompts`

```mermaid
flowchart TD
    A["prompts.py: read the question"] --> B["input_guardrails.py: validate_question"]
    B --> C["retrieval.py: retrieve_chunks"]
    C --> D["scope_guardrails.py: guard_question"]
    D --> E["Validate locally and classify intent with the guardrail model"]
    E --> F{"Decision is allow?"}
    F -->|No or classifier failure| G["Stop before embeddings and Qdrant"]
    F -->|Yes| H["retrieval.py: connect to local Qdrant"]
    H --> I["embeddings.py: create_embeddings + embed_query"]
    I --> J["Qdrant query_points: up to 3 nearest chunks"]
    J --> K["Return results.points and close client"]
    K --> L["prompts.py: build_context"]
    L --> M["Fill answer_prompt with question and context"]
    M --> N["Print one SYSTEM message and one HUMAN message"]
```

Schema/length validation occurs at the preview entry point and again within the
guardrail path. These local checks do not call a model. A successful screening
path makes one classifier request, not one request for every local validation.

## 3. What each source file does

All application modules live in `src/company_rag/`. Do not create another nested
`src/company_rag/src/company_rag/` directory.

### `document_loader.py`: get text out of the PDF

Function: `load_pdf(pdf_path)`.

- Resolves the given relative path under the project's `data/` folder.
- Opens the PDF using pypdf's `PdfReader`.
- Loops over its pages and extracts text.
- Skips pages whose extracted text is empty or whitespace.
- Returns LangChain `Document` objects with `page_content` and metadata.

Example input: `"policies/security_policy.pdf"`.
Example returned item: text from page 1 with an absolute `source` path and
`page=0`. The loader's main block currently returns without printing anything;
that does not mean extraction failed. This loader does not perform OCR.

### `chunking.py`: divide page text into searchable pieces

Function: `split_chunks(documents)`.

It uses `RecursiveCharacterTextSplitter` with `chunk_size=250` and
`chunk_overlap=40`. These are character-based learning settings. Overlap is a
target and can be smaller depending on split boundaries. The function returns a
list of smaller Documents and preserves their source/page metadata.

One Document represents one chunk; the entire `chunks` variable is a list. Use
`chunk.page_content` inside a loop, not `chunks.page_content`.

### `embeddings.py`: turn text into numerical vectors

Function: `create_embeddings()`.

It reads `EMBEDDING_MODEL` using `EmbeddingSettings`, then constructs
`HuggingFaceEmbeddings` on CPU with normalized output. The model files may be
downloaded on the first run; inference runs locally. The model used in our
exercise produced vectors with 384 dimensions.

Two methods of the returned model matter:

| Method | Input | Output |
| --- | --- | --- |
| `embed_documents(texts)` | A list of chunk text strings | One vector per string, in order |
| `embed_query(question)` | One question string | One question vector |

The same embedding model must be used for documents and questions. Matching
vector lengths alone is not enough to make different models interchangeable.

The module's `main()` is a separate local exercise: load the security PDF, split
it and return its vectors. Its current debug prints are commented out. It does
not save vectors to Qdrant. `indexing.py` and `retrieval.py` reuse
`create_embeddings()` rather than calling this demo.

### `indexing.py`: store chunks, vectors and metadata

`main()` finds every `*.pdf` directly in `data/policies/` in sorted order and
loads the embedding model once. It prints a message and exits if no PDFs exist.

It connects to `http://localhost:6333`, creates `company_policies` if absent with
384-dimensional cosine vectors, then calls the loader, splitter and embedding
model. It pairs each chunk with its vector using `zip(..., strict=True)`.

For each pair it creates a UUID5 from the relative source, page index, chunk
index and text. It stores the readable text and metadata in the payload. The
stored `source` is relative even though the loader originally used an absolute
path. One `upsert()` runs per nonempty PDF after its point-building loop. Empty
chunk lists are skipped. The script prints per-file page/chunk counts and the
exact collection count, and closes the client in `finally`, including on failure.

Unchanged input produces unchanged IDs, so upsert replaces those points rather
than adding copies. The user ran it twice across all five PDFs; both counts
were 33 (expenses 6, leave 8, onboarding 6, remote work 6, security 7).
Changed text or chunk boundaries can create new IDs; stale-point removal is not
implemented. An existing collection's configuration is not explicitly checked
by this script before reuse. Keep the current model consistent with the stored
collection.

All five policy PDFs are indexed by the current script. Forms and employee
records are not indexed. Existing collections from previous projects are
preserved. Indexing partial failures do not roll back earlier PDFs in a run.

### `input_guardrails.py`: basic validation without a model

`QuestionInput` is the Pydantic schema. `validate_question(question)` returns a
cleaned string or raises a validation error.

It requires a string, strips surrounding whitespace, rejects blank input and
checks the character count against `MAX_QUESTION_LENGTH` (default 2000). This
limit is an application choice, not the model's token limit. These checks do not
determine whether a question is about company policies.

### `scope_guardrails.py`: screen the question's topic and intent

`guard_question(question)` runs before retrieval connects to Qdrant. It locally
validates the question and calls `classify_question()`.

`classify_question()` builds a classifier prompt, constructs the separately
configured model, and uses structured output to request a `ScopeDecision`:

| Decision | Application behavior |
| --- | --- |
| `allow` | Return the cleaned question and continue retrieval |
| `out_of_scope` | Stop and ask for a supported policy question |
| `needs_clarification` | Stop and ask the user to clarify |
| `injection_attempt` | Stop the attempted instruction bypass |

`ScopeDecision` requires a supported decision and a short reason. The application
shows fixed rejection messages rather than model-generated reasons. Missing
configuration, API failures and malformed decisions stop retrieval as well.
Errors report the stage, exception class and HTTP status when available, without
printing raw provider response text or credentials.

Allowed subjects cover company security policies, leave procedures and access
rules, expenses, onboarding, remote work and blank forms. Policy guidance about
who may access leave records is different from asking for actual employee DB
access. The latter was rejected in the user's live check.

This model is a classifier, not an answer generator, authorization service or
proof that the retrieved documents contain an answer.

### `retrieval.py`: find chunks for a question

Function: `retrieve_chunks(question)`.

Read this function in the following order:

1. `guard_question(question)` must return an allowed, cleaned question.
2. Create the Qdrant client for the already-running local server.
3. Load the configured embedding model through `create_embeddings()`.
4. Call `embed_query(question)` to produce the question vector.
5. Call `query_points()` on `company_policies`, using `limit=3` and
   `with_payload=True`.
6. Return `result.points`: a list of scored matches with stored payloads.
7. Close the Qdrant client in `finally`, including on query failure.

It does not reload PDFs, split text, insert data or answer the question.
`limit=3` returns the nearest matches, not a promise of three relevant answers.
Similarity scores are not confidence percentages.

### `prompts.py`: assemble the question and reference material

`answer_prompt` is a `ChatPromptTemplate` with a SYSTEM message for answering
rules and a HUMAN template with `{question}` and `{context}` placeholders.

`build_context(chunks)` only formats the retrieved payloads. It returns a string
containing source, displayed page number and text for each chunk, separated by
`---`. It does not retrieve, ask a model or print anything.

The main block reads a question, runs local validation, retrieves chunks, builds
context and fills the prompt. It prints the completed messages once, after all
chunks have been collected. The preview is a live classifier + local search
command, not yet a live answer-generation command.

### `answer_generation.py`: answer format and citation membership checks

This file contains schemas, citation validation and the answer-generation
orchestration using the configured chat provider:

| Name | Purpose |
| --- | --- |
| `Citation` | Require a nonblank source and a positive integer displayed page |
| `Answer` | Require nonblank answer text and an explicit list of citations |
| `CitationValidationError` | Signal invalid retrieved metadata or a citation outside the allowlist |
| `build_citation_allowlist(chunks)` | Build the allowed source/page pairs from actual retrieved points |
| `validate_citations(answer, chunks)` | Revalidate the answer schema, check its citations and return the checked Answer |
| `generate_answer(question)` | Validate locally, retrieve through existing guardrails, build the prompt, request one structured Answer and validate citations |
| `main()` | Read a question and print JSON only after schema/citation checks; print safe errors on failure |

Example: if retrieval supplied `security_policy.pdf`, stored page index `2`,
the allowlist contains `(security_policy.pdf, 3)`. A citation to that exact pair
passes. A citation to page 99 or another file's page 3 fails. File and page must
match together; checking separate lists of filenames and pages would be wrong.

Citation membership does not establish answer truth. An answer saying "five
characters" can cite the retrieved password-policy page and still contradict
its text. The helper also allows empty citations; it does not determine whether
that answer is an appropriate insufficient-evidence response. Those checks
remain future work.

The main block is now interactive and calls `generate_answer()`. This can make
live classifier and answer-model requests and query Qdrant. Empty retrieval
returns a fixed insufficient-context Answer without constructing an answer
model. An uncited model answer is also replaced with that fixed response; invalid
citations cause failure. Raw provider errors and model output are not displayed
on failure. No judge, retries, streaming or factual-support checks were added.

### `config.py`: read environment settings

Pydantic Settings reads `.env` from the current working directory; exported shell
variables override the file. Run the documented commands from the project root.

| Class | Role |
| --- | --- |
| `Settings` | Main chat provider, model ID, API key and endpoint; checks selected-provider settings |
| `EmbeddingSettings` | Required local embedding model ID, independent of chat credentials |
| `InputGuardrailSettings` | Configurable positive question-length limit |
| `GuardrailSettings` | Classifier provider and required classifier model ID |

Main chat selection uses `AI_PROVIDER`. `GEMINI_ENABLED=false` overrides the main
selection to Qwen. Classifier selection uses `GUARDRAIL_PROVIDER` and
`GUARDRAIL_MODEL`, reusing that provider's existing credentials/endpoint. It
does not silently use the main chat model ID. A Gemini classifier is blocked if
Gemini is disabled. `JUDGE_MODEL` is reserved; no answer judge is implemented.

Keep actual credentials only in ignored `.env`. `.env.example` is the shareable
template. Never paste a real key into notes, tests, commits or chat. No model
availability is inferred from a name: verify the exact ID, region, account access
and required function-calling support in the provider's console.

### `cli.py`: provider construction and a connectivity check

`build_model(settings)` constructs `ChatGoogleGenerativeAI` or the
OpenAI-compatible `ChatOpenAI` connection, with a 30-second request timeout and
zero integration retries. The classifier reuses this constructor with its own
model ID.

`uv run company-rag smoke` makes an opt-in live connectivity call and prints the
provider/configured model ID on success. It does not search your PDF. The chat
model generates text; the Hugging Face embedding model generates vectors.

### `__init__.py`: package identity

Declares the `company_rag` package and its version. It does not index documents
or make model requests.

## 4. Other important files and folders

| Path | What it is for |
| --- | --- |
| `pyproject.toml` | Python 3.12 requirement, package/dependency declarations, CLI entry point, pytest and Ruff configuration |
| `uv.lock` | Exact resolved dependency versions for repeatable installs |
| `.python-version` | Select Python 3.12 |
| `.env` | Private local settings and credentials; ignored by Git |
| `.env.example` | Settings template; do not place real credentials here |
| `.gitignore` | Exclude secrets, caches, virtual environments and local company documents |
| `AGENTS.md` | Scope and collaboration rules; points future sessions to this handoff |
| `data/policies/` | All PDFs directly in this folder are selected by indexing.py |
| `data/forms/` | Reserved local forms directory |
| `data/fixtures/` | Reserved synthetic-fixture directory |
| `scripts/inspect_qdrant.py` | Read-only inspection of one stored vector and its payload |
| `docs/learning-notes.md` | Indexing observations, manual retrieval results and stored-vector inspection |
| `docs/baseline-results.md` | Six manual baseline questions, live outputs, earlier failures and prompt regression results |
| `docs/input-guardrails.md` | Classifier setup, decisions and limitations |
| `docs/phase-00-verification.md` | Historical setup checks; older failures there do not describe current status |
| `docs/project-handoff.md` | This progress and file-role guide |

`__pycache__`, `.venv`, `.uv-cache`, pytest and Ruff caches are generated locally,
not application source. `.gitkeep` retains an otherwise empty directory in Git.

## 5. Tests: what is checked without a live API

| Test file | Main checks |
| --- | --- |
| `test_smoke.py` | Chat settings, provider selection, Gemini switch, CLI success/failure using mocks |
| `test_embeddings.py` | Embedding settings and the PDF-chunk embedding path with mocked loader, splitter and model |
| `test_indexing.py` | Mocked multi-PDF processing, distinct stable IDs, repeat upserts and client cleanup |
| `test_authorization.py` | Own-record and HR access, denied cross-employee reads, invalid contexts/targets and simulated pre-read denial |
| `test_session.py` | Demo CSV user lookup, employee/HR roles, duplicate/unknown IDs, invalid fixtures and permission-check integration |
| `test_leave_balances.py` | Authorized own/HR reads, no balance-file opening on denial, minimal output, invalid records and CLI behavior |
| `test_tools.py` | Own-balance tool schema, per-user closures, rejected identity overrides, HR scope and propagated reader errors |
| `test_tool_preview.py` | Mocked model binding/selection, no execution, rejected names/arguments, malformed calls and redacted errors |
| `test_tool_execution.py` | Single controlled execution, own-record data, declined/invalid selections, permission/data errors and validated output |
| `test_llm_logging.py` | Invocation events, safe error metadata, unchanged exceptions/results, omitted secrets and no duplicate logging |
| `test_inspect_qdrant.py` | Read-only inspection helper and guaranteed client close using the installed client API as a mock specification |
| `test_input_guardrails.py` | Type, whitespace and length limits; invalid input stops before model/database work |
| `test_scope_guardrails.py` | Structured decisions, rejection routing, failure handling and redacted diagnostics |
| `test_prompts.py` | Context formatting, page conversion and printing one completed message pair |
| `test_answer_generation.py` | Answer schema, exact citation pairs, malformed metadata and invalid citations |
| `test_answer_orchestration.py` | Mocked retrieval/model flow, empty-context and uncited-answer fallback, malformed responses, provider failures and safe CLI output |

The classifier tests simulate decisions; they do not establish the classification
accuracy of the real model. Existing checks are not complete test coverage for
every loader/indexer failure mode. Unit tests require no live LLM calls.

## 6. Progress and evidence

| Area | Status and evidence |
| --- | --- |
| Foundation | Python 3.12, uv, src layout, settings, Ruff and pytest in place |
| Provider smoke | User previously reported a successful Gemini API smoke |
| PDF loading | User observed three nonempty page Documents |
| Chunking / embeddings | User observed seven chunks and seven 384-dimensional vectors |
| Qdrant | Existing Docker instance reused; project uses separate `company_policies` collection |
| Repeat indexing | User ran all-five-policy indexing twice; both exact counts were 33 |
| Stored-point inspection | User inspected one finite 384-dimensional vector with norm 1.000000 and source/page/chunk/text metadata |
| Retrieval | Answer-bearing chunk ranked first for four manual policy questions |
| Prompt assembly | User confirmed real context, correct displayed pages and one message pair |
| Input screening | User confirmed rejection of an employee-DB-access request; a policy question proceeded to retrieval |
| Answer schemas / citation allowlist | Implemented and checked offline |
| Live generated answers | User verified a password-policy answer with a citation to `policies/security_policy.pdf`, page 1 |
| Manual regression | With the clarified prompt, all six cases passed: five supported policy answers and one missing-evidence abstention |

Retrieval examples from the user's manual runs:

| Question | Correct first match |
| --- | --- |
| Minimum password length? | At least 14 characters, page 1 |
| Incident-reporting deadline? | Within one hour of discovery, page 2 |
| Public computers for internal access? | Prohibited, page 2 |
| Which records may HR access? | All employee leave records, page 3 |

Lower-ranked results sometimes contained headers or unrelated text. We verified
useful top results, not that every top-three result is relevant. A permitted
question about leave allowances can still have no answer in the security PDF.

On 2026-12-14, the user ran `uv run python -m company_rag.answer_generation`
and asked how many characters a password should have. The generated answer stated
at least 14 characters, mandatory MFA for internal accounts and no password
sharing, citing `policies/security_policy.pdf`, page 1. These statements match
the previously inspected policy passage. This is one successful manual example,
not evidence that all generated answers are supported or safe.

A normal successful run makes one live classifier request and one live answer
request. Embedding inference runs locally; retrieval queries the local Qdrant
server. Rejection stops before the answer-model request, and empty retrieval
skips that request too. Provider requests may incur charges.

## 7. Common problems we encountered

| Symptom | Explanation / resolution |
| --- | --- |
| Import `document_loader` cannot be resolved | Use package imports such as `from company_rag.document_loader import load_pdf`; select the project `.venv` interpreter |
| Wrong PDF path | Resolve files under the root `data/`, not `src/company_rag/data/` |
| List has no `page_content` | Loop over individual Documents or access a specific item |
| Multiple progressively longer prompts | Assemble context and invoke the template after the chunk loop |
| Page labels one too low | Stored page indices start at zero; displayed pages/citations add one |
| Classifier HTTP 404 | Check the exact model ID, endpoint region and account availability |
| Translation-model HTTP 400 | `qwen-mt-*` models are for translation; their input requirements differ from our system-message/function-calling classifier |
| Other classifier HTTP 400 | Check request/mode/function-calling compatibility using official documentation and the safe error stage |
| Qdrant connection refused | Start the existing Docker container and verify its port mapping; this is not a classifier rejection |
| Client/server version warning | Current project pins `qdrant-client>=1.20.1,<1.21` for the observed 1.20.3 server |
| Dependency conflict | `langchain-qdrant` was removed because its upper bound blocked that client version; the project uses QdrantClient directly |

We did not disable compatibility checks. The assistant's sandbox could not reach
localhost or inspect the Docker socket; the user performed the live checks.
Do not treat a sandbox access denial as proof that the user's server is down.

## 8. Commands to resume

Run from the repository root. Read any command's purpose before running it.

```sh
export UV_CACHE_DIR="$PWD/.uv-cache"
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

| Command | Effect |
| --- | --- |
| `uv run ruff format src/company_rag` | Format source code; changes whitespace |
| `uv run company-rag smoke` | Live main-chat connectivity call; can incur charges |
| `uv run python -m company_rag.indexing` | Embed all policy PDFs locally and upsert points into the project collection |
| `uv run python scripts/inspect_qdrant.py` | Read one vector, metadata, configuration and count; no database writes |
| `uv run python -m company_rag.retrieval` | Live classifier, local embedding and Qdrant search for the demo question |
| `uv run python -m company_rag.prompts` | Interactive question; live classifier, retrieval and prompt preview |
| `uv run python -m company_rag.answer_generation` | Interactive live classifier + retrieval + structured answer generation; schema/citation-checked JSON output |

Qdrant must already be running for indexing, inspection and retrieval. The
dashboard is `http://localhost:6333/dashboard`. Preserve the existing container,
volumes and other projects' collections. This repo does not currently contain a
Docker Compose file; document/inspect the existing deployment before any future
Compose migration. New local database setup should follow the project's Compose
requirement rather than creating unrelated containers.

## 9. Last verification and current working-tree state

Previous answer-generation checkpoint (superseded by the current verification below):

```text
uv sync: Resolved 119 packages; Checked 97 packages
uv run pytest: 116 passed in 1.19s
uv run ruff check .: All checks passed!
uv run ruff format --check .: 28 files already formatted
```

These were offline/mocked application tests; no live classifier call, model
download, Qdrant mutation or answer-generation request was made during this
handoff. Manual live observations above are attributed to the user's runs.

Earlier pause checkpoint: `uv sync` succeeded, 130 offline tests passed in 1.22s,
Ruff lint passed and formatting reported 30 files already formatted. Tests did
not call live APIs or download models. `git diff --check` also passed.

Resumed authorization foundation: `uv sync` succeeded, 152 offline tests passed,
Ruff lint passed and formatting reported 33 files already formatted. This step
adds no dependencies, live requests, session authentication or employee database.
The subsequent demo session lookup passed 167 offline tests; sync and lint passed,
and formatting reported 35 files already formatted. A read-only local CLI check
returned E002 with role employee. No authentication or data-access integration
was added; ignored employee data remains local.
The subsequent authorized balance-read step passed 186 offline tests. Sync
succeeded; initial Ruff checks found two formatting issues which were corrected
with Ruff format. Final lint passed and formatting reported 37 files already
formatted. No dependencies or live
API calls were added. The new CLI reads only the local fictional CSV.
The own-balance tool's initial run had 5 failed and 194 passed: installed
LangChain skipped validation for the empty Pydantic input schema and silently
ignored extra arguments. The wrapper now exports that schema as JSON schema to
avoid that shortcut. The zero-argument Python signature rejects extra fields
before the reader runs. This is enforced by Python, not LangChain JSON-schema
validation. No dependencies were added. Official langchain-core tool API
documentation and installed behavior were checked before finalizing the wrapper.
Final verification after that correction: 199 offline tests passed, sync and
lint passed, and formatting reported 39 files already formatted. No model
requests, model binding or employee-fixture changes were made.

The subsequent selection-only tool preview passed 216 offline tests. Sync
succeeded; one initial formatting/lint issue was corrected with Ruff format.
Final lint passed and formatting reported 42 files already formatted. Official
tool-binding APIs were checked; no new packages, live model calls or tool
execution were performed by the assistant during implementation. The user then
verified the live preview described above. The user subsequently resumed the
agreed controlled-execution step. Final verification for that implementation:
232 offline tests passed; sync and Ruff lint passed; formatting reported 44
files already formatted. No live API calls or local employee data changes were
made during implementation. The user subsequently verified live E002 execution; a
conversational answer round trip remains a separate next request.

Logging/debug-fix verification: `uv sync` succeeded; 243 offline tests passed;
`uv run ruff check .` passed. The required full format check failed solely on the
paused, pre-existing `scripts/tool_calling_exercise.py`; that unrelated file was
preserved. `uv run ruff format --check src tests` passed (35 files). No live
provider request or new dependency was needed for this change.
The earlier baseline/diagnostic commits are present locally as `e04a69a` and
`6767263`; multi-PDF indexing is committed as `6db09b6`. Current changes cover
authorization, demo session lookup, protected CSV balance reads, model-call
logging/colors, own-balance tools, selection preview, controlled execution and
their tests/guides. The user requested separate commits by file purpose, not one
large commit. Keep each module with its tests, use explicit paths, and do not
stage credentials or local employee/policy documents. No push is requested.

Latest commit attempt at this pause: `git add` for the authorization module/tests
failed while creating `.git/index.lock` with `Operation not permitted`. No new
commits or staged changes were created by the assistant. The files remain saved.
The explicit commit plan is `scripts/commit-checkpoint.sh` (historical, available at Git revision 8d81cc7).
Run from the repository root in a normal terminal:

```bash
bash scripts/commit-checkpoint.sh
```

It creates nine focused commits: permissions; demo identity; protected balance
reads; model-call logging/colors and its call sites; own-balance tool; selection
preview; controlled execution; the paused weather exercise; and guides/handoff.
Each module stays with its tests. Only listed paths are staged; the script refuses
to start with an already-staged index, stops on errors and does not push. Reruns
skip unchanged groups. The weather file is preserved as written, including its
known formatting issue. Check the actual Git log/status after running the script;
preparing this script does not mean any commits were made.

## 10. Exactly where to continue next time

Current next action: verify the newly implemented tool_answer command live,
using docs/tool.md. The earlier pause/preview-only notes below are historical.
There is still no integration with the policy-only classifier or policy-answer
pipeline. The final-answer schema supports only the fixed own-balance sentence;
free-form prose and combined policy reasoning are not implemented.

Read this file, inspect the current files and Git diff, and confirm the user's
next request before implementing more functionality. The user stopped here after
adding color to the terminal logger; the next learning topic is the ToolMessage
round trip described at the top of this file, not another tool-selection test.

The following orchestration is now implemented in `answer_generation.py`:

```text
generate_answer(question)
    → retrieve_chunks(question), which already runs input guardrails
    → no chunks: return a fixed insufficient-context Answer without an answer-model call
    → build_context(chunks)
    → fill answer_prompt with the validated question and context
    → construct the selected chat model with the existing settings/factory
    → request structured output matching Answer
    → validate_citations(answer, chunks)
    → no citations: return the fixed insufficient-context response
    → display only after schema and citation checks pass
```

Mocked tests for this orchestration pass, including invalid citations and
provider failures. The first manual answer-generation check succeeded in the
user's terminal, as recorded above. Subsequent baseline runs exposed six errored
attempts across B01, B04 and B06. The answer schema rejected invalid results;
their exact causes were not established. Safe diagnostics now identify the stage,
exception type, HTTP status if present, and missing/invalid known schema fields
without exposing model values. The prompt now explicitly requires the Answer
schema even when evidence is insufficient. A live six-case regression passed
after that change; this does not prove intermittent errors are eliminated.

The first backend authorization step is implemented in `authorization.py`:
`UserContext` requires a nonblank employee ID and an explicit employee/HR role,
and `authorize_leave_read()` allows own records or HR reads, denying other cases.
Its tests and learning guide are ready for the user to review. The helper is
standalone; it does not authenticate anyone or protect the policy CLI by itself.
`session.py` now resolves a selected demo identity from fixture roles, and
`leave_balances.py` enforces permissions before its balance read. Review the
allowed/denied CLI examples and tests in `docs/authorization.md` before further
integration. This is not authentication or a change to the policy answer flow.
A claim such as
"I am HR" inside a question must never set the role. Employees can access their
own leave records; HR can access all leave records. Policy guidance is separate
from access to actual records. Check the fixture access rules before encoding
permissions. The own-balance tool wrapper is implemented for direct invocation;
understand `create_leave_balance_tool` and its closure next. Do not bind models,
add routing or build an API until the user requests that next step. The current
preview command remains preview-only. The new approved tool_execution command
performs a single checked own-balance read and returns validated data. The
user's verified E002 result establishes one successful live execution. Teach the
original AIMessage/tool-call ID/message-history requirements before implementing
a ToolMessage round trip. The combined question pipeline remains separate.
Do not add session/database integration until this small step is understood and
the user requests the next step.

Citation membership alone does not establish factual support, access
authorization or sensitive-data handling.
Do not bypass classification, repeat indexing for each
question, invent model IDs or print unvalidated streamed output. Structured
output API support must be verified for the actual chosen answer model. No live
answer-generation request was made by the assistant during implementation.

The full output-guardrail layer is not complete: citation membership does not
check factual support, sensitive data or independent access rights. Backend
authorization is not fully integrated. Keep using fictional/public policy material
for this learning exercise until the required protections are built.

Scope/injection classification is probabilistic and must never grant permissions.
There is no evaluation judge, feedback/retry workflow, PostgreSQL data layer,
complete multi-tool layer, FastAPI service, UI, cloud deployment or queue. These remain
separate future phases, to implement only when the user explicitly requests them.

## 11. Suggested reading order next session

1. `document_loader.py` → `chunking.py` → `embeddings.py` → `indexing.py`.
2. `input_guardrails.py` → `scope_guardrails.py` → `retrieval.py`.
3. `prompts.py` → `answer_generation.py`.
4. `config.py` and `cli.py` whenever you need to trace model selection.
5. Corresponding tests for concrete examples without API costs.

More detailed previous observations are in [learning-notes.md](../learning-notes.md).
Classifier details are in [input-guardrails.md](../input-guardrails.md). The current
source code is authoritative if it changes after the date of this handoff.
