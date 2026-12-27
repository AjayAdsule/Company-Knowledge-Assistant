"""Log model invocation boundaries and safe diagnostics without request data."""

import logging
import os
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import Runnable

logger = logging.getLogger("company_rag.llm")


class _TerminalFormatter(logging.Formatter):
    """Color terminal events while leaving redirected logs as plain text."""

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        if "NO_COLOR" in os.environ or os.environ.get("TERM") == "dumb" or not sys.stderr.isatty():
            return message
        if record.levelno >= logging.ERROR:
            color = "\033[31m"  # Red: errors.
        elif record.levelno >= logging.WARNING:
            color = "\033[33m"  # Yellow: warnings.
        elif record.getMessage().startswith(("LLM invocation returned", "Tool selection checked")):
            color = "\033[32m"  # Green: response returned or selection checked.
        else:
            color = "\033[36m"  # Cyan: request starts and other informational events.
        return f"{color}{message}\033[0m"


class _CurrentStderrHandler(logging.StreamHandler):
    """Use the current stderr, including after terminal/test capture changes."""

    def emit(self, record: logging.LogRecord) -> None:
        self.stream = sys.stderr
        super().emit(record)


def configure_logging() -> None:
    """Enable application INFO logs on stderr without changing third-party loggers."""
    package_logger = logging.getLogger("company_rag")
    if not any(isinstance(handler, _CurrentStderrHandler) for handler in package_logger.handlers):
        handler = _CurrentStderrHandler()
        handler.setFormatter(_TerminalFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        package_logger.addHandler(handler)
    package_logger.setLevel(logging.INFO)
    package_logger.propagate = False


def safe_error_details(exc: Exception) -> str:
    """Describe known diagnostic fields; never include raw exception/body text."""
    detail = type(exc).__name__
    status = getattr(exc, "status_code", None)
    if type(status) is int and 100 <= status <= 599:
        detail += f", HTTP {status}"
    code = getattr(exc, "code", None)
    allowed_codes = {
        "model_not_found",
        "invalid_api_key",
        "insufficient_quota",
        "rate_limit_exceeded",
        "invalid_request_error",
        "permission_denied",
        "context_length_exceeded",
    }
    if isinstance(code, str) and code in allowed_codes:
        detail += f", code={code}"
    known_keys = {"id", "call", "name", "args", "tool_calls", "answer", "citations"}
    if isinstance(exc, KeyError) and exc.args and isinstance(exc.args[0], str):
        if exc.args[0] in known_keys:
            detail += f", missing_key={exc.args[0]}"
    return detail


def _model_usage(result: Any) -> dict[str, int | None]:
    """Read token counts from common LangChain/provider response metadata shapes."""
    usage = getattr(result, "usage_metadata", None)
    if not isinstance(usage, dict):
        llm_output = getattr(result, "llm_output", None)
        response_metadata = getattr(result, "response_metadata", None)
        if isinstance(llm_output, dict):
            response_metadata = llm_output
        usage = response_metadata if isinstance(response_metadata, dict) else {}
        usage = (
            usage.get("usage_metadata") or usage.get("token_usage") or usage.get("usage") or usage
        )
    if not isinstance(usage, dict):
        usage = {}

    def count(*keys: str) -> int | None:
        for key in keys:
            value = usage.get(key)
            if type(value) is int and value >= 0:
                return value
        return None

    cached = count(
        "cached_input_tokens",
        "cache_read_input_tokens",
        "cached_tokens",
        "cached_content_token_count",
    )
    details = usage.get("input_token_details") or usage.get("prompt_tokens_details") or {}
    if cached is None and isinstance(details, dict):
        value = details.get("cache_read") or details.get("cached_tokens")
        if type(value) is int and value >= 0:
            cached = value
    return {
        "input_tokens": count("input_tokens", "prompt_tokens", "prompt_token_count"),
        "output_tokens": count("output_tokens", "completion_tokens", "candidates_token_count"),
        "cached_input_tokens": cached,
        "cache_creation_tokens": count("cache_creation_tokens", "cache_creation_input_tokens"),
        "total_tokens": count("total_tokens", "total_token_count"),
    }


class _UsageCapture(BaseCallbackHandler):
    """Capture provider usage from LangChain callbacks, including parsed outputs."""

    def __init__(self) -> None:
        self.usage: dict[str, int | None] = {}

    def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        self.usage = _model_usage(response)
        generations = getattr(response, "generations", None)
        if not any(value is not None for value in self.usage.values()) and generations:
            try:
                self.usage = _model_usage(generations[0][0].message)
            except (AttributeError, IndexError, TypeError):
                pass


def _model_identity(model: Any) -> tuple[str | None, str | None]:
    """Return provider/model labels when exposed by the model or its wrapper."""
    candidates = [model, getattr(model, "bound", None)]
    for candidate in candidates:
        if candidate is None:
            continue
        name = getattr(candidate, "model_name", None) or getattr(candidate, "model", None)
        if isinstance(name, str):
            provider = "gemini" if "google" in type(candidate).__module__ else None
            if "openai" in type(candidate).__module__:
                provider = "qwen"
            return provider, name[:120]
    return None, None


def invoke_model(
    model: Any,
    messages: Any,
    *,
    operation: str,
    trigger_source: str = "application",
    prompt_name: str | None = None,
    prompt_version: str = "1",
    user_id: str | None = None,
    chat_id: str | None = None,
    document_id: str | None = None,
    job_id: str | None = None,
    request_id: str | None = None,
    on_stream: Callable[[Any], None] | None = None,
) -> Any:
    """Invoke once and best-effort persist safe call metadata in PostgreSQL."""
    configure_logging()
    started = perf_counter()
    started_at = datetime.now(UTC)
    call_id = str(uuid4())
    provider, model_name = _model_identity(model)
    call_values = {
        "trigger_source": trigger_source[:40],
        "stage": operation[:80],
        "operation": operation[:80],
        "prompt_name": (prompt_name or operation)[:120],
        "prompt_version": prompt_version[:40],
        "request_id": request_id[:100] if request_id else None,
        "user_id": user_id,
        "chat_id": chat_id,
        "document_id": document_id,
        "job_id": job_id[:100] if job_id else None,
        "provider": provider,
        "model_name": model_name,
        "started_at": started_at,
    }
    from company_rag.repositories import llm_call_repository

    try:
        llm_call_repository.start_call(call_id, call_values)
    except Exception as exc:
        logger.warning("LLM call telemetry start failed error=(%s)", safe_error_details(exc))
    logger.info("LLM invocation started operation=%s", operation)
    try:
        usage_capture = _UsageCapture()
        if on_stream is not None:
            result = None
            for chunk in model.stream(messages, config={"callbacks": [usage_capture]}):
                result = chunk if result is None else result + chunk
                on_stream(result)
        elif isinstance(model, Runnable):
            result = model.invoke(messages, config={"callbacks": [usage_capture]})
        else:
            result = model.invoke(messages)
    except Exception as exc:
        trace = exc.__traceback__
        while trace is not None and trace.tb_next is not None:
            trace = trace.tb_next
        location = "unavailable"
        if trace is not None:
            location = f"{Path(trace.tb_frame.f_code.co_filename).name}:{trace.tb_lineno}"
        logger.error(
            "LLM invocation failed operation=%s duration_ms=%.1f error=(%s) location=%s",
            operation,
            (perf_counter() - started) * 1000,
            safe_error_details(exc),
            location,
        )
        try:
            llm_call_repository.finish_call(
                call_id,
                {
                    "status": "failed",
                    "duration_ms": round((perf_counter() - started) * 1000),
                    "error_code": type(exc).__name__[:80],
                    "error_message": safe_error_details(exc)[:300],
                },
            )
        except Exception as telemetry_exc:
            logger.warning(
                "LLM call telemetry finish failed error=(%s)", safe_error_details(telemetry_exc)
            )
        raise
    usage = _model_usage(result)
    if not any(value is not None for value in usage.values()):
        usage = usage_capture.usage
    logger.info(
        "LLM invocation returned operation=%s duration_ms=%.1f",
        operation,
        (perf_counter() - started) * 1000,
    )
    try:
        llm_call_repository.finish_call(
            call_id,
            {
                "status": "succeeded",
                "duration_ms": round((perf_counter() - started) * 1000),
                **usage,
            },
        )
    except Exception as telemetry_exc:
        logger.warning(
            "LLM call telemetry finish failed error=(%s)", safe_error_details(telemetry_exc)
        )
    return result
