"""Input schema for the narrowly scoped own-balance tool."""

from pydantic import BaseModel, ConfigDict


class MyLeaveBalanceInput(BaseModel):
    """No model-supplied arguments are accepted for an own-balance lookup."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
