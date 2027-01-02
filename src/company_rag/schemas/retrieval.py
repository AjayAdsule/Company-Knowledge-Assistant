"""Direct retrieval response contracts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from company_rag.schemas.answers import Citation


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


class StrategySearchResult(BaseModel):
    """Ranked chunks returned for a single labeled search variant."""

    model_config = ConfigDict(extra="forbid")

    strategy: str = Field(min_length=1)
    query: str = Field(min_length=1)
    used_fallback: bool = False
    chunks: list[RetrievedChunk]


class DocumentRetrievalRequest(BaseModel):
    """Required question for direct retrieval, with shared service validation."""

    question: str = Field(min_length=1)


class MultiSearchRequest(BaseModel):
    """Opt-in request body for testing multi-search retrieval on a chat."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)
    include_rewrite: bool = False
    include_step_back: bool = False
    include_subquestions: bool = False
    include_hyde: bool = False
    max_variants: int = Field(default=8, ge=1, le=20)
    hits_per_search: int = Field(default=10, ge=1, le=50)


class StrategyOutcome(BaseModel):
    """Execution status retained even when its queries are deduplicated."""

    strategy: str
    used_fallback: bool = False


class MultiSearchResponse(BaseModel):
    """Labeled ranked chunk lists from multiple retrieval strategies for one chat."""

    model_config = ConfigDict(extra="forbid")

    chat_id: str
    searches: list[StrategySearchResult]
    strategy_outcomes: list[StrategyOutcome] = Field(default_factory=list)


class FusedChunk(BaseModel):
    """A real document chunk ranked by Reciprocal Rank Fusion across search lists."""

    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    text: str
    source: str
    page: int = Field(ge=1)
    score: float
    rrf_score: float = Field(gt=0)
    matched_strategies: list[str] = Field(min_length=1)


class FusedSearchResponse(BaseModel):
    """Single deduplicated ranked chunk list produced by RRF."""

    model_config = ConfigDict(extra="forbid")

    chat_id: str
    rrf_k: int = Field(ge=1)
    chunks: list[FusedChunk]


class RRFSearchRequest(MultiSearchRequest):
    """Opt-in request body for testing multi-search + RRF fusion on a chat."""

    rrf_k: int = Field(default=60, ge=1, le=1000)
    limit: int = Field(default=10, ge=1, le=50)


class AnswerRequest(RRFSearchRequest):
    """Request body for chat answers with rewrite and step-back enabled by default."""

    include_rewrite: bool = True
    include_step_back: bool = True
    max_variants: int = Field(default=10, ge=1, le=20)


class ChatAnswerResponse(BaseModel):
    """Validated structured answer with citations and the fused chunks used."""

    model_config = ConfigDict(extra="forbid")

    chat_id: str
    answer: str
    citations: list[Citation]
    chunks: list[FusedChunk]


class AnswerStreamEvent(BaseModel):
    """One newline-delimited JSON envelope; complete retains the REST contract."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["status", "preview", "complete", "error"]
    message: str | None = None
    text: str | None = None
    result: ChatAnswerResponse | None = None
    status: int | None = None
