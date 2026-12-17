"""Test answer orchestration without classifier, embedding, Qdrant or chat calls."""

import json
import socket
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from qdrant_client.models import ScoredPoint

from company_rag import answer_generation
from company_rag.guardrails.output import CitationValidationError
from company_rag.guardrails.scope import GuardrailError
from company_rag.models.answers import Citation
from company_rag.services import policy_service as generation


@pytest.fixture(autouse=True)
def isolate_settings_and_network(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MAX_QUESTION_LENGTH", "2000")

    def deny_network(*args, **kwargs):
        raise AssertionError("Answer tests must not access the network")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    monkeypatch.setattr(socket.socket, "connect_ex", deny_network)
    monkeypatch.setattr(socket, "create_connection", deny_network)


@pytest.fixture
def dependencies(monkeypatch):
    chunks = [
        ScoredPoint(
            id=1,
            version=1,
            score=0.9,
            payload={
                "source": "policies/security_policy.pdf",
                "page": 0,
                "text": "Passwords must contain at least 14 characters.",
            },
        )
    ]
    expected = generation.Answer(
        answer="Passwords must contain at least 14 characters.",
        citations=[Citation(source="policies/security_policy.pdf", page=1)],
    )
    retrieve = Mock(return_value=chunks)
    settings = Mock()
    model = Mock()
    structured = model.with_structured_output.return_value
    structured.invoke.return_value = expected
    build = Mock(return_value=model)
    monkeypatch.setattr(generation, "retrieve_chunks", retrieve)
    monkeypatch.setattr(generation, "Settings", settings)
    monkeypatch.setattr(generation, "build_model", build)
    return SimpleNamespace(
        chunks=chunks,
        expected=expected,
        retrieve=retrieve,
        settings=settings,
        model=model,
        structured=structured,
        build=build,
    )


def test_generate_answer_uses_retrieved_context_and_validates_citations(dependencies, capsys):
    result = generation.generate_answer("  What is the minimum password length?  ")

    assert result == dependencies.expected
    dependencies.retrieve.assert_called_once_with("What is the minimum password length?")
    dependencies.settings.assert_called_once_with()
    dependencies.build.assert_called_once_with(dependencies.settings.return_value)
    dependencies.model.with_structured_output.assert_called_once_with(
        generation.Answer, method="function_calling"
    )
    dependencies.structured.invoke.assert_called_once()
    messages = dependencies.structured.invoke.call_args.args[0].to_messages()
    assert messages[0].type == "system"
    assert "Still use the Answer schema; do not switch to plain text." in messages[0].content
    assert "empty list" in messages[0].content
    assert "What is the minimum password length?" in messages[1].content
    assert "Source: policies/security_policy.pdf\nPage: 1" in messages[1].content
    assert dependencies.chunks[0].payload["text"] in messages[1].content
    assert capsys.readouterr().out == ""


def test_no_chunks_returns_fallback_without_answer_model(dependencies):
    dependencies.retrieve.return_value = []
    result = generation.generate_answer("What is the leave allowance?")
    assert result == generation.Answer(answer=generation.INSUFFICIENT_CONTEXT, citations=[])
    dependencies.settings.assert_not_called()
    dependencies.build.assert_not_called()


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001, None])
def test_invalid_question_stops_before_retrieval(dependencies, question):
    with pytest.raises(ValidationError):
        generation.generate_answer(question)
    dependencies.retrieve.assert_not_called()
    dependencies.build.assert_not_called()


def test_guardrail_rejection_cannot_reach_answer_model(dependencies):
    dependencies.retrieve.side_effect = GuardrailError("Rejected by screening")
    with pytest.raises(GuardrailError):
        generation.generate_answer("A rejected question")
    dependencies.build.assert_not_called()


def test_malformed_retrieved_metadata_stops_before_model(dependencies):
    dependencies.chunks[0].payload["page"] = None
    with pytest.raises(CitationValidationError):
        generation.generate_answer("What is the password policy?")
    dependencies.build.assert_not_called()


