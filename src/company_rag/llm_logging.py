"""Log model invocation boundaries and safe diagnostics without request data."""

import logging
import os
import sys
from pathlib import Path
from time import perf_counter
from typing import Any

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


def invoke_model(model: Any, messages: Any, *, operation: str) -> Any:
    """Log one invoke attempt, preserve its result/exception, and never retry."""
    configure_logging()
    started = perf_counter()
    logger.info("LLM invocation started operation=%s", operation)
    try:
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
        raise
    logger.info(
        "LLM invocation returned operation=%s duration_ms=%.1f",
        operation,
        (perf_counter() - started) * 1000,
    )
    return result
