"""Policy answer and exact source/page citation contracts."""

from pydantic import BaseModel, ConfigDict, Field


class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source: str = Field(min_length=1, description="Source identifier from a retrieved chunk.")
    page: int = Field(ge=1, strict=True, description="Page number starting at 1.")


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    answer: str = Field(min_length=1, description="Answer supported by the retrieved context.")
    citations: list[Citation] = Field(
        description="Sources supporting the answer; empty when context is insufficient."
    )
