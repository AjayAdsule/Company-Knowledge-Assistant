"""Thin wrapper around Mem0 for owner-scoped long-term chat memory."""

import logging
import os
import threading
from typing import Any

from company_rag.core.config import EmbeddingSettings, MemorySettings, Settings, VectorSettings
from company_rag.core.logger import safe_error_details
from company_rag.schemas.memory_schema import MemoryItem

logger = logging.getLogger("company_rag.memory")

_client_lock = threading.Lock()
_memory_client: Any | None = None
_memory_config_key: tuple[str, ...] | None = None


def build_mem0_config(
    settings: Settings,
    embedding_settings: EmbeddingSettings,
    vector_settings: VectorSettings,
    memory_settings: MemorySettings,
) -> dict[str, Any]:
    """Build a Mem0 configuration dict reusing application settings."""
    if settings.ai_provider == "gemini":
        if not settings.google_api_key or not settings.gemini_model:
            raise ValueError("Gemini credentials are required for Mem0 LLM configuration")
        llm_config: dict[str, Any] = {
            "provider": "gemini",
            "config": {
                "model": settings.gemini_model,
                "api_key": settings.google_api_key.get_secret_value(),
                "temperature": 0.1,
            },
        }
    else:
        if not settings.dashscope_api_key or not settings.qwen_model or not settings.qwen_base_url:
            raise ValueError("Qwen credentials are required for Mem0 LLM configuration")
        llm_config = {
            "provider": "openai",
            "config": {
                "model": settings.qwen_model,
                "api_key": settings.dashscope_api_key.get_secret_value(),
                "openai_base_url": settings.qwen_base_url,
                "temperature": 0.1,
            },
        }

    return {
        "vector_store": {
            "provider": "qdrant",
            "config": {
                "url": vector_settings.qdrant_url,
                "collection_name": memory_settings.memory_collection_name,
                "embedding_model_dims": embedding_settings.embedding_dimensions,
                "on_disk": True,
            },
        },
        "embedder": {
            "provider": "huggingface",
            "config": {
                "model": embedding_settings.embedding_model,
                "embedding_dims": embedding_settings.embedding_dimensions,
            },
        },
        "llm": llm_config,
    }


def _build_cache_key(
    settings: Settings,
    embedding_settings: EmbeddingSettings,
    vector_settings: VectorSettings,
    memory_settings: MemorySettings,
) -> tuple[str, ...]:
    model_name = settings.gemini_model if settings.ai_provider == "gemini" else settings.qwen_model
    return (
        settings.ai_provider,
        model_name or "",
        vector_settings.qdrant_url,
        memory_settings.memory_collection_name,
        embedding_settings.embedding_model,
        str(embedding_settings.embedding_dimensions),
    )


def _get_memory_client(memory_settings: MemorySettings) -> Any:
    """Lazily import Mem0 and return a thread-safe cached Memory instance."""
    global _memory_client, _memory_config_key

    settings = Settings()
    embedding_settings = EmbeddingSettings()
    vector_settings = VectorSettings()
    cache_key = _build_cache_key(settings, embedding_settings, vector_settings, memory_settings)

    with _client_lock:
        if _memory_client is not None and _memory_config_key == cache_key:
            return _memory_client

        # Disable Mem0 PostHog telemetry before importing the package.
        os.environ.setdefault("MEM0_TELEMETRY", "false")
        from mem0 import Memory

        config = build_mem0_config(settings, embedding_settings, vector_settings, memory_settings)
        _memory_client = Memory.from_config(config)
        _memory_config_key = cache_key
        logger.info(
            "Mem0 memory client initialized (collection=%s, provider=%s)",
            memory_settings.memory_collection_name,
            settings.ai_provider,
        )
        return _memory_client


def reset_memory_client() -> None:
    """Clear the cached Mem0 client instance."""
    global _memory_client, _memory_config_key
    with _client_lock:
        _memory_client = None
        _memory_config_key = None


def _require_owner_id(owner_id: str) -> str:
    cleaned = owner_id.strip()
    if not cleaned:
        raise ValueError("owner_id must be a non-empty string")
    return cleaned


def _build_filters(owner_id: str, chat_id: str | None = None) -> dict[str, Any]:
    filters: dict[str, Any] = {"user_id": owner_id}
    if chat_id and chat_id.strip():
        filters["run_id"] = chat_id.strip()
    return filters


