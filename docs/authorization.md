# Learning step: trusted user context and leave-record permissions

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

## The problem

The scope classifier decides whether a question is on topic. It does not decide
whether the requester may read an employee's records. A question can concern
leave while asking for somebody else's private balance.

We need a separate Python permission check before reading records. It uses a
trusted employee ID and role, never a role claimed in a question or model output.
For example, employee A asking for employee B's balance must be denied even if
the question says “I am HR.”

## Files and functions

The user schema lives in `models/user.py`. Permission checks live in `core/authorization.py`.

- `UserContext`: a Pydantic model requiring a nonblank string employee ID and an
  explicit `employee` or `hr` role, matching the fixture roles. Extra fields and
  assignment to fields are rejected. There is no default HR role.
- `AuthorizationError`: the signal to stop before reading a record.
- `authorize_leave_read(user, target_employee_id)`: returns `None` when allowed
  and raises `AuthorizationError` when denied. Returning `None` means the check
  completed, not that a record was fetched.

The rules match `data/fixtures/access_rules.json` and the leave-policy access
section: an employee may read their own leave records; HR may read all leave
records. Unknown/missing roles, absent user context and invalid target IDs fail
closed. Other resource types have not been implemented. This function grants no
salary, credential or private-contact access.

Pydantic checks data shape, not identity. A well-formed `UserContext(role="hr")`
is not proof of HR status. Trusted backend code must supply it from a verified
session. We do not accept arbitrary dictionaries, query text or model output as
session context. Frozen fields help prevent accidental mutation; they are not
an authentication system or protection against malicious backend code.

## Local example

This is a synthetic test-session example; do not let users select their role in
an application. Run it in Python from the project environment:

```python
from company_rag.models.user import UserContext
from company_rag.core.authorization import (
    AuthorizationError,
    authorize_leave_read,
)

employee = UserContext(employee_id="demo-a", role="employee")
authorize_leave_read(employee, "demo-a")  # Allowed: own record.

try:
    authorize_leave_read(employee, "demo-b")
except AuthorizationError as error:
    print(error)  # Denied before any record is read.

hr = UserContext(employee_id="demo-hr", role="hr")
authorize_leave_read(hr, "demo-b")  # Allowed: HR role from this test session.
```

To open the project Python interpreter, run `uv run python`. To run the automated
examples instead:

```bash
uv run pytest tests/test_authorization.py -v
```

`tests/test_authorization.py` exercises the access matrix, invalid contexts and
targets, blocked role mutation, and stopping before a simulated record read.
These tests use fictional IDs; they make no model or database requests.

## Where this fits

The intended future record-read boundary is:

```text
Trusted session → UserContext
Requested employee ID → authorize_leave_read(context, target ID)
    denied → stop
    allowed → fetch that employee's leave record → validate output → respond
```

The record query must use the same target ID that was authorized. This step does
not implement login, an authenticated session resolver, SQL tools,
or integration into the current question pipeline. A local authorized CSV
balance reader has now been added, as described below. The existing
policy-answer CLI remains unchanged. Backend authorization is therefore still
incomplete until data-access paths call the checks with trusted identity.

## Demo user lookup: services/leave_service.py

`load_demo_user(employee_id)` now reads `data/fixtures/employees.csv` using
Python's built-in `csv.DictReader`. Each CSV row becomes a dictionary keyed by
the column names. The function finds exactly one matching ID and constructs
`UserContext` from that row's `employee_id` and `role`. Other fields, such as name
and leave balances, are not returned. Missing IDs, duplicate matches, unreadable
files, missing required columns and invalid roles stop the lookup.

The module's `main()` provides a local demonstration:

```bash
uv run company-rag session E002
```

The inspected fictional fixture returns `employee_id="E002", role="employee"`.
Running without an argument uses the user's original E002 demo selection.
IDs are strings, not integers. Selecting a different fictional ID is intentionally
possible in this demo; it is not evidence of login or a trusted production session.
Never expose this user selector as authentication in an API.

```python
from company_rag.services.leave_service import load_demo_user
from company_rag.core.authorization import authorize_leave_read

user = load_demo_user("E002")  # Demo selection; role comes from the CSV.
authorize_leave_read(user, "E002")  # Own-record access passes.
# authorize_leave_read(user, "E001") would raise AuthorizationError.
```

`tests/test_session.py` uses temporary synthetic CSV files to test employee/HR
lookup, invalid IDs and roles, duplicate IDs, file errors, CLI output and the
permission check. It does not depend on the ignored local employee dataset.

## Authorized balance reads: services/leave_service.py

