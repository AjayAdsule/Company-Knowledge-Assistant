"""Content-free metrics for direct and advanced retrieval comparisons."""

from pydantic import BaseModel, Field


class EvaluationMode(BaseModel):
    hits: int
    expected_source_hits: int
    retrieval_ms: float
    total_ms: float
    model_calls: int
    failed_model_calls: int
    total_tokens: int | None
    citation_count: int
    citation_references_valid: bool
    answer_failed: bool
    insufficient_evidence: bool


class EvaluationQuestion(BaseModel):
    question_id: str
    direct: EvaluationMode
    advanced: EvaluationMode


class EvaluationReport(BaseModel):
    results: list[EvaluationQuestion] = Field(default_factory=list)
    support_review: str = "Factual support requires review beyond citation reference validation."
    call_count_scope: str = "Calls recorded for this owner and chat during each mode window."
