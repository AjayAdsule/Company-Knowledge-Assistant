"""Persist operational metadata about model calls without request content."""

from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.orm import Session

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


def summarize_chat_calls(
    db: Session, owner_id: str, chat_id: str, started_at: datetime, ended_at: datetime
) -> tuple[int, int, int | None]:
    """Count a chat's calls in a benchmark window, preserving missing token usage."""
    from sqlalchemy import select

    rows = list(
        db.scalars(
            select(LLMCall).where(
                LLMCall.user_id == owner_id,
                LLMCall.chat_id == chat_id,
                LLMCall.started_at >= started_at,
                LLMCall.started_at <= ended_at,
            )
        )
    )
    tokens = (
        None
        if any(row.total_tokens is None for row in rows)
        else sum(row.total_tokens for row in rows)
    )
    return len(rows), sum(row.status == "failed" for row in rows), tokens
