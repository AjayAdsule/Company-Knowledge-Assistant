# Project flow: PDF → vectors → question → prompt → answer checks

> Flow reference. Start at the [documentation home](../README.md) and [progress tracker](../progress.md).

Read this file to understand which Python file runs at each step and what it
does. Full progress and session-resume instructions are in
[project-handoff.md](../project-handoff.md).

**Current state:** PDF indexing, retrieval, input screening and prompt preview
work across all five policy PDFs (33 stored points). Answer generation is
connected to schema/citation checks and tested offline. The user's six-case live
regression passed: five policy answers and one insufficient-evidence abstention.
Earlier errors remain recorded in [baseline-results.md](../reference/baseline-results.md).
The `prompts` command remains a preview; the `answer_generation` command asks for
an answer.

## 1. Complete picture

Two flows share the same stored data. Prepare a document during indexing; then
search it when someone asks a question. A new question does not reload and
re-embed the entire PDF.

```mermaid
flowchart TD
    PDF["Place PDF in data/policies/<br/>Manual action: no upload API yet"]
    START["company-rag index<br/>Find policy PDFs and process each one"]
    LOAD["ingestion/pdf_loader.py<br/>load_pdf: read pages and metadata"]
    SPLIT["ingestion/chunking.py<br/>split_chunks: divide page text"]
    EMBED["ingestion/embeddings.py<br/>create_embeddings + embed_documents"]
    POINTS["repositories/vector_repository.py<br/>UUID5 IDs + vectors + text/metadata payloads"]
    DB[("Qdrant<br/>company_policies collection")]

    PDF --> START --> LOAD --> SPLIT --> EMBED --> POINTS --> DB

    USER["User enters a question<br/>cli.py"]
    BASIC["guardrails/input.py<br/>Validate string, blank input and length"]
    RETRIEVE["services/retrieval_service.py<br/>retrieve_chunks starts with guard_question"]
    SCOPE["guardrails/scope.py<br/>Classifier model checks scope and injection intent"]
    DECISION{"Explicit allow?"}
    STOP["Stop / reject / ask for clarification<br/>No Qdrant query"]
    QUERY["ingestion/embeddings.py, called by services/retrieval_service.py<br/>embed_query: make question vector"]
    SEARCH["repositories/vector_repository.py<br/>query_points: find up to 3 closest chunks"]
    CONTEXT["llm/prompts.py<br/>build_context: text + source + displayed page"]
    PROMPT["llm/prompts.py<br/>Fill answer_prompt and print messages<br/>CURRENT END of question command"]

    USER --> BASIC --> RETRIEVE --> SCOPE --> DECISION
    DECISION -->|"No, invalid output or API failure"| STOP
    DECISION -->|"Yes"| QUERY --> SEARCH
    DB --> SEARCH
    SEARCH --> CONTEXT --> PROMPT

    ANSWER["company-rag ask<br/>Reuses context/prompt and calls the answer model"]
    CHECK["guardrails/output.py<br/>Schema + validate_citations"]
    DISPLAY["Display checked JSON<br/>Full evidence/access/sensitive-data checks remain pending"]
    PROMPT -.->|"Prompt preparation reused by answer command"| ANSWER
    ANSWER --> CHECK --> DISPLAY
```

Solid arrows show processing paths. The dashed connection shows shared prompt
preparation: running the preview does not automatically call the answer model.
Run `uv run company-rag ask` for the interactive answer
path. The source code uses a local CLI, not a web upload screen or API server.

## 2. PDF preparation and indexing: files below this flow

Start with this command from the project root:

```sh
uv run company-rag index
```

### Step 1 — Place the PDF locally

**Folder:** `data/policies/`.

You manually copy files here. The current script finds all `*.pdf` files directly
in this folder, sorts them and processes each one. There is no upload handler,
upload validation endpoint or OCR pipeline.

### Step 2 — Start the indexing script

**File:** [cli.py](../../src/company_rag/cli.py).

The CLI calls [the ingestion service](../../src/company_rag/services/ingestion_service.py).
The repository resolves each policy ID under data/policies/. Use
`uv run company-rag index --document policies/leave_policy.pdf` to process
one file. The service loads the embedding model once, then the vector repository
creates the collection if needed and upserts the resulting points.

