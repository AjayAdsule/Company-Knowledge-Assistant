"""Rewrite a validated user question into a clearer search query."""

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model
from company_rag.guardrails.input import validate_question
from company_rag.llm.provider import build_model
from company_rag.llm.query_rewrite_prompt import query_rewrite_prompt
from company_rag.schemas.query_rewrite import QueryRewrite
from company_rag.services.document_description_service import MAX_DESCRIPTION_CONTEXT_CHARS


def rewrite_query(
    question: object,
    *,
    topic_hints: str = "",
    owner_id: str | None = None,
    chat_id: str | None = None,
    trigger_source: str = "retrieval",
) -> str:
    """Ask the configured model for one validated rewritten search query."""
    cleaned_question = validate_question(question)
    hints = topic_hints.strip()
    if len(hints) > MAX_DESCRIPTION_CONTEXT_CHARS:
        raise ValueError("Topic hints exceed the allowed context budget.")

    model = build_model(Settings()).with_structured_output(QueryRewrite, method="function_calling")
    message = query_rewrite_prompt.invoke(
        {
            "topic_hints": hints or "None",
            "question": cleaned_question,
        }
    )
    result = invoke_model(
        model,
        message,
        operation="query_rewrite",
        trigger_source=trigger_source,
        prompt_name="query_rewrite",
        user_id=owner_id,
        chat_id=chat_id,
    )
    return QueryRewrite.model_validate(result).rewritten_query
