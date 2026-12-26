"""Authenticated job-status endpoint."""

from fastapi import APIRouter, HTTPException

from company_rag.controllers.dependencies import CurrentUser, Db
from company_rag.schemas.job import JobStatusResponse
from company_rag.services.job_status_service import (
    JobNotFoundError,
    JobStatusUnavailableError,
    get_job_status,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobStatusResponse)
async def job_status(job_id: str, user: CurrentUser, db: Db) -> JobStatusResponse:
    try:
        return await get_job_status(db, user.id, job_id)
    except JobNotFoundError:
        raise HTTPException(404, "Job was not found.") from None
    except JobStatusUnavailableError:
        raise HTTPException(503, "Job status is temporarily unavailable.") from None
