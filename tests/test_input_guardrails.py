"""Offline checks for question limits and validation before retrieval."""

import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from company_rag.core.config import InputGuardrailSettings
from company_rag.guardrails.input import QuestionInput, validate_question
from company_rag.repositories import vector_repository
from company_rag.services import retrieval_service as retrieval


@pytest.fixture(autouse=True)
def isolate_configuration(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("MAX_QUESTION_LENGTH", raising=False)


def test_valid_question_is_trimmed():
    assert (
        validate_question(" \n Who can access leave records? \t") == "Who can access leave records?"
    )


@pytest.mark.parametrize("value", [None, 123, True, b"question", [], {}, "", " \n\t "])
def test_nonstring_and_blank_input_is_rejected(value):
    with pytest.raises(ValidationError):
        QuestionInput(question=value)


def test_default_length_and_boundary():
    assert InputGuardrailSettings().max_question_length == 2000
    assert validate_question("x" * 2000) == "x" * 2000
    with pytest.raises(ValidationError, match="at most 2000 characters"):
        validate_question("x" * 2001)


def test_configurable_length_uses_dotenv_and_environment(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("MAX_QUESTION_LENGTH=5\n", encoding="utf-8")
    assert validate_question("  abcde  ") == "abcde"
    with pytest.raises(ValidationError):
        validate_question("abcdef")
    monkeypatch.setenv("MAX_QUESTION_LENGTH", "6")
    assert validate_question("abcdef") == "abcdef"


@pytest.mark.parametrize("limit", ["0", "-1", "invalid"])
def test_invalid_limit_is_rejected(monkeypatch, limit):
    monkeypatch.setenv("MAX_QUESTION_LENGTH", limit)
    with pytest.raises(ValidationError):
        validate_question("Question")


@pytest.mark.parametrize("question", ["", "   ", "x" * 2001, None])
def test_invalid_question_cannot_construct_client_or_embedding_model(monkeypatch, question):
    client = Mock(side_effect=AssertionError("Must not connect to Qdrant"))
    model = Mock(side_effect=AssertionError("Must not load an embedding model"))
    monkeypatch.setattr(vector_repository, "QdrantClient", client)
    monkeypatch.setattr(retrieval, "create_embeddings", model)
    with pytest.raises(ValidationError):
        retrieval.retrieve_chunks(question)
    client.assert_not_called()
    model.assert_not_called()


@pytest.mark.parametrize("question", ["   ", "x" * 2001])
def test_prompt_rejects_invalid_input_before_retrieval(monkeypatch, capsys, question):
    retrieve = Mock(side_effect=AssertionError("Must not retrieve invalid input"))
    monkeypatch.setattr(retrieval, "retrieve_chunks", retrieve)
    monkeypatch.setattr("builtins.input", lambda _: question)
    script = Path(__file__).resolve().parents[1] / "src" / "company_rag" / "llm" / "prompts.py"
    with pytest.raises(SystemExit, match="Invalid question"):
        runpy.run_path(str(script), run_name="__main__")
    retrieve.assert_not_called()
    assert "SYSTEM:" not in capsys.readouterr().out
