"""Retrieve stored chunks from an owned uploaded document, with optional query strategies."""

import logging
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from uuid import UUID

from company_rag.core.config import RetrievalSettings
from company_rag.core.logger import safe_error_details
from company_rag.guardrails.input import validate_question
from company_rag.repositories import document_repository, user_repository, vector_repository
from company_rag.schemas.retrieval import (
    ChatAnswerResponse,
    DocumentRetrievalResponse,
    FusedSearchResponse,
    MultiSearchResponse,
    RetrievedChunk,
    StrategySearchResult,
)
from company_rag.services.document_description_service import load_chat_description_context
from company_rag.services.hyde_service import generate_hyde_passage
from company_rag.services.policy_service import generate_answer_from_chunks
from company_rag.services.query_rewrite_service import rewrite_query
from company_rag.services.rrf_service import fuse_search_results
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


def _to_retrieved_chunks(points, minimum_score: float) -> list[RetrievedChunk]:
    """Convert Qdrant scored points into validated, score-filtered chunks."""
    return [
        RetrievedChunk(
            chunk_id=str(point.id),
            text=str(point.payload["text"]),
            source=str(point.payload["source"]),
            page=int(point.payload["page"]) + 1,
            score=float(point.score),
        )
        for point in points
        if point.score >= minimum_score
        and point.payload
        and {"text", "source", "page"}.issubset(point.payload)
    ]


def _search_chat_chunks(
    owner_id: str, parsed_chat_id: str, document_ids: list[str], search_query: str
) -> list[RetrievedChunk]:
    """Embed one search text and return score-filtered chunks scoped to the owned chat."""
    from company_rag.ingestion.embeddings import create_embeddings

    query_vector = create_embeddings().embed_query(search_query)
    points = vector_repository.search_chat_documents(
        query_vector, owner_id, parsed_chat_id, document_ids
    )
    return _to_retrieved_chunks(points, RetrievalSettings().minimum_chunk_score)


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
) -> list[tuple[str, str, bool]]:
    """Generate enabled query variants concurrently and deduplicate within max_variants."""
    needs_hints = include_rewrite or include_subquestions or include_hyde
    topic_hints = _load_topic_hints(db, owner_id, parsed_chat_id) if needs_hints else ""

    strategy_calls: list[tuple[str, object, dict[str, object]]] = []
    if include_rewrite:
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
    if include_step_back:
        strategy_calls.append(
            (
                "step_back",
                generate_step_back_question,
                {"owner_id": owner_id, "chat_id": parsed_chat_id},
            )
        )
    if include_subquestions:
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
    if include_hyde:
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
                raw_variants.extend(future.result())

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
    return bounded


def retrieve_chat_documents_with_query(
    db,
    owner_id: str,
    chat_id: str,
    question: object,
    *,
    use_query_rewrite: bool = False,
    use_step_back: bool = False,
) -> tuple[DocumentRetrievalResponse, str, bool]:
    """Return retrieved chunks alongside the search query used and strategy fallback flag."""
    if use_query_rewrite and use_step_back:
        raise ValueError("Choose either query rewrite or step-back search for a single query.")
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        return DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=[]), cleaned_question, False
    if use_query_rewrite:
        search_query, used_fallback = _resolve_search_query(
            db, owner_id, parsed_chat_id, cleaned_question
        )
    elif use_step_back:
        search_query, used_fallback = _resolve_step_back_query(
            owner_id, parsed_chat_id, cleaned_question
        )
    else:
        search_query, used_fallback = cleaned_question, False
    chunks = _search_chat_chunks(owner_id, parsed_chat_id, document_ids, search_query)
    return (
        DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=chunks),
        search_query,
        used_fallback,
    )


def retrieve_chat_documents_by_subquestions(
    db, owner_id: str, chat_id: str, question: object
) -> tuple[list[tuple[str, DocumentRetrievalResponse]], bool]:
    """Decompose a question into subquestions and retrieve chunks for each one."""
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        empty = DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=[])
        return [(cleaned_question, empty)], False
    subquestions, used_fallback = _resolve_subquestions(
        db, owner_id, parsed_chat_id, cleaned_question
    )
    results = [
        (
            subquery,
            DocumentRetrievalResponse(
                chat_id=parsed_chat_id,
                chunks=_search_chat_chunks(owner_id, parsed_chat_id, document_ids, subquery),
            ),
        )
        for subquery in subquestions
    ]
    return results, used_fallback


def retrieve_chat_documents_with_hyde(
    db, owner_id: str, chat_id: str, question: object
) -> tuple[DocumentRetrievalResponse, str, bool]:
    """Search real chat chunks using a hypothetical answer passage (never indexed or cited)."""
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        return DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=[]), cleaned_question, False
    search_text, used_fallback = _resolve_hyde_query(db, owner_id, parsed_chat_id, cleaned_question)
    chunks = _search_chat_chunks(owner_id, parsed_chat_id, document_ids, search_text)
    return (
        DocumentRetrievalResponse(chat_id=parsed_chat_id, chunks=chunks),
        search_text,
        used_fallback,
    )


