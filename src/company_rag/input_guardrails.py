"""Basic question validation; scope and injection classification come later."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from company_rag.config import InputGuardrailSettings


class QuestionInput(BaseModel):
    """Require a nonblank string within the configured character limit."""

    model_config = ConfigDict(
        strict=True, str_strip_whitespace=True, extra="forbid", hide_input_in_errors=True
    )

    question: str = Field(min_length=1)

    @field_validator("question")
    @classmethod
    def check_length(cls, value: str) -> str:
        maximum = InputGuardrailSettings().max_question_length
        if len(value) > maximum:
            raise ValueError(
                f"Question must be at most {maximum} characters after trimming whitespace"
            )
        return value


def validate_question(question: object) -> str:
    """Return the cleaned question, or raise ValidationError before retrieval."""
    return QuestionInput(question=question).question
