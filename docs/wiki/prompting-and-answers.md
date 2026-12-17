# Prompts and policy answers

> Build evidence-labelled prompts and return typed answers with checked citation pairs.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

A citation must refer to evidence actually retrieved; missing evidence should not become a fabricated answer.

## Source and responsibility

Pydantic contract definitions now live in [models/](models.md). Original modules
retain compatibility imports.

`src/company_rag/prompts.py: build_context/answer_prompt; services/policy_service.py: generate_answer/validate_citations`

## Flow

```text
Validated question → retrieval → source/page context → ChatPromptTemplate → configured model → Pydantic Answer → citation allowlist.
```

## Inputs, outputs and settings

Stored page 0 displays as page 1. Citations are exact relative source/page pairs. No chunks or an uncited answer returns the fixed insufficient-context response.

## Try it

```text
uv run python -m company_rag.answer_generation
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

Valid citation membership does not prove a sentence is true. General factual entailment, sensitive-data checks and document authorization are unfinished. No unvalidated streaming.

## Progress

Six-case manual regression passed after prompt clarification; earlier six errored attempts remain in baseline-results.md. Full 30-question evaluation is pending.
