"""Validated output contract for query rewriting."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_REWRITTEN_QUERY_CHARS = 500


class QueryRewrite(BaseModel):
    """A single bounded rewritten search query preserving the user's intent."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", hide_input_in_errors=True)

    rewritten_query: str = Field(min_length=1, max_length=MAX_REWRITTEN_QUERY_CHARS)

    @field_validator("rewritten_query")
    @classmethod
    def collapse_whitespace(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Rewritten query must not be blank.")
        return cleaned
