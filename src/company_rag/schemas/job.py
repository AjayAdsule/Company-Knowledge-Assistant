"""Contracts for ingestion jobs and their public status."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class IngestionJobPayload(BaseModel):
    """Identify a stored upload. Serialize with model_dump(mode="json") for BullMQ."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    document_id: UUID
    owner_id: UUID
    chat_id: UUID


class JobStatusResponse(BaseModel):
    """Safe job state returned after ownership and queue checks."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    job_id: str
    document_id: UUID
    status: Literal["waiting", "running", "completed", "failed"]
