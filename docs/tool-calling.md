# Learning step: bind a tool and inspect the model's request

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

For the complete implemented round trip, read [tool.md](tool.md). The sections
below retain the step-by-step learning history. tool_answer.py now adds the
second model call and checked conversational output; live verification of that
new command is pending.

## Why this step exists

We can invoke the own-balance tool manually. Now the model needs a way to request
that operation for a question such as “How much annual leave do I have left?”
The model cannot know the stored balance from policy PDFs.

Binding and execution are separate operations. `bind_tools([balance_tool])`
provides the tool definition to the model. The model can return a proposed call
in `AIMessage.tool_calls`. Python must validate that proposal before deciding to
execute anything. Binding alone does not execute the function.

## What tool_preview.py does

`preview_leave_tool_call(question, user)`:

1. Validates the question's type, whitespace and length.
2. Creates the own-balance tool for the backend-supplied context.
3. Constructs the selected Gemini or Qwen model using existing environment
   settings; no model ID or credential defaults are added.
4. Binds only that tool and prepares a ChatPromptTemplate.
5. Makes one model request.
6. Checks that the response is an AIMessage with no malformed tool calls and
   at most one parsed call.
7. Allows only `get_my_leave_balance` with empty arguments. The empty Pydantic
   schema is explicitly validated here, rejecting attempted ID/role overrides.
8. Returns only the checked name and empty arguments. It never invokes the tool
   or prints arbitrary model text.

The model can choose no tool; the result is an empty list. This is not proof
that a safety classifier approved or blocked the question, and no balance answer
has been produced. Provider or malformed-selection errors stop the exercise.

```text
Local demo user → UserContext → create_leave_balance_tool(user)
Question → local schema/length validation → ChatPromptTemplate
    → build_model(Settings()) → bind_tools([balance_tool])
    → one model request → validate proposed name and arguments
    → print tool_calls and executed=false
    → STOP: no tool execution, no balance read, no answer-generation call
```

The demo identity loader reads the fixture to select ID/role before the model
request. It does not send fixture rows or the stored balance to the model.

## Run the exercise

From the project root:

```bash
uv run python -m company_rag.tool_preview --demo-user E002
```

At the prompt, ask:

```text
How much annual leave do I have left?
```

For a successful own-balance selection, the expected shape is:

```json
{
  "tool_calls": [{"name": "get_my_leave_balance", "args": {}}],
  "executed": false
}
```

The user verified this exact selection shape in a live run using demo user E002
and the question above. No balance was read or returned. This establishes one
successful tool-selection example, not tool execution or general intent accuracy.
The provider/model ID was not included in the shared terminal output.

The command makes a live
request to the configured provider and can incur charges. It uses the existing
AI_PROVIDER/GEMINI_ENABLED selection, credentials, endpoint and model ID. That
actual model/account/region must support tool calling. No Qdrant server is needed.
Do not enter credentials or sensitive records into the question.

Then try a general policy question or an unrelated topic. The model is instructed
not to request the personal-balance tool. Record what actually happens; a correct
name with empty arguments does not by itself prove the user's intent was safe.
The preview never executes the proposal, even if the model selects incorrectly.

## Boundaries and verification

This is a separate teaching exercise. It does not modify the policy classifier
or policy-answer CLI. The existing classifier blocks actual employee-record
requests; it must be revisited explicitly before any future combined pipeline.
There is no authenticated session, automatic execution, router, agent loop,
ToolMessage round trip, retry workflow or PostgreSQL in this step.

`tests/test_tool_preview.py` uses mocked models, disables network connections,
and verifies binding, checked selection, no execution, argument/name rejection,
multiple/malformed calls, local validation and safe provider errors. Run:

```bash
uv run pytest tests/test_tool_preview.py -v
```

Next: run the preview and inspect the selection. After that, agree on a separate
step for controlled execution and returning tool results. Do not execute arbitrary
names from a model response or allow model-supplied session identity.

