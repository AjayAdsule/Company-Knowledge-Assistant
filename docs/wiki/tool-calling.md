# Tool calling and ToolMessage

> Let the model request a narrow operation while Python controls identity, execution and output.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Policy PDFs describe entitlements but cannot provide an employee current remaining balance. A tool reads authorized records.

## Source and responsibility

Pydantic contract definitions now live in [models/](models.md). Original modules
retain compatibility imports.

`src/company_rag/tools.py; tool_preview.py; tool_execution.py; tool_answer.py`

## Flow

```text
Call 1 selects tool → validate name/empty args/ID → execute once → validate balance → matching ToolMessage → call 2 → checked final sentence.
```

## Inputs, outputs and settings

create_leave_balance_tool(user) is a factory function. Its closure remembers backend context. The returned tool accepts no employee ID or role from the model.

## Try it

```text
uv run python -m company_rag.tool_answer --demo-user E002
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

Preserve the original AIMessage/history and match tool_call_id. Final employee, numbers, source and exact sentence must match the tool. No retry loop; unsupported paraphrases are rejected in this narrow version.

## Progress

Preview and direct execution verified live by user. Full conversational round trip has offline tests; live result remains unverified. See ../tool.md for the detailed implementation walkthrough.
