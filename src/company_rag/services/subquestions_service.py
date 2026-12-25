"""Decompose a validated user question into bounded, distinct subquestions."""

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model
from company_rag.guardrails.input import validate_question
from company_rag.llm.provider import build_model
from company_rag.llm.subquestions_prompt import subquestions_prompt
from company_rag.schemas.subquestions import Subquestions
from company_rag.services.document_description_service import MAX_DESCRIPTION_CONTEXT_CHARS


def generate_subquestions(
    question: object,
    *,
    topic_hints: str = "",
    owner_id: str | None = None,
    chat_id: str | None = None,
    trigger_source: str = "retrieval",
) -> list[str]:
    """Ask the configured model for a validated list of distinct subquestions."""
    cleaned_question = validate_question(question)
    hints = topic_hints.strip()
    if len(hints) > MAX_DESCRIPTION_CONTEXT_CHARS:
        raise ValueError("Topic hints exceed the allowed context budget.")
    model = build_model(Settings()).with_structured_output(Subquestions, method="json_schema")
    message = subquestions_prompt.invoke(
        {
            "topic_hints": hints or "None",
            "question": cleaned_question,
        }
    )
    result = invoke_model(
        model,
        message,
        operation="subquestions",
        trigger_source=trigger_source,
        prompt_name="subquestions",
        user_id=owner_id,
        chat_id=chat_id,
    )
    return Subquestions.model_validate(result).subquestions
