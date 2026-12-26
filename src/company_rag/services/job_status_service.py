"""Check upload ownership before reading an ingestion job from BullMQ."""

from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from company_rag.repositories.job_repository import find_job_state
from company_rag.repositories.upload_repository import find_owned_upload
from company_rag.schemas.job import IngestionJobPayload, JobStatusResponse


class JobNotFoundError(ValueError):
    """The job ID is invalid or its document is unavailable to this caller."""


class JobStatusUnavailableError(RuntimeError):
    """The queue could not provide a supported status."""


def authorize_job(db: Session, owner_id: str, job_id: str) -> UUID:
    """Return the owned document ID represented by a canonical ingestion job ID."""
    prefix = "index-"
    if not job_id.startswith(prefix):
        raise JobNotFoundError("Job was not found.")
    try:
        document_id = UUID(job_id[len(prefix) :])
    except ValueError:
        raise JobNotFoundError("Job was not found.") from None
    if job_id != f"{prefix}{document_id}":
        raise JobNotFoundError("Job was not found.")
    if find_owned_upload(db, str(document_id), owner_id) is None:
        raise JobNotFoundError("Job was not found.")
    return document_id


async def get_job_status(db: Session, owner_id: str, job_id: str) -> JobStatusResponse:
    """Authorize first, then read and translate the queue state."""
    document_id = authorize_job(db, owner_id, job_id)
    try:
        stored = await find_job_state(job_id)
    except Exception:
        raise JobStatusUnavailableError("Job status is temporarily unavailable.") from None
    if stored is None:
        raise JobNotFoundError("Job was not found.")
    payload, queue_state = stored
    try:
        parsed = IngestionJobPayload.model_validate(payload)
    except ValidationError:
        raise JobStatusUnavailableError("Job status is temporarily unavailable.") from None
    if parsed.document_id != document_id:
        raise JobStatusUnavailableError("Job status is temporarily unavailable.")
    public_state = {
        "wait": "waiting",
        "waiting": "waiting",
        "delayed": "waiting",
        "prioritized": "waiting",
        "waiting-children": "waiting",
        "active": "running",
        "completed": "completed",
        "failed": "failed",
    }.get(queue_state)
    if public_state is None:
        raise JobStatusUnavailableError("Job status is temporarily unavailable.")
    return JobStatusResponse(job_id=job_id, document_id=document_id, status=public_state)
