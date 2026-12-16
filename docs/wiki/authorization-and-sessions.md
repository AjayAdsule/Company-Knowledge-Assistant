# Authorization and demo sessions

> Keep identity and permissions in backend code, independent of model claims.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

A question saying I am HR must not grant access to another employee record.

## Source and responsibility

`src/company_rag/authorization.py: UserContext/authorize_leave_read; session.py: load_demo_user; leave_balances.py: get_leave_balance`

Current source paths are authoritative; the layered folders are only scaffolded.

## Flow

```text
Demo ID → CSV stored role → UserContext → authorize target → read same target → validated minimal balance.
```

## Inputs, outputs and settings

Employees read their own leave records; HR can read all through the reader. The own-balance tool always targets its own user, including HR.

## Try it

```text
uv run python -m company_rag.leave_balances --demo-user E002
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

The demo selector is not authentication. Role validation does not prove login. Duplicate/unknown IDs and invalid records raise errors; they do not produce a zero balance.

## Progress

Permission checks protect the CSV balance reader and have offline denial tests. Real token/session verification and API ownership checks remain pending.
