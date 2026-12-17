"""Check prompt assembly without a model download or Qdrant connection."""

import runpy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from company_rag.llm.prompts import build_context
from company_rag.services import retrieval_service as retrieval


def test_prompt_prints_messages_once_with_all_chunks_and_display_pages(monkeypatch, capsys):
    question = "Who can access employee leave records?"
    points = [
        SimpleNamespace(payload={"source": "policy.pdf", "page": 2, "text": "HR access rules"}),
        SimpleNamespace(payload={"source": "policy.pdf", "page": 2, "text": "Scope restrictions"}),
        SimpleNamespace(payload={"source": "policy.pdf", "page": 1, "text": "Device rules"}),
    ]
    retrieve = Mock(return_value=points)
    monkeypatch.setattr(retrieval, "retrieve_chunks", retrieve)
    monkeypatch.setattr("builtins.input", lambda _: question)

    script = Path(__file__).resolve().parents[1] / "src" / "company_rag" / "llm" / "prompts.py"
    runpy.run_path(str(script), run_name="__main__")

    retrieve.assert_called_once_with(question)
    output = capsys.readouterr().out
    assert output.count("\nSYSTEM:\n") == 1
    assert output.count("\nHUMAN:\n") == 1
    assert output.count(question) == 1
    assert output.count("Source: policy.pdf") == 3
    assert output.count("Page: 3\n") == 2
    assert output.count("Page: 2\n") == 1
    assert "Page: 1\n" not in output
    assert output.count("\n\n---\n\n") == 2
    for point in points:
        assert output.count(point.payload["text"]) == 1


def test_build_context_returns_text_without_question_or_retrieval(monkeypatch):
    retrieve = Mock(side_effect=AssertionError("Context formatting must not run retrieval"))
    monkeypatch.setattr("company_rag.llm.prompts.retrieve_chunks", retrieve)
    points = [
        SimpleNamespace(payload={"source": "first.pdf", "page": 0, "text": "First text"}),
        SimpleNamespace(payload={"source": "second.pdf", "page": 2, "text": "Second text"}),
    ]

    assert build_context(points) == (
        "Source: first.pdf\nPage: 1\nText: First text"
        "\n\n---\n\n"
        "Source: second.pdf\nPage: 3\nText: Second text"
    )
    assert points[0].payload["page"] == 0
    retrieve.assert_not_called()


def test_build_context_handles_no_chunks():
    assert build_context([]) == ""
