# Phase 00 verification — 2026-12-12

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

## Current status

The earlier network blocker is resolved. `uv.lock` is present. After adding the
Gemini enable switch, verification in this workspace succeeded:

```text
uv sync: Resolved 57 packages; Checked 55 packages
uv run pytest: 17 passed in 0.65s
uv run ruff check .: All checks passed!
uv run ruff format --check .: 7 files already formatted
```

These commands used `UV_CACHE_DIR=.uv-cache`. The user also reported a successful
live Gemini smoke before this change. No live API call was made for the switch.
New offline tests cover disabled Gemini selecting Qwen without Gemini credentials,
missing Qwen settings, enabled provider selection and invalid boolean values.

An API key found in `.env.example` was removed from that template. Rotate the
exposed key; store its replacement only in the ignored `.env` file.

The records below describe the earlier initialization attempts, not the current
verification status.

The directory was empty at inspection. No existing project files or parent
AGENTS.md instructions were found. It is not a Git repository; no commits were
made. `uv 0.13.10` located installed CPython `3.12.12` and created `.venv`.

## Actual results

| Check | Result |
| --- | --- |
| Python 3.12 AST parsing of all four source/test files | Passed |
| Python `tomllib` parsing of `pyproject.toml` | Passed |
| Standalone cached Ruff 0.17.3: `ruff check src tests` | `All checks passed!` |
| Standalone cached Ruff 0.17.3: `ruff format --check src tests` | `4 files already formatted` |
| `UV_CACHE_DIR=.uv-cache uv sync` | Failed, exit 2: PyPI DNS resolution unavailable |
| `UV_CACHE_DIR=.uv-cache uv run pytest` | Failed, exit 2 during dependency resolution; tests did not run |
| `uv sync --offline` using a writable copy of the preexisting cache | Failed, exit 1: `langchain-core` absent from cache |
| `uv run ruff check .` and `uv run ruff format --check .` with that offline cache | Failed, exit 1 during dependency resolution |
| Live Gemini/Qwen smoke | Not run; no credentials or model IDs supplied |

The default uv cache was not writable under the sandbox. A workspace cache was
used for online attempts. A copy of the existing cache under `/private/tmp` was
used for an offline attempt and to locate the standalone Ruff binary. No sandbox
permission change was requested.

Representative online error:

```text
error: Request failed after 3 retries
cause: Failed to fetch: https://pypi.org/simple/ruff/
cause: dns error
cause: failed to lookup address information: nodename nor servname provided, or not known
```

The pytest attempt similarly failed fetching `langchain-google-genai`. No test
success is claimed. Official documentation was accessible through the web tool,
but the terminal used by uv could not access PyPI. Package-family/API review is
complete; installed-version interoperability remains unverified.

## Remaining Phase 00 work in a network-enabled terminal

```sh
export UV_CACHE_DIR="$PWD/.uv-cache"
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

The first successful sync must generate the real `uv.lock`. No placeholder lock
was created: it would not provide a valid dependency resolution. Review and commit
that lockfile along with the scaffold once these checks succeed. Keep `.env` and
credentials untracked. An optional live smoke can then be run with your own
verified model IDs. Do not proceed to later phases until explicitly requested.

## Repository and README follow-up review

Rechecked the repository after the requested README review:

- Confirmed the file is named `README.md`, matching `pyproject.toml`.
- Checked local README links and all required scaffold paths: passed. `uv.lock`
  remains absent and is now explicitly marked pending in the README file guide.
- Checked Python syntax and TOML parsing again: passed.
- Ran cached standalone Ruff against the project: `All checks passed!` and
  `7 files already formatted`.
- Retried `UV_CACHE_DIR=.uv-cache uv sync`: exit 2, DNS failure fetching
  `https://pypi.org/simple/pydantic/`.
- Retried `UV_CACHE_DIR=.uv-cache uv run pytest`: exit 2, DNS failure fetching
  `https://pypi.org/simple/pydantic-settings/`. Tests still did not run.
- Retried both `uv run ruff` commands with the workspace cache in offline mode:
  dependency resolution still fails because required packages are not cached.

README corrections clarify the incomplete verification status, preserve an
existing `.env` with `cp -n`, explain Qwen selection and distinguish provider-free
CLI help from dependency installation performed by uv. Ruff now explicitly
excludes `.uv-cache`. No later-phase implementation was added.
