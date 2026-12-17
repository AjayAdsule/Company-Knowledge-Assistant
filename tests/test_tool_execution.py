"""Test one model-selected tool execution using local synthetic data and mocks."""

import json
import socket
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage

from company_rag import cli
from company_rag.core.authorization import AuthorizationError
from company_rag.llm import tool_execution, tool_preview
from company_rag.repositories import employee_repository
from company_rag.schemas.user import UserContext
from company_rag.services import leave_service


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setenv("MAX_QUESTION_LENGTH", "2000")

    def deny(*args, **kwargs):
        raise AssertionError("Execution tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket.socket, "connect_ex", deny)
    monkeypatch.setattr(socket, "create_connection", deny)


@pytest.fixture
def dependencies(monkeypatch, tmp_path):
    path = tmp_path / "employees.csv"
    path.write_text(
        "employee_id,role,annual_remaining,sick_remaining,name\n"
        "demo-a,employee,18,9,Fictional A\n"
        "demo-b,employee,12,6,Fictional B\n"
        "demo-hr,hr,20,10,Fictional HR\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", path)
    model = Mock()
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="Do not display raw model content",
        tool_calls=[{"name": "get_my_leave_balance", "args": {}, "id": "call-demo"}],
    )
    monkeypatch.setattr(tool_preview, "Settings", Mock())
    monkeypatch.setattr(tool_preview, "build_model", Mock(return_value=model))
    return model


@pytest.mark.parametrize(
    ("employee_id", "annual"), [("demo-a", 18), ("demo-b", 12), ("demo-hr", 20)]
)
def test_model_selection_executes_only_current_users_tool_once(
    dependencies, monkeypatch, employee_id, annual
):
    user = leave_service.load_demo_user(employee_id)
    original = tool_execution.create_leave_balance_tool(user)
    invocation = Mock(wraps=original.invoke)
    wrapper = Mock()
    wrapper.name = original.name
    wrapper.invoke = invocation
    monkeypatch.setattr(tool_execution, "create_leave_balance_tool", Mock(return_value=wrapper))

    result = tool_execution.run_leave_tool("How much leave do I have left?", user)

    assert result.employee_id == employee_id
    assert result.annual_remaining == annual
    assert set(result.model_dump()) == {
        "employee_id",
        "annual_remaining",
        "sick_remaining",
        "source",
    }
    invocation.assert_called_once_with({})
    dependencies.bind_tools.return_value.invoke.assert_called_once()


def test_no_selection_never_creates_execution_tool(dependencies, monkeypatch):
    dependencies.bind_tools.return_value.invoke.return_value = AIMessage(content="No tool needed")
    factory = Mock()
    monkeypatch.setattr(tool_execution, "create_leave_balance_tool", factory)
    user = UserContext(employee_id="demo-a", role="employee")
    assert tool_execution.run_leave_tool("What is the policy entitlement?", user) is None
    factory.assert_not_called()


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("read_file", {}),
        ("get_my_leave_balance", {"employee_id": "demo-b"}),
        ("get_my_leave_balance", {"role": "hr"}),
    ],
)
def test_rejected_model_proposal_never_opens_balance_file(dependencies, monkeypatch, name, args):
    dependencies.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": "call"}]
    )
    path = Mock()
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", path)
    with pytest.raises(tool_preview.ToolPreviewError):
        tool_execution.run_leave_tool(
            "A question", UserContext(employee_id="demo-a", role="employee")
        )
    path.open.assert_not_called()


@pytest.mark.parametrize(
    "result",
    [
        {"employee_id": "demo-b", "annual_remaining": 12, "sick_remaining": 6},
        {"employee_id": "demo-a", "annual_remaining": -1, "sick_remaining": 6},
        {"employee_id": "demo-a", "annual_remaining": 18, "sick_remaining": 6, "name": "private"},
        None,
    ],
)
def test_invalid_or_wrong_employee_output_is_blocked(dependencies, monkeypatch, result):
    tool = Mock()
    tool.name = "get_my_leave_balance"
    tool.invoke.return_value = result
    monkeypatch.setattr(tool_execution, "create_leave_balance_tool", Mock(return_value=tool))
    with pytest.raises(tool_execution.ToolExecutionError):
        tool_execution.run_leave_tool(
            "My balance?", UserContext(employee_id="demo-a", role="employee")
        )
    tool.invoke.assert_called_once_with({})


@pytest.mark.parametrize(
    "error",
    [AuthorizationError("Denied"), leave_service.LeaveBalanceError("Invalid balance")],
)
def test_permission_or_record_failure_is_not_retried(dependencies, monkeypatch, error):
    tool = Mock()
    tool.name = "get_my_leave_balance"
    tool.invoke.side_effect = error
    monkeypatch.setattr(tool_execution, "create_leave_balance_tool", Mock(return_value=tool))
    with pytest.raises(type(error)):
        tool_execution.run_leave_tool(
            "My balance?", UserContext(employee_id="demo-a", role="employee")
        )
    tool.invoke.assert_called_once_with({})


def test_unknown_execution_error_is_redacted(dependencies, monkeypatch):
    tool = Mock()
    tool.name = "get_my_leave_balance"
    tool.invoke.side_effect = RuntimeError("secret-provider-text")
    monkeypatch.setattr(tool_execution, "create_leave_balance_tool", Mock(return_value=tool))
    with pytest.raises(tool_execution.ToolExecutionError) as caught:
        tool_execution.run_leave_tool(
            "My balance?", UserContext(employee_id="demo-a", role="employee")
        )
    assert "secret" not in str(caught.value)


def test_cli_displays_validated_result_only(dependencies, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "How much annual leave do I have left?")
    assert cli.main(["tool-execute", "--demo-user", "demo-a"]) == 0
    output = capsys.readouterr()
    result = json.loads(output.out)
    assert result["executed"] is True
    assert result["result"]["employee_id"] == "demo-a"
    assert result["result"]["annual_remaining"] == 18
    assert "Do not display" not in output.out
    assert "LLM invocation started operation=tool_selection" in output.err
    assert "LLM invocation returned operation=tool_selection" in output.err


def test_cli_no_selection_returns_null_not_a_fabricated_balance(dependencies, monkeypatch, capsys):
    dependencies.bind_tools.return_value.invoke.return_value = AIMessage(content="No tool needed")
    monkeypatch.setattr("builtins.input", lambda _: "An unrelated question")
    assert cli.main(["tool-execute", "--demo-user", "demo-a"]) == 0
    assert json.loads(capsys.readouterr().out) == {"executed": False, "result": None}
