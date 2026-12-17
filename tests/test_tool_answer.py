"""Exercise the full ToolMessage round trip with fictional data and mocked LLMs."""

import json
import socket
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import ValidationError

from company_rag import cli
from company_rag.llm import tool_answer, tool_preview
from company_rag.repositories import employee_repository
from company_rag.schemas.leave import LeaveBalance
from company_rag.schemas.user import UserContext
from company_rag.services import leave_service


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("MAX_QUESTION_LENGTH", "2000")

    def deny(*args, **kwargs):
        raise AssertionError("Tool answer tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket.socket, "connect_ex", deny)
    monkeypatch.setattr(socket, "create_connection", deny)


@pytest.fixture
def dependencies(monkeypatch, tmp_path):
    path = tmp_path / "employees.csv"
    path.write_text(
        "employee_id,role,annual_remaining,sick_remaining,name,salary\n"
        "demo-a,employee,18,1,Private Name,private-salary\n"
        "demo-b,employee,12,6,Other Name,other-salary\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", path)
    model = Mock()
    original_response = AIMessage(
        content="Unvalidated selection prose must not be displayed",
        tool_calls=[{"name": "get_my_leave_balance", "args": {}, "id": "call-123"}],
        additional_kwargs={"provider_marker": "preserve-original-metadata"},
    )
    model.bind_tools.return_value.invoke.return_value = original_response
    model.with_structured_output.return_value.invoke.return_value = {
        "employee_id": "demo-a",
        "annual_remaining": 18,
        "sick_remaining": 1,
        "source": "fixtures/employees.csv",
        "answer": "You have 18 annual leave days and 1 sick leave day remaining.",
    }
    monkeypatch.setattr(tool_preview, "Settings", Mock())
    monkeypatch.setattr(tool_preview, "build_model", Mock(return_value=model))
    return model, original_response, path


def demo_user():
    return UserContext(employee_id="demo-a", role="employee")


def test_full_round_trip_preserves_history_id_and_metadata_and_reads_once(
    dependencies, monkeypatch, capsys
):
    model, original_response, _ = dependencies
    real_execute = tool_answer.execute_leave_tool_calls
    execute = Mock(wraps=real_execute)
    monkeypatch.setattr(tool_answer, "execute_leave_tool_calls", execute)

    result = tool_answer.answer_leave_question(" How much leave do I have? ", demo_user())

    assert result.answer == "You have 18 annual leave days and 1 sick leave day remaining."
    model.bind_tools.return_value.invoke.assert_called_once()
    model.with_structured_output.return_value.invoke.assert_called_once()
    model.with_structured_output.assert_called_once_with(
        tool_answer.LeaveToolAnswer, method="function_calling"
    )
    execute.assert_called_once()
    history = model.with_structured_output.return_value.invoke.call_args.args[0]
    assert [message.type for message in history] == ["system", "human", "ai", "tool", "human"]
    assert history[1].content == "Question: How much leave do I have?"
    assert history[2] is original_response
    assert history[2].additional_kwargs["provider_marker"] == "preserve-original-metadata"
    assert isinstance(history[3], ToolMessage)
    assert history[3].tool_call_id == "call-123"
    assert history[3].name == "get_my_leave_balance"
    assert json.loads(history[3].content) == {
        "employee_id": "demo-a",
        "annual_remaining": 18,
        "sick_remaining": 1,
        "source": "fixtures/employees.csv",
    }
    assert "Private Name" not in history[3].content
    assert "private-salary" not in history[3].content
    logs = capsys.readouterr().err
    assert logs.count("LLM invocation started operation=tool_selection") == 1
    assert logs.count("LLM invocation started operation=leave_answer") == 1
    assert "Private Name" not in logs
    assert "annual_remaining" not in logs


def test_no_selection_skips_data_read_and_second_model_call(dependencies, monkeypatch):
    model, _, _ = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(content="Do not display this")
    execute = Mock()
    monkeypatch.setattr(tool_answer, "execute_leave_tool_calls", execute)
    assert tool_answer.answer_leave_question("Tell me a joke", demo_user()) is None
    execute.assert_not_called()
    model.with_structured_output.assert_not_called()


@pytest.mark.parametrize("call_id", [None, "", "   "])
def test_missing_id_stops_before_read_or_second_call(dependencies, monkeypatch, call_id):
    model, _, _ = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": "get_my_leave_balance", "args": {}, "id": call_id}]
    )
    execute = Mock()
    monkeypatch.setattr(tool_answer, "execute_leave_tool_calls", execute)
    with pytest.raises(tool_answer.ToolAnswerError, match="tool-call ID"):
        tool_answer.answer_leave_question("My balance?", demo_user())
    execute.assert_not_called()
    model.with_structured_output.assert_not_called()


