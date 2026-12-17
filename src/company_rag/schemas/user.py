"""Validated backend user identity; not authentication."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class UserContext(BaseModel):
    """Identity supplied by a trusted backend session, never by the question.

    Validation checks the shape of this object; it does not authenticate a user.
    Only employee and HR roles exist in the current fictional fixtures.
    """

    model_config = ConfigDict(
        strict=True,
        str_strip_whitespace=True,
        extra="forbid",
        frozen=True,
        revalidate_instances="always",
        hide_input_in_errors=True,
    )

    employee_id: str = Field(min_length=1)
    role: Literal["employee", "hr"]
