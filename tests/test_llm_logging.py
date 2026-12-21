"""Verify invocation visibility, exception preservation and sensitive-data omission."""

from unittest.mock import Mock

import pytest

from company_rag.core.logger import (
    _model_usage,
    configure_logging,
    invoke_model,
    safe_error_details,
)
from company_rag.repositories import llm_call_repository


@pytest.fixture(autouse=True)
def mock_llm_call_repository(monkeypatch):
    start_call = Mock()
    finish_call = Mock()
    monkeypatch.setattr(llm_call_repository, "start_call", start_call)
    monkeypatch.setattr(llm_call_repository, "finish_call", finish_call)
    return start_call, finish_call


def test_logs_start_and_return_without_request_or_response_data(capsys):
    model = Mock()
    model.invoke.return_value = {"answer": "private-response"}
    result = invoke_model(model, "private-question", operation="test_call")
    assert result == {"answer": "private-response"}
    model.invoke.assert_called_once_with("private-question")
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.count("LLM invocation started operation=test_call") == 1
    assert output.err.count("LLM invocation returned operation=test_call") == 1
    assert "duration_ms=" in output.err
    assert "private-question" not in output.err
    assert "private-response" not in output.err


def test_logs_provider_metadata_without_raw_error_text_and_preserves_error(capsys):
    error = RuntimeError("api-key-secret: private provider body")
    error.status_code = 429
    error.code = "insufficient_quota"
    error.body = {"private": "secret-company-data"}
    model = Mock()
    model.invoke.side_effect = error
    with pytest.raises(RuntimeError) as caught:
        invoke_model(model, "private-question", operation="test_call")
    assert caught.value is error
    model.invoke.assert_called_once()
    output = capsys.readouterr()
    assert "LLM invocation failed" in output.err
    assert "RuntimeError, HTTP 429, code=insufficient_quota" in output.err
    assert "location=" in output.err
    assert "LLM invocation returned" not in output.err
    for value in [
        "api-key-secret",
        "private provider body",
        "secret-company-data",
        "private-question",
    ]:
        assert value not in output.err


@pytest.mark.parametrize("status", [None, "private-status", True, 999])
def test_arbitrary_status_or_provider_code_is_not_logged(status):
    error = RuntimeError("private-error")
    error.status_code = status
    error.code = "private-code"
    assert safe_error_details(error) == "RuntimeError"


def test_local_key_error_reports_only_known_field_names():
    assert safe_error_details(KeyError("call")) == "KeyError, missing_key=call"
    assert safe_error_details(KeyError("private-key")) == "KeyError"


def test_logging_configuration_does_not_duplicate_events(capsys):
    configure_logging()
    configure_logging()
    model = Mock()
    invoke_model(model, "question", operation="test_call")
    output = capsys.readouterr()
    assert output.err.count("LLM invocation started") == 1
    assert output.err.count("LLM invocation returned") == 1


def test_successful_call_records_stage_prompt_context_and_outcome(mock_llm_call_repository):
    start_call, finish_call = mock_llm_call_repository
    model = Mock()
    model.invoke.return_value = {"answer": "private-response"}

    invoke_model(
        model,
        "private-question",
        operation="document_description",
        trigger_source="upload_worker",
        prompt_name="document_description",
        prompt_version="2",
        user_id="owner-id",
        chat_id="chat-id",
        document_id="document-id",
    )

    call_id = start_call.call_args.args[0]
    values = start_call.call_args.args[1]
    assert values["stage"] == "document_description"
    assert values["trigger_source"] == "upload_worker"
    assert values["prompt_name"] == "document_description"
    assert values["prompt_version"] == "2"
    assert values["user_id"] == "owner-id"
    assert values["chat_id"] == "chat-id"
    assert values["document_id"] == "document-id"
    assert finish_call.call_args.args[0] == call_id
    final_values = finish_call.call_args.args[1]
    assert final_values["status"] == "succeeded"
    assert final_values["duration_ms"] >= 0


def test_failed_call_records_sanitized_failure(mock_llm_call_repository):
    _, finish_call = mock_llm_call_repository
    model = Mock()
    model.invoke.side_effect = RuntimeError("private provider body")

    with pytest.raises(RuntimeError):
        invoke_model(model, "private-question", operation="query_rewrite")

    final_values = finish_call.call_args.args[1]
    assert final_values["status"] == "failed"
    assert final_values["error_code"] == "RuntimeError"
    assert final_values["error_message"] == "RuntimeError"
    assert "private provider body" not in str(final_values)


@pytest.mark.parametrize(
    ("response_metadata", "expected"),
    [
        (
            {
                "token_usage": {
                    "prompt_tokens": 120,
                    "completion_tokens": 30,
                    "total_tokens": 150,
                    "prompt_tokens_details": {"cached_tokens": 20},
                }
            },
            (120, 30, 20, 150),
        ),
        (
            {
                "usage_metadata": {
                    "input_tokens": 90,
                    "output_tokens": 15,
                    "total_tokens": 105,
                }
            },
            (90, 15, None, 105),
        ),
    ],
)
def test_model_usage_reads_provider_token_shapes(response_metadata, expected):
    result = Mock(response_metadata=response_metadata)

    usage = _model_usage(result)

    assert (
        usage["input_tokens"],
        usage["output_tokens"],
        usage["cached_input_tokens"],
        usage["total_tokens"],
    ) == expected
