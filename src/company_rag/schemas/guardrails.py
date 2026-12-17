"""Typed classifier decisions; these never grant access."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScopeDecision(BaseModel):
    """A screening decision, never an authorization grant or a policy answer."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    decision: Literal["allow", "out_of_scope", "needs_clarification", "injection_attempt"]
    reason: str = Field(min_length=1, max_length=400, description="Brief classification rationale.")
