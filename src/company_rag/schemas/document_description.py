"""Validated output for short uploaded-document topic descriptions."""

from pydantic import BaseModel, Field


class DocumentDescription(BaseModel):
    description: str = Field(min_length=1, max_length=500)
