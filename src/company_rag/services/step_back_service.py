"""Generate a broader step-back search question from a validated user question."""

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model
from company_rag.guardrails.input import validate_question
from company_rag.llm.provider import build_model
from company_rag.llm.step_back_prompt import step_back_prompt
from company_rag.schemas.step_back import StepBackQuestion


def generate_step_back_question(
    question: object,
    *,
    owner_id: str | None = None,
    chat_id: str | None = None,
    trigger_source: str = "retrieval",
) -> str:
    """Ask the configured model for one validated broader step-back question."""
    cleaned_question = validate_question(question)
    model = build_model(Settings()).with_structured_output(StepBackQuestion, method="json_schema")
    message = step_back_prompt.invoke({"question": cleaned_question})
    result = invoke_model(
        model,
        message,
        operation="step_back_question",
        trigger_source=trigger_source,
        prompt_name="step_back_question",
        user_id=owner_id,
        chat_id=chat_id,
    )
    return StepBackQuestion.model_validate(result).step_back_question
