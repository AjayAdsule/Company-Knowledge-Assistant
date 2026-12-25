"""Generate a hypothetical answer passage (HyDE) strictly for vector search."""

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model
from company_rag.guardrails.input import validate_question
from company_rag.llm.hyde_prompt import hyde_prompt
from company_rag.llm.provider import build_model
from company_rag.schemas.hyde import HydePassage
from company_rag.services.document_description_service import MAX_DESCRIPTION_CONTEXT_CHARS


def generate_hyde_passage(
    question: object,
    *,
    topic_hints: str = "",
    owner_id: str | None = None,
    chat_id: str | None = None,
    trigger_source: str = "retrieval",
) -> str:
    """Ask the configured model for one bounded hypothetical search passage."""
    cleaned_question = validate_question(question)
    hints = topic_hints.strip()
    if len(hints) > MAX_DESCRIPTION_CONTEXT_CHARS:
        raise ValueError("Topic hints exceed the allowed context budget.")
    model = build_model(Settings()).with_structured_output(HydePassage, method="json_schema")
    message = hyde_prompt.invoke(
        {
            "topic_hints": hints or "None",
            "question": cleaned_question,
        }
    )
    result = invoke_model(
        model,
        message,
        operation="hyde",
        trigger_source=trigger_source,
        prompt_name="hyde",
        user_id=owner_id,
        chat_id=chat_id,
    )
    return HydePassage.model_validate(result).hypothetical_passage
