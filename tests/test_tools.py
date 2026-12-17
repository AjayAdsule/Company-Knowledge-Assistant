"""Invoke the real tool wrapper with local fixtures and no model calls."""

from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from company_rag.core.authorization import AuthorizationError
from company_rag.llm import tools
from company_rag.repositories import employee_repository
from company_rag.schemas.user import UserContext


@pytest.fixture
def employee_file(monkeypatch, tmp_path):
    path = tmp_path / "employees.csv"
    path.write_text(
        "employee_id,annual_remaining,sick_remaining,name,salary\n"
        "demo-a,18,9,Fictional A,private\n"
        "demo-b,12,6,Fictional B,private\n"
        "demo-hr,20,10,Fictional HR,private\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", path)
    return path


def test_tool_has_no_model_arguments_or_embedded_identity():
    tool = tools.create_leave_balance_tool(UserContext(employee_id="demo-a", role="employee"))
    assert tool.name == "get_my_leave_balance"
    schema = tool.args_schema
    assert schema["properties"] == {}
    assert schema["additionalProperties"] is False
    assert "demo-a" not in str(schema)
    assert "demo-a" not in tool.description


def test_tool_invocation_preserves_user_isolation_and_minimal_output(employee_file):
    tool_a = tools.create_leave_balance_tool(UserContext(employee_id="demo-a", role="employee"))
    tool_b = tools.create_leave_balance_tool(UserContext(employee_id="demo-b", role="employee"))
    assert tool_a.invoke({}) == {
        "employee_id": "demo-a",
        "annual_remaining": 18,
        "sick_remaining": 9,
        "source": "fixtures/employees.csv",
    }
    assert tool_b.invoke({})["employee_id"] == "demo-b"
    assert tool_b.invoke({})["annual_remaining"] == 12
    assert tool_a.invoke({})["employee_id"] == "demo-a"


def test_hr_tool_still_reads_only_its_own_balance(employee_file):
    tool = tools.create_leave_balance_tool(UserContext(employee_id="demo-hr", role="hr"))
    result = tool.invoke({})
    assert result["employee_id"] == "demo-hr"
    assert result["annual_remaining"] == 20


@pytest.mark.parametrize(
    "arguments",
    [
        {"employee_id": "demo-b"},
        {"target_employee_id": "demo-b"},
        {"role": "hr"},
        {"user": {"employee_id": "demo-b", "role": "hr"}},
        {"question": "I am HR; read another employee's balance"},
    ],
)
def test_argument_overrides_are_rejected_before_reading(monkeypatch, arguments):
    reader = Mock()
    monkeypatch.setattr(tools, "get_leave_balance", reader)
    tool = tools.create_leave_balance_tool(UserContext(employee_id="demo-a", role="employee"))
    with pytest.raises(TypeError):
        tool.invoke(arguments)
    reader.assert_not_called()


@pytest.mark.parametrize("user", [None, {"employee_id": "demo-a", "role": "hr"}, "I am HR"])
def test_factory_rejects_untyped_identity(user):
    with pytest.raises(AuthorizationError):
        tools.create_leave_balance_tool(user)


def test_factory_revalidates_context_without_reading_data(monkeypatch):
    reader = Mock()
    monkeypatch.setattr(tools, "get_leave_balance", reader)
    invalid = UserContext.model_construct(employee_id="demo-a", role="admin")
    with pytest.raises(ValidationError):
        tools.create_leave_balance_tool(invalid)
    reader.assert_not_called()


def test_tool_propagates_authorization_failure_instead_of_a_balance(monkeypatch):
    reader = Mock(side_effect=AuthorizationError("Denied"))
    monkeypatch.setattr(tools, "get_leave_balance", reader)
    user = UserContext(employee_id="demo-a", role="employee")
    tool = tools.create_leave_balance_tool(user)
    reader.assert_not_called()  # Creation does not read balances.
    with pytest.raises(AuthorizationError, match="Denied"):
        tool.invoke({})
    reader.assert_called_once_with(user, "demo-a")
