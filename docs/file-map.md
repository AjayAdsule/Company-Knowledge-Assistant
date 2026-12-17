# Where did my Python file go?

Search this page for the old filename. Paths in the tables are relative to
`src/company_rag/`. Click a current path to open the implementation.

## Where is `indexing.py`?

Start with [services/ingestion_service.py](../src/company_rag/services/ingestion_service.py)
to follow one PDF from loading to storage. The old file handled several jobs.

| What you want to find | Current file | Function |
| --- | --- | --- |
| Handle the terminal command | [cli.py](../src/company_rag/cli.py) | `index_policies()` |
| List policies or resolve one ID to a file | [repositories/document_repository.py](../src/company_rag/repositories/document_repository.py) | `list_policy_ids()`, `resolve_policy()` |
| Load, split and embed one PDF | [services/ingestion_service.py](../src/company_rag/services/ingestion_service.py) | `IngestionService.ingest_document()` |
| Create the collection, generate stable IDs and write points | [repositories/vector_repository.py](../src/company_rag/repositories/vector_repository.py) | `ensure_collection()`, `upsert_chunks()` |

Run `uv run company-rag index` for all policies or
`uv run company-rag index --document policies/leave_policy.pdf` for one.
See the [indexing diagram](components/indexing.md) for the full flow.

## PDF processing and policy questions

| Old file | Current file | What to look for |
| --- | --- | --- |
| `document_loader.py` | [ingestion/pdf_loader.py](../src/company_rag/ingestion/pdf_loader.py) | `load_pdf()` extracts pages and metadata |
| `chunking.py` | [ingestion/chunking.py](../src/company_rag/ingestion/chunking.py) | `split_chunks()` sets chunk size and overlap |
| `embeddings.py` | [ingestion/embeddings.py](../src/company_rag/ingestion/embeddings.py) | `create_embeddings()` builds the local embedding model |
| `input_guardrails.py` | [guardrails/input.py](../src/company_rag/guardrails/input.py) and [schemas/query.py](../src/company_rag/schemas/query.py) | `validate_question()` uses `QuestionInput` |
| `scope_guardrails.py` | [guardrails/scope.py](../src/company_rag/guardrails/scope.py) and [schemas/guardrails.py](../src/company_rag/schemas/guardrails.py) | `guard_question()` checks the classifier's `ScopeDecision` |
| `retrieval.py` | [services/retrieval_service.py](../src/company_rag/services/retrieval_service.py) and [repositories/vector_repository.py](../src/company_rag/repositories/vector_repository.py) | `retrieve_chunks()` screens and embeds the question, then calls `search()` |
| `prompts.py` | [llm/prompts.py](../src/company_rag/llm/prompts.py) | `build_context()` and `answer_prompt` |
| `answer_generation.py` | [services/policy_service.py](../src/company_rag/services/policy_service.py), [schemas/answers.py](../src/company_rag/schemas/answers.py) and [guardrails/output.py](../src/company_rag/guardrails/output.py) | `generate_answer()`, the `Answer` and `Citation` schemas, and `validate_citations()` |

## Employee records and tools

| Old file | Current file | What to look for |
| --- | --- | --- |
| `authorization.py` | [core/authorization.py](../src/company_rag/core/authorization.py) and [schemas/user.py](../src/company_rag/schemas/user.py) | `authorize_leave_read()` checks a `UserContext` |
| `session.py` | [services/leave_service.py](../src/company_rag/services/leave_service.py) | `load_demo_user()` selects a fictional identity |
| `leave_balances.py` | [services/leave_service.py](../src/company_rag/services/leave_service.py) and [schemas/leave.py](../src/company_rag/schemas/leave.py) | `get_leave_balance()` checks permission and returns a `LeaveBalance` |
| CSV reads from `session.py` and `leave_balances.py` | [repositories/employee_repository.py](../src/company_rag/repositories/employee_repository.py) | `find_records()` reads selected fields |
| `tools.py` | [llm/tools.py](../src/company_rag/llm/tools.py) and [schemas/tools.py](../src/company_rag/schemas/tools.py) | `create_leave_balance_tool()` and `MyLeaveBalanceInput` |
| `tool_preview.py` | [llm/tool_preview.py](../src/company_rag/llm/tool_preview.py) | `select_leave_tool()` checks the proposed call |
| `tool_execution.py` | [llm/tool_execution.py](../src/company_rag/llm/tool_execution.py) | `execute_leave_tool_calls()` runs the approved tool |
| `tool_answer.py` | [llm/tool_answer.py](../src/company_rag/llm/tool_answer.py) and [schemas/leave.py](../src/company_rag/schemas/leave.py) | `answer_leave_question()` and `LeaveToolAnswer` |

## Configuration and model calls

| Old file | Current file | What to look for |
| --- | --- | --- |
| `config.py` | [core/config.py](../src/company_rag/core/config.py) | Provider, embedding and guardrail settings |
| `llm_logging.py` | [core/logger.py](../src/company_rag/core/logger.py) | `invoke_model()` and safe logging |
| Provider setup in `cli.py`, later `integrations/llm.py` | [llm/provider.py](../src/company_rag/llm/provider.py) | `build_model()` selects Gemini or Qwen |
| `cli.py` and the old module entry points | [cli.py](../src/company_rag/cli.py) | `build_parser()` and `main()` handle terminal commands |

## Replacement commands

Run these from the project root. The first column shows the old module suffix
from `uv run python -m company_rag.<module>`.

| Old module | Current command |
| --- | --- |
| `indexing` | `uv run company-rag index` |
| `retrieval` | `uv run company-rag retrieve` |
| `prompts` | `uv run company-rag prompt` |
| `answer_generation` | `uv run company-rag ask` |
| `session` | `uv run company-rag session E002` |
| `leave_balances` | `uv run company-rag balance --demo-user E002` |
| `tool_preview` | `uv run company-rag tool-preview --demo-user E002` |
| `tool_execution` | `uv run company-rag tool-execute --demo-user E002` |
| `tool_answer` | `uv run company-rag leave --demo-user E002` |
| `document_loader` | `uv run python scripts/learning/inspect_pdf.py pages` |
| `chunking` | `uv run python scripts/learning/inspect_pdf.py chunks` |
| `embeddings` | `uv run python scripts/learning/inspect_pdf.py vectors` |

The smoke command remains `uv run company-rag smoke`. For all CLI options, run
`uv run company-rag --help`.

The [PDF learning script](../scripts/learning/inspect_pdf.py) previews a policy
without writing to Qdrant. The paused `scripts/tool_calling_exercise.py` moved
to [scripts/learning/tool_calling_exercise.py](../scripts/learning/tool_calling_exercise.py).
