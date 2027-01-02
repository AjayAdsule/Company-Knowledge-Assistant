"""Validate policy citations against retrieved evidence before display."""

import re
from collections.abc import Sequence

from qdrant_client.models import ScoredPoint

from company_rag.schemas.answers import Answer, Citation

_INLINE_REF_RE = re.compile(r"\[(\d+)\]")


class CitationValidationError(ValueError):
    """Citation membership cannot be established from the retrieved metadata."""


def strip_invalid_inline_refs(answer_text: str, max_ref: int) -> str:
    """Remove inline [N] citation markers outside the valid 1..max_ref chunk range."""
    if not answer_text:
        return answer_text

    def _replace(match: re.Match[str]) -> str:
        ref_num = int(match.group(1))
        if 1 <= ref_num <= max_ref:
            return match.group(0)
        return ""

    cleaned = _INLINE_REF_RE.sub(_replace, answer_text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", cleaned)
    return cleaned.strip()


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
    sanitized_text = strip_invalid_inline_refs(validated.answer, len(chunks))
    if sanitized_text != validated.answer:
        return validated.model_copy(update={"answer": sanitized_text})
    return validated
