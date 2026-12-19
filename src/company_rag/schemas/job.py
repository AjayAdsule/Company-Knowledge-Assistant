"""Contracts shared by the ingestion producer and worker."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class IngestionJobPayload(BaseModel):
    """Identify a stored upload. Serialize with model_dump(mode="json") for BullMQ."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    document_id: UUID
