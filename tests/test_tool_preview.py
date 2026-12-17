"""Test model tool selection with mocked models and disabled network access."""

import json
import socket
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from company_rag import cli
from company_rag.llm import tool_preview
from company_rag.schemas.user import UserContext
from company_rag.services import leave_service


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError("Tool preview unit tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket.socket, "connect_ex", deny)
    monkeypatch.setattr(socket, "create_connection", deny)


@pytest.fixture
def dependencies(monkeypatch):
    monkeypatch.setenv("MAX_QUESTION_LENGTH", "2000")
    user = UserContext(employee_id="demo-a", role="employee")
    balance_tool = Mock(name="balance_tool")
    balance_tool.name = "get_my_leave_balance"
    factory = Mock(return_value=balance_tool)
    model = Mock()
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": "get_my_leave_balance", "args": {}, "id": "call-demo"}]
    )
    monkeypatch.setattr(tool_preview, "create_leave_balance_tool", factory)
    monkeypatch.setattr(tool_preview, "Settings", Mock())
    monkeypatch.setattr(tool_preview, "build_model", Mock(return_value=model))
    return user, balance_tool, factory, model


def test_binds_only_user_tool_and_never_executes_it(dependencies):
    user, balance_tool, factory, model = dependencies
    result = tool_preview.preview_leave_tool_call(" How much leave do I have left? ", user)
    factory.assert_called_once_with(user)
    model.bind_tools.assert_called_once_with([balance_tool])
    model.bind_tools.return_value.invoke.assert_called_once()
    messages = model.bind_tools.return_value.invoke.call_args.args[0].to_messages()
    assert "How much leave do I have left?" in messages[1].content
    assert "demo-a" not in messages[0].content + messages[1].content
    assert result == [{"name": "get_my_leave_balance", "args": {}}]
    balance_tool.invoke.assert_not_called()


def test_no_tool_call_does_not_display_unvalidated_model_text(dependencies):
    user, balance_tool, _, model = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(content="private model text")
    assert tool_preview.preview_leave_tool_call("Tell me a joke", user) == []
    balance_tool.invoke.assert_not_called()


@pytest.mark.parametrize(
    "arguments", [{"employee_id": "other"}, {"role": "hr"}, {"target_employee_id": "other"}]
)
def test_identity_override_arguments_are_rejected(dependencies, arguments):
    user, balance_tool, _, model = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": "get_my_leave_balance", "args": arguments, "id": "call"}]
    )
    with pytest.raises(tool_preview.ToolPreviewError, match="no model-supplied arguments"):
        tool_preview.preview_leave_tool_call("How much leave do I have?", user)
    balance_tool.invoke.assert_not_called()


@pytest.mark.parametrize("name", ["read_file", "get_other_employee_balance"])
def test_unknown_tool_name_is_rejected(dependencies, name):
    user, balance_tool, _, model = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": name, "args": {}, "id": "call"}]
    )
    with pytest.raises(tool_preview.ToolPreviewError, match="outside the allowlist"):
        tool_preview.preview_leave_tool_call("A question", user)
    balance_tool.invoke.assert_not_called()


def test_multiple_tool_calls_are_rejected(dependencies):
    user, _, _, model = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="",
        tool_calls=[
            {"name": "get_my_leave_balance", "args": {}, "id": "one"},
            {"name": "get_my_leave_balance", "args": {}, "id": "two"},
        ],
    )
    with pytest.raises(tool_preview.ToolPreviewError, match="at most one"):
        tool_preview.preview_leave_tool_call("A question", user)


def test_unparseable_tool_call_is_rejected(dependencies):
    user, _, _, model = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="",
        invalid_tool_calls=[
            {"name": "get_my_leave_balance", "args": "bad-json", "id": "call", "error": "bad"}
        ],
    )
    with pytest.raises(tool_preview.ToolPreviewError, match="invalid tool-selection"):
        tool_preview.preview_leave_tool_call("A question", user)


@pytest.mark.parametrize("stage", ["model setup", "tool binding", "model request"])
def test_provider_errors_are_redacted_without_retry(dependencies, monkeypatch, stage):
    user, balance_tool, _, model = dependencies
    error = RuntimeError("private-secret-provider-text")
    error.status_code = 429
    if stage == "model setup":
        monkeypatch.setattr(tool_preview, "build_model", Mock(side_effect=error))
    elif stage == "tool binding":
        model.bind_tools.side_effect = error
    else:
        model.bind_tools.return_value.invoke.side_effect = error
    with pytest.raises(tool_preview.ToolPreviewError) as caught:
        tool_preview.preview_leave_tool_call("A question", user)
    assert f"during {stage}" in str(caught.value)
    assert "HTTP 429" in str(caught.value)
    assert "private-secret" not in str(caught.value)
    balance_tool.invoke.assert_not_called()


@pytest.mark.parametrize("question", ["", " ", None, "x" * 2001])
def test_invalid_question_stops_before_factory_or_model(dependencies, question):
    user, _, factory, _ = dependencies
    with pytest.raises(ValidationError):
        tool_preview.preview_leave_tool_call(question, user)
    factory.assert_not_called()
    tool_preview.build_model.assert_not_called()


def test_cli_prints_checked_preview_not_model_content(dependencies, monkeypatch, capsys):
    user, balance_tool, _, _ = dependencies
    monkeypatch.setattr(leave_service, "load_demo_user", Mock(return_value=user))
    monkeypatch.setattr("builtins.input", lambda _: "How much leave do I have left?")
    assert cli.main(["tool-preview", "--demo-user", "demo-a"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "tool_calls": [{"name": "get_my_leave_balance", "args": {}}],
        "executed": False,
    }
    balance_tool.invoke.assert_not_called()


def test_validated_tool_id_is_logged_without_polluting_json(dependencies, monkeypatch, capsys):
    user, _, _, _ = dependencies
    monkeypatch.setattr(leave_service, "load_demo_user", Mock(return_value=user))
    monkeypatch.setattr("builtins.input", lambda _: "How much leave do I have left?")
    assert cli.main(["tool-preview", "--demo-user", "demo-a"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["executed"] is False
    assert "LLM invocation returned operation=tool_selection" in output.err
    assert "tool_call_id=call-demo" in output.err
    assert "missing_key=call" not in output.err


def test_missing_tool_id_does_not_raise_key_error(dependencies, capsys):
    user, _, _, model = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": "get_my_leave_balance", "args": {}, "id": None}]
    )
    assert tool_preview.preview_leave_tool_call("My balance?", user)
    assert "tool_call_id=<not supplied or nonstandard>" in capsys.readouterr().err


def test_response_validation_failure_is_separate_from_invocation_failure(dependencies, capsys):
    user, _, _, model = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": "private-unknown-tool", "args": {}, "id": "call"}]
    )
    with pytest.raises(tool_preview.ToolPreviewError):
        tool_preview.preview_leave_tool_call("My balance?", user)
    logs = capsys.readouterr().err
    assert "LLM invocation returned operation=tool_selection" in logs
    assert "Tool selection validation failed reason=tool_not_allowlisted" in logs
    assert "LLM invocation failed" not in logs
    assert "private-unknown-tool" not in logs
