# Model-call logging

> Show invocation lifecycle and safe diagnostics without exposing prompts, balances or credentials.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

A provider failure and a local KeyError need different diagnosis; a single generic error hides that distinction.

## Source and responsibility

`src/company_rag/llm_logging.py: invoke_model/configure_logging/safe_error_details`

Current source paths are authoritative; the layered folders are only scaffolded.

## Flow

```text
Start event → model.invoke → return or failure event with duration → later validation events.
```

## Inputs, outputs and settings

Operations include smoke, scope_classifier, answer_generation, tool_selection and leave_answer. Logs use stderr; answer/JSON use stdout.

## Try it

```text
NO_COLOR=1 uv run python -m company_rag.tool_preview --demo-user E002
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

Start is an invocation attempt, not proof the provider received HTTP. Structured parsers may fail after a provider response. Logs omit raw exception bodies; known codes/status and source location are safe diagnostics.

## Progress

Implemented. Terminal colors: cyan information, green return/check, yellow warning, red error. NO_COLOR, redirected stderr and TERM=dumb disable colors.
