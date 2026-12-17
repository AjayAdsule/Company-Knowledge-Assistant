# Company assistant: the complete leave-tool flow

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

## Run it

From the repository root, with your existing model settings in `.env`:

```bash
uv run company-rag leave --demo-user E002
```

Ask: **How much annual leave do I have left?**

For the E002 fixture values you previously observed, the expected answer is:

```text
You have 24 annual leave days and 1 sick leave day remaining.
Source: fixtures/employees.csv
```

Those numbers come from the current CSV, not hardcoded defaults. This new
two-call command is tested offline; a live round trip still needs verification.
Use `--json` to inspect the checked structured answer instead of the sentence.
No Qdrant or Docker server is needed for this CSV tool exercise.

## Why there are two model calls

The first model call selects an operation. Python executes that operation with
backend permissions. The second model call receives the validated result and
produces the requested answer structure. A fixed Python sentence would suffice
for displaying a balance; this round trip teaches how a model consumes tool data.

```mermaid
flowchart TD
    A["CLI: choose fictional demo user"] --> B["services/leave_service.py: load_demo_user"]
    B --> C["UserContext: employee ID and stored role"]
    C --> D["llm/tool_preview.py: select_leave_tool"]
    Q["Question"] --> D
    D --> E["Validate question; create tool for this user"]
    E --> F["LLM call 1: bind_tools and invoke"]
    F --> G{"Valid single own-balance request?"}
    G -->|"No selection"| N["Stop: fixed no-selection message"]
    G -->|"Invalid"| X["Stop with safe error"]
    G -->|"Yes, with call ID"| H["llm/tool_execution.py: execute_leave_tool_calls"]
    H --> I["Tool invoke: get_leave_balance"]
    I --> J["core/authorization.py: permission check"]
    J --> K["Read CSV; validate balance and employee ID"]
    K --> L["ToolMessage: result plus matching tool_call_id"]
    L --> M["LLM call 2: structured LeaveToolAnswer"]
    M --> O["Check facts, source and exact sentence"]
    O --> P["Display checked answer"]
```

## What each file does

| File | Function or object | Job |
| --- | --- | --- |
| `services/leave_service.py` | `load_demo_user(id)` | Find one fictional CSV employee and use their stored role to build context. |
| `models/user.py` | `UserContext` | Validate employee ID and employee/HR role; does not authenticate anybody. |
| `core/authorization.py` | `authorize_leave_read(user, target)` | Allow own records or HR reads; deny other reads before balance access. |
| `llm/tools.py` | `create_leave_balance_tool(user)` | Return a tool whose closure remembers this backend user. |
| `llm/tools.py` | `get_my_leave_balance` | Accept no model arguments; call the reader for this user's own ID. Even HR uses their own ID here. |
| `llm/tool_preview.py` | `select_leave_tool(question, user)` | Make the first model call, check selection, and retain the model, tool, original messages and original AIMessage. |
| `llm/tool_preview.py` | `LeaveToolSelection` | A dataclass: a small container retaining those objects for the next step. |
| `llm/tool_preview.py` | `preview_leave_tool_call(...)` | Keep the existing preview interface: return checked name/args without execution. |
| `llm/tool_execution.py` | `execute_leave_tool_calls(...)` | Execute only the known own-balance tool, at most once; validate its output and target ID. |
| `llm/tool_execution.py` | `run_leave_tool(...)` | Keep the existing one-call selection/execution command returning balance JSON. |
| `services/leave_service.py` | `get_leave_balance(...)` | Check permission, read the same target's CSV record, and return only remaining days and provenance. |
| `llm/tool_answer.py` | `answer_leave_question(...)` | Coordinate selection, execution, ToolMessage, second request and final validation. |
| `models/leave.py` | `LeaveToolAnswer` | Pydantic output schema: balance fields plus the answer sentence. |
| `llm/tool_answer.py` | `validate_leave_answer(...)` | Reject schema errors, changed employee/balances/source and unsupported prose. |
| `core/logger.py` | `invoke_model(...)` | Log start/return/failure and duration without logging question, balance, credentials or response text. |
| `core/config.py`, `llm/provider.py` | `Settings`, `build_model(...)` | Use existing selected Gemini/Qwen provider, configured model ID, endpoint and credentials. |

## Step-by-step example

### 1. Establish demo context

The CLI uses `load_demo_user("E002")`. The CSV supplies the role. The question
cannot override that role. This is still a developer-controlled demo selection,
not a verified login session; do not expose it as an authentication endpoint.

### 2. Create and describe the tool

```python
balance_tool = create_leave_balance_tool(user)
model_with_tools = model.bind_tools([balance_tool])
```

Creating or binding the tool does not run it. Its empty schema exposes no user
ID, role or target parameter. The inner function remembers `user` through a
Python closure, so separate tool instances retain separate users.

### 3. Ask the model to select

