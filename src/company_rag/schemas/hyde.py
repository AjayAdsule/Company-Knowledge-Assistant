"""Validated output contract for Hypothetical Document Embeddings (HyDE)."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_HYDE_PASSAGE_CHARS = 800


class HydePassage(BaseModel):
    """A single bounded hypothetical passage used strictly as a search vector aid."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", hide_input_in_errors=True)

    hypothetical_passage: str = Field(min_length=1, max_length=MAX_HYDE_PASSAGE_CHARS)

    @field_validator("hypothetical_passage")
    @classmethod
    def collapse_whitespace(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Hypothetical passage must not be blank.")
        return cleaned
