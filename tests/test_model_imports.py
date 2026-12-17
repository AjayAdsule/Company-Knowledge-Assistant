"""Legacy imports must reference the same canonical contracts after migration."""

from importlib import import_module

import pytest


@pytest.mark.parametrize(
    ("legacy", "canonical", "name"),
    [
        ("core.authorization", "user", "UserContext"),
        ("guardrails.input", "query", "QuestionInput"),
        ("answer_generation", "answers", "Citation"),
        ("answer_generation", "answers", "Answer"),
        ("guardrails.scope", "guardrails", "ScopeDecision"),
        ("leave_balances", "leave", "LeaveBalance"),
        ("llm.tool_answer", "leave", "LeaveToolAnswer"),
        ("llm.tools", "tools", "MyLeaveBalanceInput"),
    ],
)
def test_legacy_and_new_imports_share_one_model_class(legacy, canonical, name):
    old_class = getattr(import_module(f"company_rag.{legacy}"), name)
    new_class = getattr(import_module(f"company_rag.models.{canonical}"), name)
    assert old_class is new_class
    assert new_class.__module__ == f"company_rag.models.{canonical}"