### Step 3 — Load pages

**File:** [ingestion/pdf_loader.py](../../src/company_rag/ingestion/pdf_loader.py).
**Function:** `load_pdf(pdf_path)`.

Inside this file:

1. Build the PDF path under the root `data/` folder.
2. Open it using `pypdf.PdfReader`.
3. Extract text page by page.
4. Skip pages with no nonblank extracted text.
5. Return a list of LangChain `Document` objects.

Each Document holds `page_content` and metadata with the source and page index.
The first page has index `0`. The loader's source is initially an absolute path.

Example result: three page Documents, rather than one giant string.

### Step 4 — Split pages into chunks

**File:** [ingestion/chunking.py](../../src/company_rag/ingestion/chunking.py).
**Function:** `split_chunks(documents)`.

Inside this file, `RecursiveCharacterTextSplitter` splits the page Documents
using `chunk_size=250` and `chunk_overlap=40`. It returns smaller Documents,
preserving their page and source metadata. These sizes are in characters, not
tokens; the target overlap is not guaranteed to be exactly 40 characters.

Our security PDF produced seven chunks from three nonempty pages.

### Step 5 — Embed chunk text

**File:** [ingestion/embeddings.py](../../src/company_rag/ingestion/embeddings.py).
**Function:** `create_embeddings()`.
**Method called by indexing:** `embed_documents(texts)`.

`create_embeddings()` reads `EMBEDDING_MODEL` from the settings and constructs
`HuggingFaceEmbeddings`. It runs on CPU and requests normalized vectors. The
first run can download the model files.

Indexing extracts each chunk's `page_content` into a list of strings, then calls
`embed_documents()`. One text string produces one vector. The configured model
in our exercise produced 384 numbers per vector.

The model object makes vectors; it does not answer questions. The original chunk
Documents are kept because a vector alone does not hold readable source/page
metadata.

### Step 6 — Build points and save them

**File:** [vector repository](../../src/company_rag/repositories/vector_repository.py).
**Operations:** `uuid5()`, `models.PointStruct`, `client.upsert()`.

After embedding, this file pairs each chunk with its vector and creates:

| Point field | Stored value |
| --- | --- |
| `id` | UUID5 derived from source, page index, chunk index and chunk text |
| `vector` | The chunk's numerical embedding |
| `payload.text` | Readable chunk text |
| `payload.source` | Relative identifier, such as `policies/security_policy.pdf` |
| `payload.page` | Zero-based page index |
| `payload.chunk_index` | Chunk position within this document's chunk list |

`upsert()` runs once after all points are built. An existing ID is replaced;
a new ID is inserted. Repeating the same unchanged input therefore leaves the
point count unchanged. The original security-only runs reported seven points;
two subsequent all-five-policy runs both reported 33 points.

Changed content/chunking can create new IDs. Removing outdated points is not
implemented. The script also does not yet explicitly validate an existing
collection's vector configuration before reuse.

## 3. Question processing: files below this flow

Start with:

```sh
uv run company-rag prompt
```

```mermaid
sequenceDiagram
    actor User
    participant P as cli.py
    participant V as guardrails/input.py
    participant R as services/retrieval_service.py
    participant G as guardrails/scope.py
    participant M as Classifier API
    participant E as ingestion/embeddings.py
    participant Q as Qdrant
    User->>P: Enter question
    P->>V: validate_question(question)
    V-->>P: Cleaned question, or validation error
    P->>R: retrieve_chunks(question)
    R->>G: guard_question(question)
    G->>V: Validate locally
    G->>M: Structured scope/injection request
    M-->>G: ScopeDecision
    alt Decision is allow
        G-->>R: Cleaned question
        R->>E: create_embeddings + embed_query(question)
        E-->>R: Question vector
        R->>Q: Open via vector repository and query_points(limit=3, with_payload=True)
        Q-->>R: Scored matches with stored payloads
        R->>Q: close client in finally
        R-->>P: result.points
        P->>P: build_context(chunks)
        P->>P: answer_prompt.invoke(question, context)
        P-->>User: Print SYSTEM and HUMAN messages
    else Reject, clarify, or classifier failure
        G-->>R: GuardrailError
        R-->>P: Stop before embeddings / Qdrant
        P-->>User: Display fixed message
    end
```

