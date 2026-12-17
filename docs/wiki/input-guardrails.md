# Input guardrails

> Validate question shape, then classify supported policy scope and injection attempts before retrieval.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

Bad input should fail early, and unsupported instructions should stop before embeddings or vector search.

## Source and responsibility

Pydantic contract definitions now live in [models/](models.md). Original modules
retain compatibility imports.

`src/company_rag/input_guardrails.py: QuestionInput/validate_question; scope_guardrails.py: ScopeDecision/guard_question`

## Flow

```text
Strict string → trim → nonblank/length check → classifier structured output → allow or stop.
```

## Inputs, outputs and settings

MAX_QUESTION_LENGTH defaults to 2000. Decisions: allow, out_of_scope, needs_clarification, injection_attempt. GUARDRAIL_PROVIDER and GUARDRAIL_MODEL select a separate classifier.

## Try it

```text
uv run python -m company_rag.prompts
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

Classifier/API/schema errors stop retrieval. Classification is probabilistic and cannot grant access. The separate leave-tool flow does not run this policy-only classifier yet.

## Progress

Implemented and mocked offline; some user live decisions verified. Combined API scope and independent document access remain pending.
