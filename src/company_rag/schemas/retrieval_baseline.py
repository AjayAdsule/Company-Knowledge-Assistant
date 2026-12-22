"""Compact retrieval evidence for comparing future search strategies."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class BaselineHit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    source: str
    page: int = Field(ge=1)
    score: float


class BaselineQuestionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    question: str
    elapsed_ms: float = Field(ge=0)
    hits: list[BaselineHit]


class RetrievalBaseline(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recorded_at: datetime
    collection: str
    embedding_model: str
    chat_id: str
    results: list[BaselineQuestionResult]


class ComparisonModeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search_query: str
    elapsed_ms: float = Field(ge=0)
    hits: list[BaselineHit]


class RewriteComparisonItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    question: str
    rewrite_fallback: bool
    original: ComparisonModeResult
    rewritten: ComparisonModeResult


class QueryRewriteComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recorded_at: datetime
    collection: str
    embedding_model: str
    chat_id: str
    results: list[RewriteComparisonItem]