def test_model_cannot_return_an_unretrieved_citation(dependencies, capsys):
    dependencies.structured.invoke.return_value = generation.Answer(
        answer="An answer with an invented page.",
        citations=[Citation(source="policies/security_policy.pdf", page=99)],
    )
    with pytest.raises(CitationValidationError, match="not retrieved"):
        generation.generate_answer("What is the password policy?")
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("stage", ["construction", "binding", "request"])
def test_answer_model_errors_are_redacted_and_not_retried(dependencies, stage):
    error = RuntimeError("test-secret: private provider response")
    if stage == "construction":
        dependencies.build.side_effect = error
    elif stage == "binding":
        dependencies.model.with_structured_output.side_effect = error
    else:
        dependencies.structured.invoke.side_effect = error

    with pytest.raises(generation.AnswerGenerationError) as caught:
        generation.generate_answer("What is the password policy?")
    assert "test-secret" not in str(caught.value)
    assert "private provider response" not in str(caught.value)
    expected_stage = {
        "construction": "model setup",
        "binding": "structured-output setup",
        "request": "request or structured-output parsing",
    }[stage]
    assert f"during {expected_stage} (RuntimeError)" in str(caught.value)
    assert dependencies.structured.invoke.call_count <= 1


@pytest.mark.parametrize("status", [400, 401, 404, 429, 500, "test-secret", None, True, 999])
def test_answer_error_reports_only_valid_http_status(dependencies, status, monkeypatch, capsys):
    error = RuntimeError("test-secret: private provider response")
    error.status_code = status
    dependencies.structured.invoke.side_effect = error
    monkeypatch.setattr("builtins.input", lambda _: "What is the password policy?")

    assert answer_generation.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "request or structured-output parsing (RuntimeError" in output.err
    if type(status) is int and 100 <= status <= 599:
        assert f"HTTP {status}" in output.err
    else:
        assert "HTTP" not in output.err
    assert "test-secret" not in output.err
    assert "private provider response" not in output.err
    dependencies.structured.invoke.assert_called_once()


@pytest.mark.parametrize("response", [None, {}, "A plain text answer"])
def test_malformed_structured_answer_is_rejected(dependencies, response):
    dependencies.structured.invoke.return_value = response
    with pytest.raises(generation.AnswerGenerationError, match="answer schema validation"):
        generation.generate_answer("What is the password policy?")


@pytest.mark.parametrize(
    ("response", "diagnostic"),
    [
        (None, "no structured answer returned"),
        ({}, "missing or invalid fields: answer, citations"),
        (
            {"answer": "test-secret", "citations": "private provider response"},
            "missing or invalid fields: citations",
        ),
    ],
)
def test_schema_diagnostic_reports_shape_without_values(dependencies, response, diagnostic):
    dependencies.structured.invoke.return_value = response
    with pytest.raises(generation.AnswerGenerationError) as caught:
        generation.generate_answer("What is the mileage rate?")
    assert diagnostic in str(caught.value)
    assert "test-secret" not in str(caught.value)
    assert "private provider response" not in str(caught.value)
    dependencies.structured.invoke.assert_called_once()


def test_uncited_model_claim_is_replaced_with_insufficient_context(dependencies):
    dependencies.structured.invoke.return_value = generation.Answer(
        answer="An unsupported claim without citations.", citations=[]
    )
    result = generation.generate_answer("What is the password policy?")
    assert result.answer == generation.INSUFFICIENT_CONTEXT
    assert result.citations == []


def test_main_prints_only_checked_answer_json(dependencies, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "What is the password policy?")
    assert answer_generation.main() == 0
    assert json.loads(capsys.readouterr().out) == dependencies.expected.model_dump()


def test_main_rejects_invalid_citations_without_printing_answer(dependencies, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "What is the password policy?")
    dependencies.structured.invoke.return_value = generation.Answer(
        answer="Do not print this answer.",
        citations=[Citation(source="invented.pdf", page=1)],
    )
    assert answer_generation.main() == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "not retrieved" in output.err
    assert "Do not print this answer" not in output.err


def test_main_shows_local_validation_error_without_retrieval(dependencies, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _: "   ")
    assert answer_generation.main() == 2
    dependencies.retrieve.assert_not_called()
    assert "Invalid question" in capsys.readouterr().err