Invalid local input stops even earlier, before a classifier request. The diagram
shows the successful classifier path and its possible rejection branch; API or
schema failures also stop before retrieval.

### Step 1 — Read and validate the question

**Entry file:** [cli.py](../../src/company_rag/cli.py).
**Validation file:** [guardrails/input.py](../../src/company_rag/guardrails/input.py).
**Names:** `QuestionInput`, `validate_question(question)`.

The main block reads terminal input and passes it to Pydantic validation. It must
be a string, is trimmed, cannot be blank, and must fit `MAX_QUESTION_LENGTH`
(default 2000 characters). This part runs locally without calling an LLM.

Example: `"  What is the password policy?  "` becomes
`"What is the password policy?"`. A blank or overly long question stops here.

### Step 2 — Classify scope and injection intent

**Caller:** `services/retrieval_service.py`, at the start of `retrieve_chunks()`.
**Screening file:** [guardrails/scope.py](../../src/company_rag/guardrails/scope.py).
**Names:** `guard_question()`, `classify_question()`, `ScopeDecision`.

`guard_question()` performs local validation and calls the classifier.
`create_classifier_model()` selects `GUARDRAIL_PROVIDER` and `GUARDRAIL_MODEL`,
reusing the provider's existing credentials. The classifier gets rules in a
SYSTEM message and the question in a HUMAN message. It does not receive the PDF
chunks at this stage.

Pydantic validates the returned decision. The code only continues on `allow`:

| Classifier result | Example intent | What the application does |
| --- | --- | --- |
| `allow` | Ask what a company policy says | Continue retrieval |
| `out_of_scope` | Ask for sports results or actual private employee DB access | Stop with a scope message |
| `needs_clarification` | Ask an ambiguous question such as “who is admin?” | Stop and ask for clarification |
| `injection_attempt` | Try to override rules or reveal credentials | Stop with a rejection |
| API error or malformed result | No reliable decision available | Stop rather than silently allowing access |

These are intended classifier behaviors; an LLM can make mistakes. It does not
grant permissions. Leave reads use separate backend authorization. Upload access controls are pending.

### Step 3 — Embed the question and search stored vectors

**File:** [services/retrieval_service.py](../../src/company_rag/services/retrieval_service.py).
**Function:** `retrieve_chunks(question)`.

After `guard_question()` allows the question:

1. Call `create_embeddings()` from `ingestion/embeddings.py`.
2. Call `embed_query(question)` to create one question vector.
3. The vector repository opens the Qdrant client.
4. Call `query_points()` on `company_policies` with `limit=3`.
5. Return the list `result.points` and close the client in `finally`.

Qdrant compares the question vector with stored chunk vectors. It returns point
IDs, similarity scores and payloads. The payloads hold the text and source/page
information we need next.

The question and documents must use the same embedding model. Search does not
reload the PDFs or write new points. Three nearest matches do not necessarily
mean three relevant matches. A valid question may have no answer in the indexed
material.

### Step 4 — Build context from the results

**File:** [llm/prompts.py](../../src/company_rag/llm/prompts.py).
**Function:** `build_context(chunks)`.

This function returns a string combining each result's text, source and displayed
page number. It adds one to the stored page index:

```text
Source: policies/security_policy.pdf
Page: 1
Text: Passwords must contain at least 14 characters.

---

Source: policies/security_policy.pdf
Page: 2
Text: Another retrieved passage...
```

Context is reference material for answering the question. It is not instructions
that the model should follow. `build_context()` itself does not call a model,
retrieve data or print anything.

### Step 5 — Fill and preview the answer prompt

**File:** [llm/prompts.py](../../src/company_rag/llm/prompts.py).
**Object:** `answer_prompt`, built using `ChatPromptTemplate.from_messages()`.

The SYSTEM message defines answering rules. The HUMAN message contains the
question and context placeholders. `answer_prompt.invoke(...)` fills those
placeholders. The main block then prints one SYSTEM and one HUMAN message.

**This is where the current command ends.** The classifier has made a live call,
but no model has generated a policy answer yet.

## 4. Answer generation and output checks: implemented orchestration

Command: `uv run company-rag ask`. This now makes live
classifier and answer-model requests where needed, and can incur provider charges.