@pytest.mark.parametrize(
    ("name", "args"),
    [("read_file", {}), ("get_my_leave_balance", {"employee_id": "demo-b"})],
)
def test_invalid_selection_never_reaches_execution(dependencies, monkeypatch, name, args):
    model, _, _ = dependencies
    model.bind_tools.return_value.invoke.return_value = AIMessage(
        content="", tool_calls=[{"name": name, "args": args, "id": "call"}]
    )
    execute = Mock()
    monkeypatch.setattr(tool_answer, "execute_leave_tool_calls", execute)
    with pytest.raises(tool_preview.ToolPreviewError):
        tool_answer.answer_leave_question("My balance?", demo_user())
    execute.assert_not_called()
    model.with_structured_output.assert_not_called()


def test_missing_or_invalid_record_prevents_second_model_call(dependencies):
    model, _, path = dependencies
    path.write_text("employee_id,annual_remaining,sick_remaining\ndemo-a,-1,1\n", encoding="utf-8")
    with pytest.raises(leave_service.LeaveBalanceError):
        tool_answer.answer_leave_question("My balance?", demo_user())
    model.with_structured_output.assert_not_called()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("employee_id", "demo-b"),
        ("annual_remaining", 99),
        ("sick_remaining", 99),
        ("source", "policies/leave_policy.pdf"),
        ("answer", "You have 99 annual leave days and 1 sick leave day remaining."),
        ("answer", "You have 18 annual leave days and 1 sick leave day remaining. Approved!"),
    ],
)
def test_changed_facts_sources_or_added_claims_are_withheld(dependencies, field, value):
    model, _, _ = dependencies
    model.with_structured_output.return_value.invoke.return_value[field] = value
    with pytest.raises(tool_answer.ToolAnswerError):
        tool_answer.answer_leave_question("My balance?", demo_user())
    model.with_structured_output.return_value.invoke.assert_called_once()


@pytest.mark.parametrize("response", [None, {}, "plain text"])
def test_malformed_final_response_is_withheld(dependencies, response):
    model, _, _ = dependencies
    model.with_structured_output.return_value.invoke.return_value = response
    with pytest.raises(tool_answer.ToolAnswerError, match="invalid structured"):
        tool_answer.answer_leave_question("My balance?", demo_user())


def test_second_request_failure_is_redacted_and_not_retried(dependencies):
    model, _, _ = dependencies
    model.with_structured_output.return_value.invoke.side_effect = RuntimeError("private-secret")
    with pytest.raises(tool_answer.ToolAnswerError) as caught:
        tool_answer.answer_leave_question("My balance?", demo_user())
    assert "private-secret" not in str(caught.value)
    model.bind_tools.return_value.invoke.assert_called_once()
    model.with_structured_output.return_value.invoke.assert_called_once()


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001, None])
def test_invalid_question_never_reaches_model(dependencies, question):
    model, _, _ = dependencies
    with pytest.raises(ValidationError):
        tool_answer.answer_leave_question(question, demo_user())
    model.bind_tools.assert_not_called()


@pytest.mark.parametrize(
    ("annual", "sick", "sentence"),
    [
        (1, 1, "You have 1 annual leave day and 1 sick leave day remaining."),
        (0, 0, "You have 0 annual leave days and 0 sick leave days remaining."),
    ],
)
def test_sentence_checks_singular_and_zero_without_guessing(annual, sick, sentence):
    balance = LeaveBalance(employee_id="demo-a", annual_remaining=annual, sick_remaining=sick)
    assert tool_answer.balance_sentence(balance) == sentence


def test_cli_prints_only_checked_human_answer(dependencies, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "How much leave do I have left?")
    assert cli.main(["leave", "--demo-user", "demo-a"]) == 0
    output = capsys.readouterr()
    assert output.out == (
        "You have 18 annual leave days and 1 sick leave day remaining.\n"
        "Source: fixtures/employees.csv\n"
    )
    assert "Unvalidated selection prose" not in output.out


def test_cli_json_returns_checked_structured_answer(dependencies, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "My balance?")
    assert cli.main(["leave", "--demo-user", "demo-a", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["annual_remaining"] == 18


def test_cli_withholds_wrong_answer(dependencies, monkeypatch, capsys):
    model, _, _ = dependencies
    model.with_structured_output.return_value.invoke.return_value["answer"] = (
        "private-invalid-answer"
    )
    monkeypatch.setattr("builtins.input", lambda _: "My balance?")
    assert cli.main(["leave", "--demo-user", "demo-a"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "private-invalid-answer" not in output.err
