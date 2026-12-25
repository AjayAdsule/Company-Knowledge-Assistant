"""Validated output contract for step-back question generation."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_STEP_BACK_QUESTION_CHARS = 500


class StepBackQuestion(BaseModel):
    """A single bounded broader question to retrieve background context."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", hide_input_in_errors=True)

    step_back_question: str = Field(min_length=1, max_length=MAX_STEP_BACK_QUESTION_CHARS)

    @field_validator("step_back_question")
    @classmethod
    def collapse_whitespace(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Step-back question must not be blank.")
        return cleaned
