# Authorization and demo sessions

> Keep identity and permissions in backend code, independent of model claims.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

A question saying I am HR must not grant access to another employee record.

## Source and responsibility

Pydantic contract definitions live in [models](models.md).

`src/company_rag/core/authorization.py: authorize_leave_read; schemas/user.py: UserContext; services/leave_service.py: load_demo_user/get_leave_balance; repositories/employee_repository.py: find_records`

## Flow

```text
Demo ID → CSV stored role → UserContext → authorize target → read same target → validated minimal balance.
```

## Inputs, outputs and settings

Employees read their own leave records; HR can read all through the reader. The own-balance tool always targets its own user, including HR.

## Try it

```text
uv run company-rag balance --demo-user E002
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

The demo selector is not authentication. Role validation does not prove login. Duplicate/unknown IDs and invalid records raise errors; they do not produce a zero balance.

## Progress

Permission checks protect the CSV balance reader and have offline denial tests. HTTP JWT verification and upload ownership are now implemented separately; see [authentication](authentication.md). Registered accounts are not automatically linked to fictional employee records.
