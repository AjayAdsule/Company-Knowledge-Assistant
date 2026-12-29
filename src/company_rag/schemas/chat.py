"""Chat creation and response contracts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(default="New chat", min_length=1, max_length=200)


class UpdateChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)


class GeneratedChatTitle(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=80)


class ChatResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chat_id: str
    title: str
    created_at: datetime


class ChatDocumentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    filename: str
    content_type: str = "application/pdf"
