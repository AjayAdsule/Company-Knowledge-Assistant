# Project: Company Knowledge Assistant — Advanced RAG

Start here when resuming: [Project progress, file roles and request flows](docs/project-handoff.md).

Visual walkthrough: [PDF indexing, question processing and file-by-file explanations](docs/flow.md).

Act as a senior Applied AI Engineer mentoring me while I build an advanced RAG application from scratch.

## Objective

This is a learning project. I want to understand and implement every component incrementally rather than receive a complete generated application.

## Technology stack

- Python 3.12
- uv package manager
- LangChain
- LangGraph
- Gemini Flash for answer generation
- Gemini Flash-Lite for routing and evaluation
- Hugging Face Sentence Transformers
- Qdrant
- PostgreSQL
- SQLAlchemy
- Pydantic
- PyMuPDF
- FastAPI
- LangSmith
- Docker Compose
- Pytest
- Ruff

Keep model identifiers configurable through environment variables. Verify package compatibility and current official APIs before installing dependencies.

## Original setup task: Phase 00

This section records the initial scaffold requirements. The user has since
authorized incremental indexing, retrieval, input guardrails, prompt preparation
and citation validation. See the [handoff](docs/project-handoff.md) for the
current implementation and the next planned step.

Inspect the existing repository and initialize the project with the following structure:

```text
company-knowledge-assistant/
├── src/
│   └── company_rag/
│       ├── __init__.py
│       ├── config.py
│       └── cli.py
├── data/
│   ├── policies/
│   ├── forms/
│   └── fixtures/
├── tests/
│   └── test_smoke.py
├── scripts/
├── docs/
├── .env.example
├── .gitignore
├── .python-version
├── pyproject.toml
├── uv.lock
├── AGENTS.md
└── README.md
```

## Setup requirements

1. Initialize the Python project using uv.
2. Configure environment variables using pydantic-settings.
3. Configure Ruff and Pytest.
4. Add a minimal Gemini API smoke-test command.
5. Ensure unit tests do not require paid API calls.
6. Configure Git to exclude secrets and generated data.
7. Document all setup and execution commands.
8. Install only dependencies required for the current phase.
9. Run setup verification and tests.

## Phase 00 model smoke command

Run `uv run company-rag smoke` after configuring `.env`. Successful output shows
the provider and the configured model ID used for the request:

```text
Smoke succeeded: received a response from qwen (configured model: <your QWEN_MODEL>).
```

For Gemini, the model ID comes from `GEMINI_MODEL`. With `GEMINI_ENABLED=false`,
the command uses Qwen and displays `QWEN_MODEL`. This is the requested model ID;
it does not identify any internal model revision behind a provider alias.

## Future architecture

The application will eventually implement:

Input guardrails → Query transformation → Database routing → LangChain tools → Retrieval → Reranking → Answer generation → LLM evaluation → Conditional retry → Output guardrails → Final response.

Input guardrails will use Pydantic, custom validation, LLM classification and backend authorization.

Output guardrails will use structured response validation, citation validation, authorization and sensitive-data checks.

Use LangGraph for conditional workflow execution and a maximum of three retries after the initial attempt.

## Mandatory learning rules

- Do not implement future phases without my permission.
- Do not generate the complete RAG pipeline.
- Do not introduce unnecessary abstractions.
- Explain why each dependency is required.
- Explain the responsibility of every file.
- Prefer readable code over clever code.
- Refer to official documentation.
- Preserve unrelated existing files.
- Never hardcode API keys.
- Report errors and test failures accurately.
- Stop at the current authorized checkpoint; continue only when explicitly requested.

At the end, provide a summary of created files, installed dependencies, executed commands, verification results and the next learning task.
