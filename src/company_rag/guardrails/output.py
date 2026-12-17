"""Validate policy citations against retrieved evidence before display."""

from collections.abc import Sequence

from qdrant_client.models import ScoredPoint

from company_rag.schemas.answers import Answer, Citation


class CitationValidationError(ValueError):
    """Citation membership cannot be established from the retrieved metadata."""


def build_citation_allowlist(chunks: Sequence[ScoredPoint]) -> set[tuple[str, int]]:
    """Convert retrieved source/page pairs into allowed, one-based citations."""
    allowed = set()
    for chunk in chunks:
        payload = chunk.payload or {}
        source = payload.get("source")
        page = payload.get("page")
        if not isinstance(source, str) or not source.strip() or type(page) is not int or page < 0:
            raise CitationValidationError("Retrieved chunk has invalid source/page metadata.")
        citation = Citation(source=source, page=page + 1)
        allowed.add((citation.source, citation.page))
    return allowed


def validate_citations(answer: Answer, chunks: Sequence[ScoredPoint]) -> Answer:
    """Check schema and exact citation pairs, not answer truth or authorization."""
    validated = Answer.model_validate(answer.model_dump())
    allowed = build_citation_allowlist(chunks)
    for citation in validated.citations:
        if (citation.source, citation.page) not in allowed:
            raise CitationValidationError("Answer cites a source/page pair that was not retrieved.")
    return validated
