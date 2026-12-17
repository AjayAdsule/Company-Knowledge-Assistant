# Models and backend layers

> A model defines a validated data contract; controllers, services and repositories act on that data.

[Wiki home](../README.md) · [Progress tracker](../progress.md)

## Purpose: use an upload example

Suppose a user uploads `leave_policy.pdf` and receives a document/job reference.
The future layers will divide that request as follows:

| Layer | Responsibility in the upload flow |
| --- | --- |
| Controller | Receive multipart upload, call the service, map errors to HTTP status. |
| Models | Define validated document/job metadata and response fields. |
| Service | Coordinate validation, permission, saving and enqueueing. |
| Repository | Store a file safely, access job state or upsert vectors. |
| Worker | Consume the BullMQ job and call the shared ingestion service. |
| Ingestion | Extract PDF text, split chunks and produce embeddings. |

A model does not save a PDF, call an LLM or enqueue jobs. This separation lets
HTTP, CLI and workers share contracts without importing entire workflows.
These upload contracts/routes are future work; A1a moves only existing schemas.

## Canonical source

| Module under `src/company_rag/models/` | Existing schemas moved |
| --- | --- |
| `user.py` | `UserContext`: employee ID and stored role |
| `query.py` | `QuestionInput`: type, whitespace and configured length validation |
| `answers.py` | `Citation`, `Answer`: policy output and source/page contracts |
| `guardrails.py` | `ScopeDecision`: classifier decision and reason |
| `leave.py` | `LeaveBalance`, `LeaveToolAnswer`: authorized data and final sentence |
| `tools.py` | `MyLeaveBalanceInput`: empty model-facing own-balance arguments |

## Flow and example

```python
from company_rag.models.user import UserContext

user = UserContext(employee_id="E002", role="employee")
```

This validates shape only; it does not authenticate E002 or read records. The
existing authorization helper still decides whether an operation is allowed.

```text
Input data → Pydantic model validation → service uses the validated contract
                                  invalid → stop with a validation error
```

## Compatibility and boundaries

Existing modules re-export these same classes so earlier imports keep working.
For example, authorization.UserContext and models.user.UserContext refer to one
class, not two copied implementations. Application consumers use canonical paths.
Configuration BaseSettings remain in config.py; they read environment settings,
not API/domain payloads. Dataclasses such as LeaveToolSelection and exception
types remain with their workflows in this step.

## Verification and status

```bash
uv run pytest tests/test_model_imports.py tests/test_input_guardrails.py tests/test_answer_generation.py tests/test_authorization.py
```

A1a changes locations and imports, preserving fields, validators and model names.
Existing schema and orchestration tests provide behavioral regression coverage;
compatibility tests verify class identity. No model APIs, database operations or
new dependencies are needed. See [indexing](indexing.md) for the migrated ingestion service. HTTP uploads are pending.
