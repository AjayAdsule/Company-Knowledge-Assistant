"""Contracts for the bounded document-upload endpoint."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class UploadDocumentResponse(BaseModel):
    """Metadata returned after a PDF passes the upload checks."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1)
    content_type: Literal["application/pdf"]
    size_bytes: int = Field(ge=1)
    status: Literal["stored"]
    document_id: str = Field(min_length=1)


class QueuedDocumentResponse(UploadDocumentResponse):
    """Upload metadata returned after BullMQ confirms submission."""

    status: Literal["queued"]
    job_id: str = Field(min_length=1)


class DocumentEnqueueResponse(BaseModel):
    """Submission confirmed; an existing job may already have finished."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    status: Literal["submitted"] = "submitted"
