"""Direct retrieval response contracts."""

from pydantic import BaseModel, ConfigDict, Field


class RetrievedChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    text: str
    source: str
    page: int = Field(ge=1)
    score: float


class DocumentRetrievalResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chat_id: str
    chunks: list[RetrievedChunk]