def retrieve_chat_documents_multi_search(
    db,
    owner_id: str,
    chat_id: str,
    question: object,
    *,
    include_rewrite: bool = False,
    include_step_back: bool = False,
    include_subquestions: bool = False,
    include_hyde: bool = False,
    max_variants: int = 8,
    hits_per_search: int = 10,
) -> MultiSearchResponse:
    """Run multiple labeled search strategies with batched embeddings and chat-scoped Qdrant."""
    if max_variants < 1:
        raise ValueError("max_variants must be at least 1.")
    if hits_per_search < 1:
        raise ValueError("hits_per_search must be at least 1.")
    parsed_chat_id = str(UUID(chat_id))
    if user_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise document_repository.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = user_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        return MultiSearchResponse(
            chat_id=parsed_chat_id,
            searches=[StrategySearchResult(strategy="original", query=cleaned_question, chunks=[])],
        )

    variants = _collect_search_variants(
        db,
        owner_id,
        parsed_chat_id,
        cleaned_question,
        include_rewrite=include_rewrite,
        include_step_back=include_step_back,
        include_subquestions=include_subquestions,
        include_hyde=include_hyde,
        max_variants=max_variants,
    )

    from company_rag.ingestion.embeddings import create_embeddings

    vectors = create_embeddings().embed_documents([query for _, query, _ in variants])
    point_lists = vector_repository.search_chat_documents_batch(
        vectors, owner_id, parsed_chat_id, document_ids, limit=hits_per_search
    )
    minimum_score = RetrievalSettings().minimum_chunk_score
    searches = [
        StrategySearchResult(
            strategy=strategy,
            query=query,
            used_fallback=used_fallback,
            chunks=_to_retrieved_chunks(points, minimum_score),
        )
        for (strategy, query, used_fallback), points in zip(variants, point_lists, strict=True)
    ]
    return MultiSearchResponse(chat_id=parsed_chat_id, searches=searches)


def retrieve_chat_documents_rrf(
    db,
    owner_id: str,
    chat_id: str,
    question: object,
    *,
    include_rewrite: bool = False,
    include_step_back: bool = False,
    include_subquestions: bool = False,
    include_hyde: bool = False,
    max_variants: int = 8,
    hits_per_search: int = 10,
    rrf_k: int = 60,
    limit: int = 10,
) -> FusedSearchResponse:
    """Run multi-search and merge its labeled lists into one ranked list via RRF."""
    multi_response = retrieve_chat_documents_multi_search(
        db,
        owner_id,
        chat_id,
        question,
        include_rewrite=include_rewrite,
        include_step_back=include_step_back,
        include_subquestions=include_subquestions,
        include_hyde=include_hyde,
        max_variants=max_variants,
        hits_per_search=hits_per_search,
    )
    fused_chunks = fuse_search_results(multi_response.searches, rrf_k=rrf_k, limit=limit)
    return FusedSearchResponse(chat_id=multi_response.chat_id, rrf_k=rrf_k, chunks=fused_chunks)


def answer_chat_documents_with_rrf(
    db,
    owner_id: str,
    chat_id: str,
    question: object,
    *,
    include_rewrite: bool = False,
    include_step_back: bool = False,
    include_subquestions: bool = False,
    include_hyde: bool = False,
    max_variants: int = 8,
    hits_per_search: int = 10,
    rrf_k: int = 60,
    limit: int = 10,
) -> ChatAnswerResponse:
    """Retrieve RRF-fused chat chunks and generate a citation-validated structured answer."""
    cleaned_question = validate_question(question)
    fused = retrieve_chat_documents_rrf(
        db,
        owner_id,
        chat_id,
        cleaned_question,
        include_rewrite=include_rewrite,
        include_step_back=include_step_back,
        include_subquestions=include_subquestions,
        include_hyde=include_hyde,
        max_variants=max_variants,
        hits_per_search=hits_per_search,
        rrf_k=rrf_k,
        limit=limit,
    )
    evidence_points = [
        SimpleNamespace(
            payload={"text": chunk.text, "source": chunk.source, "page": chunk.page - 1}
        )
        for chunk in fused.chunks
    ]
    answer = generate_answer_from_chunks(
        cleaned_question,
        evidence_points,
        operation="chat_answer_generation",
        trigger_source="chat_rrf_answer",
        prompt_name="policy_answer",
        owner_id=owner_id,
        chat_id=fused.chat_id,
        structured_output_method="json_schema",
    )
    return ChatAnswerResponse(
        chat_id=fused.chat_id,
        answer=answer.answer,
        citations=answer.citations,
        chunks=fused.chunks,
    )


def retrieve_chat_documents(
    db,
    owner_id: str,
    chat_id: str,
    question: object,
    *,
    use_query_rewrite: bool = False,
    use_step_back: bool = False,
):
    """Authorize a chat and return matching stored chunks from its uploaded files."""
    response, _, _ = retrieve_chat_documents_with_query(
        db,
        owner_id,
        chat_id,
        question,
        use_query_rewrite=use_query_rewrite,
        use_step_back=use_step_back,
    )
    return response