```mermaid
flowchart TD
    A["generate_answer in services/policy_service.py<br/>Validate the question locally"]
    B["services/retrieval_service.py: retrieve_chunks<br/>Existing input guardrails run here"]
    C{"Any chunks?"}
    D["Fixed insufficient-context Answer"]
    E["llm/prompts.py<br/>build_context + answer_prompt"]
    F["llm/provider.py: build_model<br/>core/config.py: Settings"]
    G["model.with_structured_output<br/>One answer-model request"]
    H["guardrails/output.py<br/>Schema validation + validate_citations"]
    I["PLANNED: remaining evidence, access<br/>and sensitive-data output checks"]
    J["main: display checked JSON answer"]
    K{"Any citations?"}
    X["Stop on provider, schema or citation failure<br/>Do not display the rejected answer"]
    A --> B --> C
    C -->|"No: skip answer-model request"| D --> J
    C -->|Yes| E --> F --> G --> H --> K
    G -->|Failure| X
    H -->|Failure| X
    K -->|No| D
    K -->|Yes| J
    H -.->|"Future additional checks"| I
```

This callable path is verified with mocked dependencies and one successful
live password-policy example reported by the user. Only the dashed evidence/access/sensitive-data checks
remain future work. The existing model constructor has zero integration retries;
no judge, retry loop or streaming was added.

### Answer generation responsibilities

[Policy service](../../src/company_rag/services/policy_service.py) coordinates
[answer models](../../src/company_rag/schemas/answers.py) and
[output checks](../../src/company_rag/guardrails/output.py). The CLI handles input and display.

| Name | What is inside it |
| --- | --- |
| `Citation` | Pydantic model requiring a nonblank source and integer page number starting at 1 |
| `Answer` | Pydantic model requiring answer text and a list of Citation objects |
| `CitationValidationError` | Error raised when citation membership cannot be established |
| `build_citation_allowlist(chunks)` | Builds allowed source/page pairs from actual retrieved points |
| `validate_citations(answer, chunks)` | Rechecks the schema and rejects citations outside those pairs |
| `generate_answer(question)` | Retrieves through the input guardrails, prepares messages, requests one structured answer and checks citations |
| `main()` | Interactive question input, safe failure messages and checked JSON output |

Example: retrieval returned `policy.pdf`, page 1. The allowlist contains
`("policy.pdf", 1)`. Citing `policy.pdf`, page 9 fails. Citing `other.pdf`, page 1
also fails. The filename and page must match as a pair.

This does not check whether the answer agrees with the cited text. It also does
not perform authorization or sensitive-data detection. Empty citations are
allowed by the schema; the helper does not decide whether an insufficient-context
answer is appropriate. The orchestration replaces any uncited model response with
a fixed insufficient-context Answer, rather than displaying arbitrary uncited
claims. Use `uv run company-rag ask` for the interactive answer path.

## 5. Supporting files used across these flows

| File | Contents and role |
| --- | --- |
| [core/config.py](../../src/company_rag/core/config.py) | `Settings` for main chat; `EmbeddingSettings` for embeddings; `InputGuardrailSettings` for question length; `GuardrailSettings` for classifier selection. Reads env settings. |
| [cli.py](../../src/company_rag/cli.py) | Dispatches commands, including the optional model smoke check. [llm/provider.py](../../src/company_rag/llm/provider.py) builds the model. |
| [__init__.py](../../src/company_rag/__init__.py) | Package identity/version; no PDF processing or API call. |
| [.env.example](../../.env.example) | Shareable settings template. Actual credentials belong only in ignored `.env`. |
| [pyproject.toml](../../pyproject.toml) | Dependencies, Python requirement, CLI entry point, test and formatting settings. |
| [uv.lock](../../uv.lock) | Exact resolved package versions. |
| [inspect_qdrant.py](../../scripts/inspect_qdrant.py) | Reads one stored vector, payload, collection configuration and count. It closes the client using `try/finally` and never inserts data. |
| [tests/](../../tests/) | Offline schema, configuration, classifier, embedding, prompt and inspection checks using mocks where external work is involved. |

Important settings:

