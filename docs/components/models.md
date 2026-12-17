# Schemas, database models and backend layers

> schemas/ holds Pydantic validation contracts; models/ holds SQLAlchemy table mappings.

[Wiki home](../README.md) · [Progress tracker](../progress.md)

## Purpose: use an upload example

Suppose a user uploads `leave_policy.pdf` and receives a document/job reference.
The future layers will divide that request as follows:

| Layer | Responsibility in the upload flow |
| --- | --- |
| Controller | Receive multipart upload, call the service, map errors to HTTP status. |
| Schemas | Define validated document/job metadata and response fields. |
| Models | Map database tables, columns and relationships. |
| Service | Coordinate validation, permission, saving and enqueueing. |
| Repository | Store a file safely, access job state or upsert vectors. |
| Worker | Consume the BullMQ job and call the shared ingestion service. |
| Ingestion | Extract PDF text, split chunks and produce embeddings. |

A schema does not save a PDF, call an LLM or enqueue jobs. This separation lets
HTTP, CLI and workers share contracts without importing entire workflows.
Upload and authentication contracts are implemented. Queue/job contracts remain future work.

## Canonical source

| Module under `src/company_rag/schemas/` | Existing schemas moved |
| --- | --- |
| `user.py` | `UserContext`: employee ID and stored role |
| `query.py` | `QuestionInput`: type, whitespace and configured length validation |
| `answers.py` | `Citation`, `Answer`: policy output and source/page contracts |
| `guardrails.py` | `ScopeDecision`: classifier decision and reason |
| `leave.py` | `LeaveBalance`, `LeaveToolAnswer`: authorized data and final sentence |
| `auth.py` | `Credentials`, `UserResponse`, `TokenResponse` |
| `document.py` | `UploadDocumentResponse` |
| `tools.py` | `MyLeaveBalanceInput`: empty model-facing own-balance arguments |

## Flow and example

```python
from company_rag.schemas.user import UserContext

user = UserContext(employee_id="E002", role="employee")
```

This validates shape only; it does not authenticate E002 or read records. The
existing authorization helper still decides whether an operation is allowed.

```text
Input data → Pydantic model validation → service uses the validated contract
                                  invalid → stop with a validation error
```

## Imports and verification

Import schemas directly from their defining modules. For example, use
`from company_rag.schemas.user import UserContext`. Settings live in
`core/config.py`. The old compatibility modules have been removed.

```bash
uv run pytest tests/test_input_guardrails.py tests/test_answer_generation.py tests/test_authorization.py
```

These checks exercise the schema rules without provider calls. See
[indexing](indexing.md) for the ingestion service.

SQLAlchemy Base, Account and UploadedDocument stay in `models/database.py`.
The migration imports that database metadata directly. This package separation
changes imports only; database tables and validation behavior are unchanged.
