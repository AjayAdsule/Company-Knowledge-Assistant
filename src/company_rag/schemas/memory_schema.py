"""Pydantic contracts for chat memory items (STM and LTM)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from company_rag.schemas.answers import Citation


class MemoryItem(BaseModel):
    """Normalized memory entry returned by the long-term memory service."""

    id: str = Field(min_length=1)
    memory: str = Field(min_length=1)
    score: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatMessage(BaseModel):
    """Short-term conversation message stored in PostgreSQL."""

    id: str = Field(min_length=1)
    chat_id: str = Field(min_length=1)
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    created_at: datetime
