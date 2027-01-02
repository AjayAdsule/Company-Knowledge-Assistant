"""Rerank retrieved real document chunks with Qwen3-Rerank."""

import json
import logging
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from pydantic import ValidationError

from company_rag.core.config import RerankerSettings
from company_rag.core.logger import safe_error_details
from company_rag.schemas.retrieval import FusedChunk, RetrievedChunk

logger = logging.getLogger("company_rag.retrieval.reranker")

RERANK_MODEL = "qwen3-rerank"


class RerankerError(RuntimeError):
    """Raised when Qwen cannot return a valid ordering for the candidate chunks."""


def _rerank_endpoint(base_url: str | None) -> str:
    """Build the regional Qwen rerank endpoint from the configured Qwen host."""
    endpoint = urlsplit(base_url or "")
    if (
        endpoint.scheme != "https"
        or not endpoint.hostname
        or endpoint.username
        or endpoint.password
        or endpoint.query
        or endpoint.fragment
    ):
        raise RerankerError("A valid HTTPS Qwen endpoint is required for reranking.")
    return f"{endpoint.scheme}://{endpoint.netloc}/compatible-api/v1/reranks"


def _request_chunk_order[Chunk: (RetrievedChunk, FusedChunk)](
    question: str, chunks: list[Chunk]
) -> list[Chunk]:
    """Call Qwen and return every candidate in the provider's ranked order."""
    settings = RerankerSettings()
    if settings.dashscope_api_key is None:
        raise RerankerError("DASHSCOPE_API_KEY is required for Qwen reranking.")

    payload = json.dumps(
        {
            "model": RERANK_MODEL,
            "query": question,
            "documents": [chunk.text for chunk in chunks],
            "top_n": len(chunks),
        }
    ).encode("utf-8")
    request = Request(
        _rerank_endpoint(settings.qwen_base_url),
        data=payload,
        headers={
            "Authorization": f"Bearer {settings.dashscope_api_key.get_secret_value()}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=settings.qwen_rerank_timeout_seconds) as response:
            result = json.loads(response.read())
    except (
        HTTPError,
        HTTPException,
        URLError,
        TimeoutError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as error:
        raise RerankerError("Qwen reranking request failed.") from error

    results = result.get("results") if isinstance(result, dict) else None
    if not isinstance(results, list) or len(results) != len(chunks):
        raise RerankerError("Qwen returned an invalid reranking result.")

    ranked_indices = [item.get("index") for item in results if isinstance(item, dict)]
    if (
        len(ranked_indices) != len(chunks)
        or any(type(index) is not int or not 0 <= index < len(chunks) for index in ranked_indices)
        or len(set(ranked_indices)) != len(chunks)
    ):
        raise RerankerError("Qwen returned invalid chunk positions.")
    return [chunks[index] for index in ranked_indices]


def rerank_chunks[Chunk: (RetrievedChunk, FusedChunk)](
    question: str, chunks: list[Chunk]
) -> list[Chunk]:
    """Order existing retrieved chunks by Qwen relevance, falling back safely on errors."""
    if len(chunks) < 2:
        return chunks
    try:
        return _request_chunk_order(question, chunks)
    except (RerankerError, ValidationError, ValueError) as exc:
        logger.warning(
            "Qwen reranking failed; keeping prior chunk order error=(%s)",
            safe_error_details(exc),
        )
        return chunks
