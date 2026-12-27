"""Coordinate PostgreSQL short-term history and Mem0 long-term memory for chat turns."""

import logging
from collections.abc import Sequence
from typing import Any

from company_rag.core.config import MemorySettings
from company_rag.core.logger import safe_error_details
from company_rag.repositories.message_repository import list_recent_messages, save_message
from company_rag.schemas.answers import Citation
from company_rag.schemas.memory_schema import MemoryItem
from company_rag.services.memory.ltm import add_memory, search_memories

logger = logging.getLogger("company_rag.memory")

MAX_MEMORY_CONTEXT_CHARS = 3000


def format_memory_context(
    memories: Sequence[MemoryItem],
    messages: Sequence[Any],
    *,
    max_chars: int = MAX_MEMORY_CONTEXT_CHARS,
) -> str | None:
    """Format LTM facts and recent STM turns into a bounded, non-evidential prompt block."""
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")

    sections: list[str] = []
    memory_lines = [f"- {item.memory.strip()}" for item in memories if item.memory.strip()]
    if memory_lines:
        sections.append(
            "User background & preferences (context only, never cite as evidence):\n"
            + "\n".join(memory_lines)
        )

    history_lines: list[str] = []
    for msg in messages:
        role = getattr(msg, "role", None)
        content = getattr(msg, "content", None)
        if role not in {"user", "assistant"} or not isinstance(content, str):
            continue
        cleaned = content.strip()
        if cleaned:
            label = "User" if role == "user" else "Assistant"
            history_lines.append(f"{label}: {cleaned}")
    if history_lines:
        sections.append(
            "Recent conversation history (context only, never cite as evidence):\n"
            + "\n".join(history_lines)
        )

    if not sections:
        return None

    combined = "\n\n".join(sections)
    if len(combined) <= max_chars:
        return combined
    return combined[:max_chars].rstrip()


def load_memory_context(
    db: Any,
    *,
    owner_id: str,
    chat_id: str,
    query: str,
    memory_settings: MemorySettings | None = None,
) -> str | None:
    """Load bounded STM turns and owner-scoped LTM facts when memory is enabled."""
    settings = memory_settings or MemorySettings()
    if not settings.memory_enabled:
        return None

    messages: list[Any] = []
    try:
        messages = list_recent_messages(
            db,
            owner_id=owner_id,
            chat_id=chat_id,
            limit=settings.memory_history_window,
        )
    except Exception as exc:
        rollback = getattr(db, "rollback", None)
        if callable(rollback):
            rollback()
        logger.warning("STM history load failed safely (%s)", safe_error_details(exc))

    memories = search_memories(
        query,
        owner_id=owner_id,
        top_k=settings.memory_top_k,
        memory_settings=settings,
    )
    return format_memory_context(memories, messages)


def record_ltm_turn(
    *,
    owner_id: str,
    chat_id: str,
    user_message: str,
    assistant_message: str,
    memory_settings: MemorySettings | None = None,
) -> None:
    """Persist durable facts from a completed turn to Mem0 LTM (safe for background tasks)."""
    settings = memory_settings or MemorySettings()
    if not settings.memory_enabled:
        return

    add_memory(
        [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": assistant_message},
        ],
        owner_id=owner_id,
        chat_id=chat_id,
        memory_settings=settings,
    )


def record_conversation_turn(
    db: Any,
    *,
    owner_id: str,
    chat_id: str,
    user_message: str,
    assistant_message: str,
    citations: Sequence[Citation] = (),
    memory_settings: MemorySettings | None = None,
    include_ltm: bool = True,
) -> None:
    """Persist a completed turn to PostgreSQL STM and optionally Mem0 LTM."""
    settings = memory_settings or MemorySettings()
    try:
        save_message(db, owner_id=owner_id, chat_id=chat_id, role="user", content=user_message)
        save_message(
            db,
            owner_id=owner_id,
            chat_id=chat_id,
            role="assistant",
            content=assistant_message,
            citations=[citation.model_dump(mode="json") for citation in citations],
        )
    except Exception as exc:
        rollback = getattr(db, "rollback", None)
        if callable(rollback):
            rollback()
        logger.warning("STM turn save failed safely (%s)", safe_error_details(exc))

    if include_ltm and settings.memory_enabled:
        record_ltm_turn(
            owner_id=owner_id,
            chat_id=chat_id,
            user_message=user_message,
            assistant_message=assistant_message,
            memory_settings=settings,
        )
