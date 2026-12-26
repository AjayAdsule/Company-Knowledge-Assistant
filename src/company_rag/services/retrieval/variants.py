"""Retrieve stored chunks from an owned uploaded document, with optional query strategies."""

import logging
from concurrent.futures import ThreadPoolExecutor

from company_rag.core.logger import safe_error_details
from company_rag.schemas.retrieval import (
    StrategyOutcome,
)
from company_rag.services.documents.description import load_chat_description_context
from company_rag.services.hyde_service import generate_hyde_passage
from company_rag.services.query_rewrite_service import rewrite_query
from company_rag.services.step_back_service import generate_step_back_question
from company_rag.services.subquestions_service import generate_subquestions

logger = logging.getLogger("company_rag.retrieval")


def _resolve_search_query(db, owner_id: str, chat_id: str, question: str) -> tuple[str, bool]:
    """Rewrite a validated question with chat topic hints, returning (query, used_fallback)."""
    topic_hints = ""
    try:
        topic_hints = load_chat_description_context(db, owner_id, chat_id)
    except Exception as exc:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.warning(
            "Description context load failed; rewriting without hints error=(%s)",
            safe_error_details(exc),
        )
    try:
        rewritten = rewrite_query(
            question,
            topic_hints=topic_hints,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return rewritten, False
    except Exception as exc:
        logger.warning(
            "Query rewrite failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return question, True


def _resolve_step_back_query(owner_id: str, chat_id: str, question: str) -> tuple[str, bool]:
    """Generate a broader step-back search query, returning (query, used_fallback)."""
    try:
        step_back = generate_step_back_question(
            question,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return step_back, False
    except Exception as exc:
        logger.warning(
            "Step-back question failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return question, True


def _resolve_subquestions(db, owner_id: str, chat_id: str, question: str) -> tuple[list[str], bool]:
    """Generate distinct subquestions with chat topic hints, returning (queries, used_fallback)."""
    topic_hints = ""
    try:
        topic_hints = load_chat_description_context(db, owner_id, chat_id)
    except Exception as exc:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.warning(
            "Description context load failed; decomposing without hints error=(%s)",
            safe_error_details(exc),
        )
    try:
        subquestions = generate_subquestions(
            question,
            topic_hints=topic_hints,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return subquestions, False
    except Exception as exc:
        logger.warning(
            "Subquestions generation failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return [question], True


def _resolve_hyde_query(db, owner_id: str, chat_id: str, question: str) -> tuple[str, bool]:
    """Generate a hypothetical search passage with topic hints, returning (query, fallback)."""
    topic_hints = ""
    try:
        topic_hints = load_chat_description_context(db, owner_id, chat_id)
    except Exception as exc:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.warning(
            "Description context load failed; generating HyDE without hints error=(%s)",
            safe_error_details(exc),
        )
    try:
        passage = generate_hyde_passage(
            question,
            topic_hints=topic_hints,
            owner_id=owner_id,
            chat_id=chat_id,
        )
        return passage, False
    except Exception as exc:
        logger.warning(
            "HyDE generation failed; falling back to original question error=(%s)",
            safe_error_details(exc),
        )
        return question, True


def _load_topic_hints(db, owner_id: str, chat_id: str) -> str:
    """Load bounded chat topic hints once on the request thread, failing safely to empty."""
    try:
        return load_chat_description_context(db, owner_id, chat_id)
    except Exception as exc:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.warning(
            "Description context load failed; proceeding without hints error=(%s)",
            safe_error_details(exc),
        )
        return ""


def _run_strategy_variants(
    strategy: str,
    fn,
    *args,
    fallback_queries: list[str],
    **kwargs,
) -> list[tuple[str, str, bool]]:
    """Execute one query-expansion strategy and normalize its outputs with safe fallback."""
    try:
        result = fn(*args, **kwargs)
        queries = result if isinstance(result, list) else [result]
        if not queries or any(not isinstance(query, str) or not query.strip() for query in queries):
            raise ValueError("Strategy returned invalid queries.")
        return [(strategy, query, False) for query in queries]
    except Exception as exc:
        logger.warning(
            "Multi-search strategy failed; falling back strategy=%s error=(%s)",
            strategy,
            safe_error_details(exc),
        )
        return [(strategy, query, True) for query in fallback_queries]


def _collect_search_variants(
    db,
    owner_id: str,
    parsed_chat_id: str,
    cleaned_question: str,
    *,
    include_rewrite: bool,
    include_step_back: bool,
    include_subquestions: bool,
    include_hyde: bool,
    max_variants: int,
) -> tuple[list[tuple[str, str, bool]], list[StrategyOutcome]]:
    """Generate enabled query variants concurrently and deduplicate within max_variants."""
    if max_variants == 1:
        return [("original", cleaned_question, False)], []

    enabled = [
        name
        for name, enabled in [
            ("rewrite", include_rewrite),
            ("step_back", include_step_back),
            ("subquestion", include_subquestions),
            ("hyde", include_hyde),
        ]
        if enabled
    ][: max_variants - 1]
    needs_hints = any(name in enabled for name in ("rewrite", "subquestion", "hyde"))
    topic_hints = _load_topic_hints(db, owner_id, parsed_chat_id) if needs_hints else ""

    strategy_calls: list[tuple[str, object, dict[str, object]]] = []
    if "rewrite" in enabled:
        strategy_calls.append(
            (
                "rewrite",
                rewrite_query,
                {
                    "topic_hints": topic_hints,
                    "owner_id": owner_id,
                    "chat_id": parsed_chat_id,
                },
            )
        )
    if "step_back" in enabled:
        strategy_calls.append(
            (
                "step_back",
                generate_step_back_question,
                {"owner_id": owner_id, "chat_id": parsed_chat_id},
            )
        )
    if "subquestion" in enabled:
        strategy_calls.append(
            (
                "subquestion",
                generate_subquestions,
                {
                    "topic_hints": topic_hints,
                    "owner_id": owner_id,
                    "chat_id": parsed_chat_id,
                },
            )
        )
    if "hyde" in enabled:
        strategy_calls.append(
            (
                "hyde",
                generate_hyde_passage,
                {
                    "topic_hints": topic_hints,
                    "owner_id": owner_id,
                    "chat_id": parsed_chat_id,
                },
            )
        )

    raw_variants: list[tuple[str, str, bool]] = [("original", cleaned_question, False)]
    outcomes: list[StrategyOutcome] = []
    if strategy_calls:
        with ThreadPoolExecutor(max_workers=len(strategy_calls)) as executor:
            futures = [
                executor.submit(
                    _run_strategy_variants,
                    strategy,
                    fn,
                    cleaned_question,
                    fallback_queries=[cleaned_question],
                    **kwargs,
                )
                for strategy, fn, kwargs in strategy_calls
            ]
            for future in futures:
                result = future.result()
                # Reserve one query slot for every other scheduled strategy.
                strategy_limit = max_variants - len(strategy_calls)
                raw_variants.extend(result[:strategy_limit])
                outcomes.append(StrategyOutcome(strategy=result[0][0], used_fallback=result[0][2]))

    bounded: list[tuple[str, str, bool]] = []
    seen_queries: set[str] = set()
    for strategy, query, used_fallback in raw_variants:
        normalized = query.strip().casefold()
        if not normalized or normalized in seen_queries:
            continue
        seen_queries.add(normalized)
        bounded.append((strategy, query, used_fallback))
        if len(bounded) >= max_variants:
            break
    return bounded, outcomes
