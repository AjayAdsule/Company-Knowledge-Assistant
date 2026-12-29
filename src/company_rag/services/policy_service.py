"""Generate a structured policy answer and validate its citation references."""

from collections.abc import Callable, Sequence
from typing import Literal

from langchain_core.utils.json import parse_partial_json
from pydantic import ValidationError

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model, logger, safe_error_details
from company_rag.guardrails.input import validate_question
from company_rag.guardrails.output import build_citation_allowlist, validate_citations
from company_rag.llm.prompts import answer_prompt, answer_with_memory_prompt, build_context
from company_rag.llm.provider import build_model
from company_rag.schemas.answers import Answer
from company_rag.services.retrieval_service import retrieve_chunks


class AnswerGenerationError(RuntimeError):
    """The answer model failed or did not return a valid structured answer."""


INSUFFICIENT_CONTEXT = "The supplied context does not answer this question."


def generate_answer_from_chunks(
    question: str,
    chunks: Sequence[object],
    *,
    operation: str = "answer_generation",
    trigger_source: str = "policy_request",
    prompt_name: str = "policy_answer",
    owner_id: str | None = None,
    chat_id: str | None = None,
    structured_output_method: Literal["function_calling", "json_schema"] = "function_calling",
    memory_context: str | None = None,
    on_answer_preview: Callable[[str], None] | None = None,
) -> Answer:
    """Generate and citation-validate a structured Answer from already-retrieved chunks."""
    question = validate_question(question)
    if not chunks:
        return Answer(answer=INSUFFICIENT_CONTEXT, citations=[])

    # Reject malformed citation metadata before sending context to the answer model.
    build_citation_allowlist(chunks)
    context = build_context(chunks)
    cleaned_memory = memory_context.strip() if isinstance(memory_context, str) else ""
    if cleaned_memory:
        message = answer_with_memory_prompt.invoke(
            {"question": question, "memory_context": cleaned_memory, "context": context}
        )
    else:
        message = answer_prompt.invoke({"question": question, "context": context})

    stage = "model setup"
    result = None
    try:
        settings = Settings()
        model = build_model(settings)
        stage = "structured-output setup"
        if on_answer_preview is not None and structured_output_method == "json_schema":
            # Bind JSON schema directly so provider chunks stream without parser buffering.
            if settings.ai_provider == "gemini":
                structured_model = model.bind(
                    response_mime_type="application/json",
                    response_json_schema=Answer.model_json_schema(),
                )
            else:
                structured_model = model.bind(response_format=Answer)
        else:
            structured_model = model.with_structured_output(
                Answer,
                method=structured_output_method,
                **({"include_raw": True} if on_answer_preview is not None else {}),
            )

        def report_preview(partial: object) -> None:
            """Extract only the answer field from accumulated provisional JSON."""
            if isinstance(partial, dict):
                raw_message = partial.get("raw")
                raw_text = getattr(raw_message, "text", None)
            else:
                raw_text = getattr(partial, "text", None)
            if not isinstance(raw_text, str):
                return
            try:
                preview = parse_partial_json(raw_text)
            except (ValueError, TypeError):
                return
            if (
                on_answer_preview is not None
                and isinstance(preview, dict)
                and isinstance(preview.get("answer"), str)
            ):
                on_answer_preview(preview["answer"])

        stage = "request or structured-output parsing"
        result = invoke_model(
            structured_model,
            message,
            operation=operation,
            trigger_source=trigger_source,
            prompt_name=prompt_name,
            user_id=owner_id,
            chat_id=chat_id,
            **({"on_stream": report_preview} if on_answer_preview is not None else {}),
        )
        stage = "answer schema validation"
        if on_answer_preview is not None:
            # Require complete JSON, not a partial parser's repaired trailing object.
            if isinstance(result, dict):
                if result.get("parsing_error") is not None:
                    raise ValueError("Invalid structured stream")
                raw_text = getattr(result.get("raw"), "text", None)
            else:
                raw_text = getattr(result, "text", None)
            if not isinstance(raw_text, str):
                raise ValueError("Invalid structured stream")
            generated_answer = Answer.model_validate_json(raw_text)
        else:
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


def generate_answer(question: str) -> Answer:
    """Retrieve once, request one structured answer and check citations before returning."""
    question = validate_question(question)
    chunks = retrieve_chunks(question)
    return generate_answer_from_chunks(question, chunks)
