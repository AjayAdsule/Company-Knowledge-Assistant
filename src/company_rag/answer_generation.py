"""Answer schemas and citation checks; no live answer-generation call yet."""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field
from qdrant_client.models import ScoredPoint


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source: str = Field(min_length=1, description="Source identifier from a retrieved chunk.")
    page: int = Field(ge=1, strict=True, description="Page number starting at 1.")


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    answer: str = Field(min_length=1, description="Answer supported by the retrieved context.")
    citations: list[Citation] = Field(
        description="Sources supporting the answer; empty when context is insufficient."
    )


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


if __name__ == "__main__":
    # Synthetic retrieved metadata to demonstrate validation without Qdrant or an LLM.
    chunks = [
        ScoredPoint(
            id=1,
            version=1,
            score=1.0,
            payload={"source": "policies/security_policy.pdf", "page": 0},
        )
    ]
    example = Answer(
        answer="Passwords must contain at least 14 characters.",
        citations=[Citation(source="policies/security_policy.pdf", page=1)],
    )
    checked = validate_citations(example, chunks)
    print(checked.model_dump_json(indent=2))
