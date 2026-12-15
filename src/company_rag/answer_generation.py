"""Generate a structured policy answer and validate its citation references."""

import sys
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from qdrant_client.models import ScoredPoint

from company_rag.cli import build_model
from company_rag.config import Settings
from company_rag.input_guardrails import validate_question
from company_rag.llm_logging import invoke_model, logger, safe_error_details
from company_rag.prompts import answer_prompt, build_context
from company_rag.retrieval import retrieve_chunks
from company_rag.scope_guardrails import GuardrailError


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


class AnswerGenerationError(RuntimeError):
    """The answer model failed or did not return a valid structured answer."""


INSUFFICIENT_CONTEXT = "The supplied context does not answer this question."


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


def generate_answer(question: str) -> Answer:
    """Retrieve once, request one structured answer and check citations before returning."""
    question = validate_question(question)
    chunks = retrieve_chunks(question)
    if not chunks:
        return Answer(answer=INSUFFICIENT_CONTEXT, citations=[])

    # Reject malformed citation metadata before sending context to the answer model.
    build_citation_allowlist(chunks)
    context = build_context(chunks)
    message = answer_prompt.invoke({"question": question, "context": context})

    stage = "model setup"
    try:
        model = build_model(Settings())
        stage = "structured-output setup"
        structured_model = model.with_structured_output(Answer, method="function_calling")
        stage = "request or structured-output parsing"
        result = invoke_model(structured_model, message, operation="answer_generation")
        stage = "answer schema validation"
        generated_answer = Answer.model_validate(result)
    except Exception as exc:
        # Do not expose raw provider errors, model output or request credentials.
        logger.error("Answer processing failed stage=%s error=(%s)", stage, safe_error_details(exc))
        detail = type(exc).__name__
        if stage == "answer schema validation" and isinstance(exc, ValidationError):
            if result is None:
                detail += "; no structured answer returned"
            else:
                # Report only our known field names, never values or arbitrary model keys.
                fields = sorted(
                    {
                        error["loc"][0]
                        for error in exc.errors(include_input=False, include_url=False)
                        if error["loc"] and error["loc"][0] in {"answer", "citations"}
                    }
                )
                if fields:
                    detail += f"; missing or invalid fields: {', '.join(fields)}"
            raise AnswerGenerationError(
                f"Answer generation failed during {stage} ({detail}). "
                "The model must return an Answer with answer and citations fields, "
                "including empty citations when evidence is insufficient."
            ) from None
        status = getattr(exc, "status_code", None)
        if type(status) is int and 100 <= status <= 599:
            detail += f", HTTP {status}"
        raise AnswerGenerationError(
            f"Answer generation failed during {stage} ({detail}). "
            "Check the selected model, credentials, endpoint, quota and function-calling support."
        ) from None

    checked = validate_citations(generated_answer, chunks)
    if not checked.citations:
        # Do not display arbitrary uncited model claims as a policy answer.
        return Answer(answer=INSUFFICIENT_CONTEXT, citations=[])
    return checked


def main() -> int:
    """Print JSON only after schema and citation checks have completed."""
    try:
        question = input("Ask a policy question: ")
        answer = generate_answer(question)
    except ValidationError:
        print(
            "Invalid question or input settings. Check the question and length limit.",
            file=sys.stderr,
        )
        return 2
    except (GuardrailError, CitationValidationError, AnswerGenerationError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception:
        print(
            "Policy retrieval failed. Check the local Qdrant server and embedding configuration.",
            file=sys.stderr,
        )
        return 1
    print(answer.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