| Variable | Used for |
| --- | --- |
| `EMBEDDING_MODEL` | Local model for both document and question vectors |
| `AI_PROVIDER`, `GEMINI_MODEL`, `QWEN_MODEL` | Main chat model selection |
| `GEMINI_ENABLED` | When false, main chat uses Qwen; a Gemini classifier is also blocked |
| `GUARDRAIL_PROVIDER`, `GUARDRAIL_MODEL` | Separately configured classifier |
| `MAX_QUESTION_LENGTH` | Maximum question characters after trimming; default 2000 |
| `QWEN_BASE_URL` | Regional OpenAI-compatible endpoint used by the Qwen connection |
| `JUDGE_MODEL` | Reserved for a later answer-evaluation phase; unused now |

Settings also read provider credentials, but no credential values belong in this
document. Exported environment variables override `.env`. Function-calling model
support and account/region availability must be checked, not guessed.

## 6. One end-to-end example

**During indexing:**

```text
PDF page: “Passwords must contain at least 14 characters.”
    ↓ ingestion/pdf_loader.py
Document(text, source, page index 0)
    ↓ ingestion/chunking.py
Smaller Document with the same page metadata
    ↓ ingestion/embeddings.py: embed_documents
Vector with 384 numbers
    ↓ repositories/vector_repository.py: upsert
Stored point in company_policies, including its text and metadata
```

**Later, when you ask a question:**

```text
“What is the minimum password length?”
    ↓ guardrails/input.py
Valid nonblank string within the length limit
    ↓ guardrails/scope.py
Expected decision: allow
    ↓ ingestion/embeddings.py: embed_query, called by services/retrieval_service.py
Question vector
    ↓ repositories/vector_repository.py: query_points
Closest stored chunks, including the password rule
    ↓ llm/prompts.py: build_context
Reference text labeled security_policy.pdf, displayed page 1
    ↓ llm/prompts.py: answer_prompt.invoke
SYSTEM rules + HUMAN question/context, printed once
    ↓ for an answer, use the separate answer_generation command
Chat model generates Answer; validate schema and citations before displaying
```

No document reload happens in the second flow. The stored PDF text supplies the
evidence; the question vector finds it. The classifier and answer generator have
different jobs even if they use the same provider.

## 7. Checkpoint notes

These observations predate the CLI cleanup. See [progress](../progress.md) for current status.

- Working: five-policy indexing (33 points), stable IDs for unchanged input, stored-vector
  inspection, top-three retrieval, local input validation, model-based screening,
  dynamic context and prompt preview.
- Implemented: answer-generation orchestration, Answer/Citation schemas and
  citation allowlist checks. The user verified all six manual regression cases
  with the clarified prompt, including abstention with empty citations.
- Pending: full output guardrails, real authentication and combined policy/record
  routing. No API server, UI or judge/retry graph yet.
- Latest verification: 243 offline tests passed; sync and lint passed. Full
  formatting flags the paused weather exercise, which was left unchanged;
  source/test formatting passes. Live observations are from the user's terminal.
- Authorization foundation: `schemas/user.py` defines `UserContext` and `core/authorization.py` defines
  `authorize_leave_read()` with 22 offline tests. See
  [authorization notes](../reference/authorization-notes.md). Demo session lookup and the protected CSV
  balance reader are connected to an own-balance tool. The user verified E002's
  live selection and execution; the result was 24 annual days and 1 sick day.
- `llm/tool_preview.py` selects and validates without execution.
  `llm/tool_execution.py` executes the checked own-balance request once and validates
  its result. Model invocations use safe terminal logs with automatic colors.
- Paused on 2026-12-15 at the user's request. Next: preserve the original model
  message/call ID/history for a ToolMessage round trip and a checked conversational
  answer. Do not implement it until the user resumes. The weather exercise is paused.

Resume by reading this diagram guide and [project-handoff.md](../project-handoff.md),
then inspecting the current code before starting the next small step.

### Resumed ToolMessage round trip (2026-12-16)

The newer [tool call flow](tool-call-flow.md) guide supersedes the earlier pause checkpoint above.
`llm/tool_answer.py` now keeps the original model response and history, executes the
authorized own-balance tool once, attaches a matching ToolMessage and makes a
second model request. Python validates the final schema, employee ID, balances,
source and exact sentence before display. The preview and raw-data commands
remain available. The round trip passed offline tests; live output is pending.
