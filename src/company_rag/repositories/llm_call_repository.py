"""Persist operational metadata about model calls without request content."""

from datetime import UTC, datetime

from sqlalchemy import update

from company_rag.core.database import session_factory
from company_rag.models.database import LLMCall


def start_call(call_id: str, values: dict) -> None:
    """Insert a pending call record before the provider request begins."""
    with session_factory()() as db:
        db.add(LLMCall(id=call_id, status="running", **values))
        db.commit()


def finish_call(call_id: str, values: dict) -> None:
    """Save final usage, duration and success/failure state for a call."""
    with session_factory()() as db:
        db.execute(
            update(LLMCall)
            .where(LLMCall.id == call_id)
            .values(**values, completed_at=datetime.now(UTC))
        )
        db.commit()