def _normalize_memory_results(raw_result: object) -> list[MemoryItem]:
    """Validate Mem0 response payloads into normalized MemoryItem entries."""
    entries: object
    if isinstance(raw_result, dict):
        entries = raw_result.get("results", [])
    elif isinstance(raw_result, list):
        entries = raw_result
    else:
        return []

    if not isinstance(entries, list):
        return []

    items: list[MemoryItem] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        item_id = entry.get("id")
        memory_text = entry.get("memory")
        if not isinstance(item_id, str) or not isinstance(memory_text, str):
            continue
        item_id = item_id.strip()
        memory_text = memory_text.strip()
        if not item_id or not memory_text:
            continue
        score = entry.get("score")
        metadata = entry.get("metadata")
        items.append(
            MemoryItem(
                id=item_id,
                memory=memory_text,
                score=float(score) if isinstance(score, int | float) else None,
                metadata=metadata if isinstance(metadata, dict) else {},
            )
        )
    return items


def add_memory(
    messages: list[dict[str, str]] | str,
    *,
    owner_id: str,
    chat_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    memory_settings: MemorySettings | None = None,
    memory_client: Any | None = None,
) -> list[MemoryItem]:
    """Store durable user facts in Mem0, scoped by owner_id."""
    scoped_owner = _require_owner_id(owner_id)
    settings = memory_settings or MemorySettings()
    if memory_client is None and not settings.memory_enabled:
        return []
    if not messages:
        return []

    try:
        client = memory_client if memory_client is not None else _get_memory_client(settings)
        kwargs: dict[str, Any] = {"user_id": scoped_owner}
        if chat_id and chat_id.strip():
            kwargs["run_id"] = chat_id.strip()
        if metadata:
            kwargs["metadata"] = dict(metadata)
        raw_result = client.add(messages, **kwargs)
        items = _normalize_memory_results(raw_result)
        logger.info("Mem0 add completed (stored_count=%d)", len(items))
        return items
    except Exception as exc:
        logger.warning("Mem0 add failed safely (%s)", safe_error_details(exc))
        return []


def search_memories(
    query: str,
    *,
    owner_id: str,
    chat_id: str | None = None,
    top_k: int | None = None,
    memory_settings: MemorySettings | None = None,
    memory_client: Any | None = None,
) -> list[MemoryItem]:
    """Search Mem0 memories for the authenticated owner with safe fallback."""
    scoped_owner = _require_owner_id(owner_id)
    cleaned_query = query.strip()
    if not cleaned_query:
        return []

    settings = memory_settings or MemorySettings()
    if memory_client is None and not settings.memory_enabled:
        return []

    limit = top_k if top_k is not None else settings.memory_top_k
    if limit < 1:
        raise ValueError("top_k must be at least 1")

    try:
        client = memory_client if memory_client is not None else _get_memory_client(settings)
        filters = _build_filters(scoped_owner, chat_id)
        raw_result = client.search(query=cleaned_query, top_k=limit, filters=filters)
        items = _normalize_memory_results(raw_result)
        logger.info("Mem0 search completed (returned_count=%d)", len(items))
        return items
    except Exception as exc:
        logger.warning("Mem0 search failed safely (%s)", safe_error_details(exc))
        return []


def get_all_memories(
    *,
    owner_id: str,
    chat_id: str | None = None,
    top_k: int | None = None,
    memory_settings: MemorySettings | None = None,
    memory_client: Any | None = None,
) -> list[MemoryItem]:
    """List Mem0 memories for the authenticated owner with safe fallback."""
    scoped_owner = _require_owner_id(owner_id)
    settings = memory_settings or MemorySettings()
    if memory_client is None and not settings.memory_enabled:
        return []

    limit = top_k if top_k is not None else settings.memory_top_k
    if limit < 1:
        raise ValueError("top_k must be at least 1")

    try:
        client = memory_client if memory_client is not None else _get_memory_client(settings)
        filters = _build_filters(scoped_owner, chat_id)
        raw_result = client.get_all(filters=filters, top_k=limit)
        items = _normalize_memory_results(raw_result)
        logger.info("Mem0 get_all completed (returned_count=%d)", len(items))
        return items
    except Exception as exc:
        logger.warning("Mem0 get_all failed safely (%s)", safe_error_details(exc))
        return []