References: [LangChain tool calling](https://docs.langchain.com/oss/python/langchain/models#tool-calling)
and [Gemini bind_tools API](https://reference.langchain.com/python/langchain-google-genai/chat_models/ChatGoogleGenerativeAI/bind_tools).

## Resumed step: controlled execution in tool_execution.py

The earlier preview remains selection-only. A separate command now executes the
checked own-balance request and returns its data directly:

```bash
uv run python -m company_rag.tool_execution --demo-user E002
```

Ask “How much annual leave do I have left?” This makes one model-selection
request. If the model selects the permitted tool, Python executes it once.
The user verified a live E002 execution returning executed=true with 24 annual
days and 1 sick day remaining, source fixtures/employees.csv. These are observed
fixture values, not fixed entitlements or defaults. No Qdrant server is needed.

`run_leave_tool(question, user)` has this flow:

```text
preview_leave_tool_call(question, user)
    → one model request → checked name and empty arguments
    → no call? return None, with executed=false and result=null
    → create local own-balance tool for the same backend context
    → recheck allowlisted name, count and empty arguments
    → balance_tool.invoke({})                  ← execution happens here
    → get_leave_balance(user, user.employee_id)
    → authorize_leave_read → read CSV → validate remaining days
    → validate returned LeaveBalance and match current employee ID
    → return JSON with executed=true and result containing that balance
```

The preview creates one tool to describe it to the model. Execution creates a
fresh tool bound to the same context; creating a tool does not read balances or
make a model request. The execution wrapper never looks up arbitrary Python
functions by a model-provided name. Unknown names, extra arguments, multiple calls,
record/permission errors and invalid or wrong-employee output stop the request.
There are no retries. A declined tool selection returns no balance, not zero days.

The JSON result contains employee ID, annual/sick days remaining and source.
Values come from the selected fictional employee's fixture record; no example
balance is hardcoded. No conversational answer is generated, and the retrieved
balance is not sent back to the model in this step.

`tests/test_tool_execution.py` tests the real preview/tool/CSV path with a mocked
model and temporary synthetic records. It covers employee/HR own-record reads,
per-user results, exactly one execution, no read on invalid selection, no execution
on no selection, errors and returned-output validation. Network access is disabled.

This is still a local demo identity selector, not authentication. The existing
policy-answer CLI and its classifier remain unchanged. Understanding the single
execution is complete for one live example. The weather exercise is paused.
The next company-project learning topic is a ToolMessage round trip: preserve
the original model request and its tool_call_id, attach the validated result,
and request a final answer. This requires a second model call and sends the
authorized balance to the configured provider. It is not implemented yet.
Combined policy/employee routing and authentication remain later steps.

## Model-call logging and the tool ID debug fix

The user confirmed a successful preview with a provider tool-call ID. A preceding
debug attempt failed because it indexed `requested_call['call']`; the normalized
tool-call field is `id`. That local KeyError happened after a model response,
inside the request's try block, so the old message misleadingly called it a
model-request failure. The user's correction to `id` worked.

The temporary stdout prints have now been replaced by logging after response,
tool-name and argument validation. A missing ID uses a diagnostic placeholder
instead of raising KeyError. Standard provider IDs containing letters, numbers,
underscores or hyphens are shown; other forms are represented by a placeholder.
The ID is still diagnostic metadata here, not yet preserved for a ToolMessage.

`llm_logging.py` uses Python's standard logging library, with no new package.
`invoke_model(model, messages, operation=...)` wraps the existing invoke call:

- INFO: invocation started, with operation name.
- INFO: invocation returned, with elapsed milliseconds.
- ERROR: invocation failed, with elapsed time, exception class, valid HTTP status
  if available, allowlisted provider error code if available, and final traceback
  filename/line. It preserves and re-raises the original exception without retry.

The four project model-call paths use this helper: smoke, scope classifier,
answer generation and tool selection. Structured-output operations include local
parsing in the invocation; a failure does not necessarily mean the provider never
responded. A start event means an invoke attempt, not proof the HTTP request
reached the provider. Post-response validation has separate error messages.

Run the same preview command and question as before. Expected log-event shapes
(timings and IDs vary) include:

```text
INFO company_rag.llm: LLM invocation started operation=tool_selection
INFO company_rag.llm: LLM invocation returned operation=tool_selection duration_ms=...
INFO company_rag.llm: Tool selection checked name=get_my_leave_balance tool_call_id=call_...
```

Logs include timestamps and go to stderr; stdout remains the JSON result. They
are terminal logs, not stored log files. The helper configures only company_rag
logging, not SDK/HTTP debug logging. It never prints prompts, question text,
balances, API keys, endpoints, response bodies, raw exception messages or local
variable values. A known KeyError field name can be included safely. Unknown
provider error-code strings are omitted. This supplies diagnostic facts without
dumping sensitive SDK error payloads; it is not a full raw traceback.

Logging tests verify one start/finish, failure metadata, re-raising, no retries,
no duplicate handlers and omission of request/response/error secrets. Preview
tests also distinguish returned-response validation failures from invocation
failures and verify the ID log without corrupting JSON output.

The user verified these logs in a live preview: invocation start, return after
1992.9 ms, and a checked own-balance tool ID, with executed=false. Terminal colors
have now been added: cyan for starts/information, green for returned responses
and checked selections, yellow for warnings and red for errors. The text labels
remain present. Colors use the standard library and apply only when stderr is a
terminal. Redirected logs, TERM=dumb and the presence of NO_COLOR produce plain
text. JSON on stdout is unchanged. To disable colors explicitly:

```bash
NO_COLOR=1 uv run python -m company_rag.tool_preview --demo-user E002
```
