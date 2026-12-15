"""Verify invocation visibility, exception preservation and sensitive-data omission."""

from unittest.mock import Mock

import pytest

from company_rag.llm_logging import configure_logging, invoke_model, safe_error_details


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