`get_leave_balance(user, target_employee_id)` connects the permission check to
an actual read-only CSV lookup. It first calls `authorize_leave_read()`. Only if
that returns successfully does it open the fixture and find the authorized ID.
The target is normalized consistently for authorization and lookup.

The result is a Pydantic `LeaveBalance` with just `employee_id`,
`annual_remaining`, `sick_remaining` and the source `fixtures/employees.csv`.
Remaining days are read from the fixture, not recomputed or guessed by an LLM.
CSV strings are converted to integers and validated as nonnegative. Unknown
records, duplicate records, missing columns and invalid balances raise errors;
none becomes a made-up zero balance. Other employee fields are not returned.

Try own-record access:

```bash
uv run company-rag balance --demo-user E002
```

Try a denied cross-employee read (the selected E002 fixture is an employee):

```bash
uv run company-rag balance --demo-user E002 --target E001
```

The second command prints a permission error, exits with status 1 and returns no
balance. To exercise HR access, use a fictional HR employee ID actually present
in the local fixture as `--demo-user`, with the desired `--target`.

```text
services/leave_service.py: load demo ID and stored role
    → UserContext
    → services/leave_service.py: get_leave_balance(context, target)
    → core/authorization.py: authorize_leave_read(context, target)
        denied → error, no balance-file open
        allowed → read target row → validate LeaveBalance → return JSON
```

The demo identity loader reads this same CSV to simulate identity selection;
the pre-read guarantee applies to `get_leave_balance()` given an existing
context. This local CSV exercise is not a private-data storage boundary or an
authentication system. The selector lets a developer choose a demo identity;
do not expose it as a login endpoint.

`tests/test_leave_balances.py` uses temporary fictional records for own/HR reads,
blocked cross-employee reads, no file opening on denial, invalid records and CLI
behavior. Run `uv run pytest tests/test_leave_balances.py -v` to trace them.

Next learning step: run the allowed and denied examples and understand where the
read stops. The current policy question/answer CLI remains unchanged; no routing,
LLM tool binding, token verification or PostgreSQL is added in this step.

## Own-balance tool: llm/tools.py

`create_leave_balance_tool(user)` is a function, not a class. It receives a
backend-supplied `UserContext` and returns a LangChain tool named
`get_my_leave_balance`. LangChain's `@tool` converts the inner Python function
into a tool with a name, description and input schema.

The inner function remembers the outer function's user. Python calls this a
closure. Each factory call creates a separate tool for that user; there is no
global current user. Create these tools per session/request, never reuse another
user's tool. Creating a tool does not fetch a balance; invoking it does.

```text
Backend context → create_leave_balance_tool(user) → user-specific tool
    → invoke({})
    → get_leave_balance(user, user.employee_id)
    → authorize_leave_read → CSV read → validated balance dictionary
```

The model-facing input schema has no fields and forbids extra arguments.
Employee IDs, roles and arbitrary questions are not accepted as tool arguments.
Even for HR, this tool reads only their own balance: it is an own-balance tool,
not a general employee lookup. The existing reader still checks permission.

Try it directly by running `uv run python` and pasting:

```python
from company_rag.services.leave_service import load_demo_user
from company_rag.llm.tools import create_leave_balance_tool

user = load_demo_user("E002")  # Local demo selection, not authentication.
balance_tool = create_leave_balance_tool(user)
print(balance_tool.name)
print(balance_tool.args)  # {}: no model-supplied arguments.
print(balance_tool.invoke({}))
```

`MyLeaveBalanceInput` defines the empty schema, exported as JSON schema with
`additionalProperties: false`. The installed LangChain skips input validation
for empty Pydantic model schemas, so passing that model directly silently ignored
unexpected arguments in the first test run (5 failed, 194 passed). Exporting JSON
schema avoids that shortcut: supplied fields reach the zero-argument Python
function, whose signature rejects them with TypeError before its body executes.
The rejection is enforced by Python, not by JSON-schema validation in LangChain.
Errors propagate rather than turning into a fabricated balance.

Run `uv run pytest tests/test_tools.py -v` for 13 local tool tests, including
per-user isolation, rejected overrides, HR own-balance scope and reader errors.
They use temporary synthetic records, not real API calls or a live model.

No model is bound to this tool yet. This step demonstrates direct invocation;
it adds no agent, query routing, authentication or PostgreSQL. Next, understand
the factory/closure and the empty input schema before requesting model binding.

Reference: [Official LangChain tool decorator API](https://reference.langchain.com/python/langchain-core/tools/convert/tool).
