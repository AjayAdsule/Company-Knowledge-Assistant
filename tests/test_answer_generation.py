"""Validate the response schema without retrieval, models or API calls."""

import pytest
from pydantic import ValidationError
from qdrant_client.models import ScoredPoint

from company_rag.guardrails.output import (
    CitationValidationError,
    build_citation_allowlist,
    validate_citations,
)
from company_rag.schemas.answers import Answer, Citation


def test_answer_validates_nested_citations_and_serializes():
    result = Answer.model_validate(
        {
            "answer": "Passwords require at least 14 characters.",
            "citations": [{"source": "policies/security_policy.pdf", "page": 1}],
        }
    )
    assert isinstance(result.citations[0], Citation)
    assert result.citations[0].page == 1
    assert Answer.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("page", [0, -1, 1.5, "1", True])
def test_citation_requires_positive_integer_page(page):
    with pytest.raises(ValidationError):
        Citation(source="policies/security_policy.pdf", page=page)


@pytest.mark.parametrize("source", ["", "   "])
def test_citation_requires_nonempty_source(source):
    with pytest.raises(ValidationError):
        Citation(source=source, page=1)


def test_answer_requires_text_and_explicit_citation_list():
    with pytest.raises(ValidationError):
        Answer(answer="   ", citations=[])
    with pytest.raises(ValidationError):
        Answer(answer="An answer without the required citations field.")
    with pytest.raises(ValidationError):
        Answer(answer="An answer.", citations={"source": "policy.pdf", "page": 1})


def test_insufficient_context_can_have_no_citations():
    result = Answer(answer="The retrieved context does not answer this question.", citations=[])
    assert result.citations == []


def test_unexpected_fields_are_rejected():
    with pytest.raises(ValidationError):
        Citation(source="policy.pdf", page=1, invented_field="unexpected")
    with pytest.raises(ValidationError):
        Answer(answer="An answer.", citations=[], invented_field="unexpected")


def retrieved_point(source="policies/security_policy.pdf", page=0):
    return ScoredPoint(id=1, version=1, score=0.9, payload={"source": source, "page": page})


def test_allowlist_converts_page_indices_and_deduplicates_pairs():
    chunks = [retrieved_point(page=0), retrieved_point(page=2), retrieved_point(page=2)]
    assert build_citation_allowlist(chunks) == {
        ("policies/security_policy.pdf", 1),
        ("policies/security_policy.pdf", 3),
    }
    assert chunks[0].payload["page"] == 0


def test_citation_to_retrieved_page_passes():
    answer = Answer(
        answer="HR may access employee leave records.",
        citations=[Citation(source="policies/security_policy.pdf", page=3)],
    )
    assert validate_citations(answer, [retrieved_point(page=2)]) == answer


@pytest.mark.parametrize(
    ("source", "page"),
    [("invented.pdf", 1), ("policies/security_policy.pdf", 9)],
)
def test_unretrieved_source_or_page_is_rejected(source, page):
    answer = Answer(answer="An answer.", citations=[Citation(source=source, page=page)])
    with pytest.raises(CitationValidationError, match="not retrieved"):
        validate_citations(answer, [retrieved_point()])


def test_source_and_page_must_match_as_a_pair():
    chunks = [retrieved_point("first.pdf", 0), retrieved_point("second.pdf", 2)]
    answer = Answer(answer="An answer.", citations=[Citation(source="first.pdf", page=3)])
    with pytest.raises(CitationValidationError):
        validate_citations(answer, chunks)


def test_no_retrieval_allows_empty_citations_but_rejects_invented_citations():
    fallback = Answer(answer="The context does not answer this question.", citations=[])
    assert validate_citations(fallback, []) == fallback
    invented = Answer(answer="An answer.", citations=[Citation(source="policy.pdf", page=1)])
    with pytest.raises(CitationValidationError):
        validate_citations(invented, [])


@pytest.mark.parametrize("page", [None, -1, "0", 1.5, True])
def test_malformed_retrieved_page_metadata_is_rejected(page):
    with pytest.raises(CitationValidationError):
        build_citation_allowlist([retrieved_point(page=page)])


@pytest.mark.parametrize("source", [None, "", "   ", 123])
def test_malformed_retrieved_source_metadata_is_rejected(source):
    with pytest.raises(CitationValidationError):
        build_citation_allowlist([retrieved_point(source=source)])


def test_schema_is_rechecked_if_answer_was_mutated():
    answer = Answer(answer="An answer.", citations=[])
    answer.answer = ""
    with pytest.raises(ValidationError):
        validate_citations(answer, [])
