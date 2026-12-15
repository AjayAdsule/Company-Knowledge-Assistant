#!/usr/bin/env bash
# Save the reviewed 2026-12-15 checkpoint as separate commits by purpose.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

if ! git diff --cached --quiet; then
    echo "The Git index already contains staged changes. Review them before running this script." >&2
    exit 1
fi

commit_group() {
    local commit_title="$1"
    shift
    git add -- "$@"
    if git diff --cached --quiet; then
        echo "No pending changes for: $commit_title"
        return
    fi
    git commit -m "$commit_title"
}

commit_group "feat(auth): enforce own-record and HR leave permissions" \
    src/company_rag/authorization.py \
    tests/test_authorization.py

commit_group "feat(session): resolve fictional demo identities from employee fixtures" \
    src/company_rag/session.py \
    tests/test_session.py

commit_group "feat(leave): authorize CSV balance reads and validate minimal results" \
    src/company_rag/leave_balances.py \
    tests/test_leave_balances.py

commit_group "feat(logging): trace model invocations with safe colored diagnostics" \
    src/company_rag/llm_logging.py \
    src/company_rag/cli.py \
    src/company_rag/scope_guardrails.py \
    src/company_rag/answer_generation.py \
    tests/test_llm_logging.py

commit_group "feat(tools): bind own-balance tools to backend user context" \
    src/company_rag/tools.py \
    tests/test_tools.py

commit_group "feat(tool-preview): validate model tool requests without execution" \
    src/company_rag/tool_preview.py \
    tests/test_tool_preview.py

commit_group "feat(tool-execution): execute one checked own-balance request" \
    src/company_rag/tool_execution.py \
    tests/test_tool_execution.py

# Preserve the user's paused exercise exactly as written, including its known
# Ruff formatting failure. This separate commit records a learning checkpoint.
commit_group "chore(learning): save the paused weather tool-binding exercise" \
    scripts/tool_calling_exercise.py

commit_group "docs(project): save tool execution and colored logging handoff" \
    AGENTS.md \
    docs/authorization.md \
    docs/tool-calling.md \
    docs/flow.md \
    docs/project-handoff.md \
    scripts/commit-checkpoint.sh

git status --short
