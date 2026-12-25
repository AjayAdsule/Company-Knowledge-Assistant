"""Validated output contract for multi-part question decomposition."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_SUBQUESTIONS = 4
MAX_SUBQUESTION_CHARS = 500


class Subquestions(BaseModel):
    """A bounded list of distinct, self-contained subquestions."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", hide_input_in_errors=True)

    subquestions: list[str] = Field(min_length=1, max_length=MAX_SUBQUESTIONS)

    @field_validator("subquestions")
    @classmethod
    def clean_and_deduplicate(cls, values: list[str]) -> list[str]:
        cleaned_items: list[str] = []
        seen: set[str] = set()
        for raw in values:
            cleaned = " ".join(raw.split())
            if not cleaned:
                continue
            if len(cleaned) > MAX_SUBQUESTION_CHARS:
                raise ValueError(
                    f"Each subquestion must be at most {MAX_SUBQUESTION_CHARS} characters."
                )
            key = cleaned.casefold()
            if key in seen:
                continue
            seen.add(key)
            cleaned_items.append(cleaned)
        if not cleaned_items:
            raise ValueError("Subquestions must include at least one non-empty question.")
        return cleaned_items