```python
response = invoke_model(model_with_tools, messages, operation="tool_selection")
```

The response may contain:

```python
{"name": "get_my_leave_balance", "args": {}, "id": "call_example"}
```

Python validates the AIMessage, rejects malformed/multiple calls, checks the
tool allowlist and validates empty arguments. No selection skips execution and
the second request. A missing/blank ID stops the conversational flow before the
record is read; preview-only mode may display an ID placeholder.

`select_leave_tool()` keeps the original AIMessage, including provider metadata.
Rebuilding it from only name/args can lose the ID or provider-specific fields.

### 4. Execute once

```python
result = balance_tool.invoke({})
```

This is the actual tool execution. It calls the existing authorized CSV reader.
Python verifies the output schema and that its employee ID matches the current
user before any balance is sent to the answer model. Unknown records, invalid
days and permission failures stop processing; they do not become zero balances.

### 5. Construct ToolMessage

```python
tool_message = ToolMessage(
    name=selection.balance_tool.name,
    tool_call_id=call_id,
    content=balance.model_dump_json(),
)
```

`content` is the validated balance serialized to JSON. `tool_call_id` is the
original request's ID, unchanged. It links this result to that specific request.
The ID is neither an employee ID nor an authentication token.

### 6. Return the conversation to the model

The second request has this exact order:

```text
SYSTEM: original selection rules
HUMAN: original question
AI: original tool request, including its ID and provider metadata
TOOL: validated result with the matching tool_call_id
HUMAN: final-answer format instructions
```

The code uses the same configured base model with
`with_structured_output(LeaveToolAnswer, method="function_calling")` and logs
the request as `operation=leave_answer`. This structured-output call produces
the answer object; it does not dispatch another employee-data operation.
The authorized balance and source are sent to the selected provider in this
second request. Only fictional data is used in this exercise.

### 7. Validate before display

The final object must have the same employee ID, annual/sick remaining days and
source as the tool. It must also use exactly:

```text
You have <annual> annual leave <day/days> and <sick> sick leave <day/days> remaining.
```

Each unit is singular only when its value is 1. This intentionally narrow first
version rejects paraphrases and extra sentences, even if a human might accept
them. Exact formatting gives us a deterministic check against wrong numbers,
swapped leave types and unsupported claims. No unvalidated streaming occurs.
An invalid final response is withheld with a safe error; there are no retries.

## Call counts and errors

| Situation | Model invocations | Balance executions |
| --- | --- | --- |
| Invalid question/context | 0 | 0 |
| Valid response with no tool selected | 1 | 0 |
| Invalid selection or missing call ID | 1 | 0 |
| Authorized record read fails | 1 | At most 1 attempted |
| Full successful round trip | 2 | 1 |
| Final request/output fails | 2 attempted | 1 |

Logs go to stderr; the checked answer goes to stdout. A returned invocation is
not yet proof that output validation passed. API/parsing failures show safe
diagnostics; schema or factual mismatches stop display after the request returns.
No live API call was made by the assistant to verify this new round trip.

## Existing commands and project boundaries

```bash
# Selection only: one model call, no execution
uv run company-rag tool-preview --demo-user E002

# Selection and execution: one model call, balance JSON
uv run company-rag tool-execute --demo-user E002

# Full round trip: two model calls, checked sentence
uv run company-rag leave --demo-user E002

# Full round trip with checked JSON output for debugging
uv run company-rag leave --demo-user E002 --json
```

This remains separate from policy PDF RAG. No loader, chunking, embeddings or
Qdrant search runs for a leave-balance request. The policy-answer CLI and its
scope/injection classifier are unchanged. This flow validates question shape,
tool proposals, backend permissions and output; it does not yet run the separate
scope/injection classifier. Combined routing requires explicitly revisiting that
classifier's policy-only rules. Authentication, PostgreSQL, LangGraph, judges,
retry loops, APIs and agents remain deferred.

## Verification

Implementation verification: `uv sync` succeeded, 270 offline tests passed,
Ruff lint passed, and source/test formatting passed. The full repository format
check still flags only the pre-existing paused weather exercise; it was left
unchanged. One import-order issue introduced during the refactor was corrected.

`tests/test_tool_answer.py` uses mocked models and temporary fictional CSV data
with network connections blocked. It checks original history/metadata retention,
matching call IDs, one execution/two calls, no-selection behavior, missing IDs,
rejected arguments/tools, record failures, wrong employee/numbers/source/prose,
malformed responses, safe errors and both CLI output modes.

```bash
uv run pytest tests/test_tool_answer.py -v
```

References: [Official ToolMessage API](https://reference.langchain.com/python/langchain-core/messages/tool/ToolMessage)
and [Gemini structured-output API](https://reference.langchain.com/python/langchain-google-genai/chat_models/ChatGoogleGenerativeAI/with_structured_output).
