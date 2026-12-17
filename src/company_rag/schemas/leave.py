"""Validated leave balances and constrained conversational answers."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LeaveBalance(BaseModel):
    """Only the requested employee's remaining days and their source."""

    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    employee_id: str = Field(min_length=1)
    annual_remaining: int = Field(ge=0)
    sick_remaining: int = Field(ge=0)
    source: Literal["fixtures/employees.csv"] = "fixtures/employees.csv"


class LeaveToolAnswer(LeaveBalance):
    """Structured final answer: typed balances, provenance and a concise sentence."""

    model_config = ConfigDict(
        strict=True, extra="forbid", hide_input_in_errors=True, str_strip_whitespace=True
    )
    answer: str = Field(
        min_length=1, description="The required sentence using the tool's balances."
    )
