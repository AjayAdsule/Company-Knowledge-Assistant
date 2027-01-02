"""Retrieve stored chunks from an owned uploaded document, with optional query strategies."""

from uuid import UUID

from company_rag.core.config import RetrievalSettings
from company_rag.guardrails.input import validate_question
from company_rag.repositories import (
    chat_repository,
    pdf_storage,
    upload_repository,
    vector_repository,
)
from company_rag.schemas.retrieval import (
    DocumentRetrievalResponse,
    FusedSearchResponse,
    MultiSearchResponse,
    RetrievedChunk,
    StrategySearchResult,
)
from company_rag.services.retrieval.fusion import fuse_search_results
from company_rag.services.retrieval.reranker import rerank_chunks
from company_rag.services.retrieval.variants import (
    _collect_search_variants,
    _resolve_hyde_query,
    _resolve_search_query,
    _resolve_step_back_query,
    _resolve_subquestions,
)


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
    if chat_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise pdf_storage.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = upload_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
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
    chunks = rerank_chunks(cleaned_question, chunks)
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
    if chat_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise pdf_storage.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = upload_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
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
    if chat_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise pdf_storage.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = upload_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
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
    if chat_repository.find_owned_chat(db, parsed_chat_id, owner_id) is None:
        raise pdf_storage.DocumentError("Chat was not found.")
    cleaned_question = validate_question(question)
    document_ids = upload_repository.list_chat_document_ids(db, parsed_chat_id, owner_id)
    if not document_ids:
        return MultiSearchResponse(
            chat_id=parsed_chat_id,
            searches=[StrategySearchResult(strategy="original", query=cleaned_question, chunks=[])],
        )

    variants, outcomes = _collect_search_variants(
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
    return MultiSearchResponse(
        chat_id=parsed_chat_id, searches=searches, strategy_outcomes=outcomes
    )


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
    rerank: bool = False,
) -> FusedSearchResponse:
    """Run multi-search and merge its labeled lists into one ranked list via RRF."""
    cleaned_question = validate_question(question) if rerank else None
    multi_response = retrieve_chat_documents_multi_search(
        db,
        owner_id,
        chat_id,
        cleaned_question if cleaned_question is not None else question,
        include_rewrite=include_rewrite,
        include_step_back=include_step_back,
        include_subquestions=include_subquestions,
        include_hyde=include_hyde,
        max_variants=max_variants,
        hits_per_search=hits_per_search,
    )
    fused_chunks = fuse_search_results(multi_response.searches, rrf_k=rrf_k, limit=limit)
    if rerank and cleaned_question is not None:
        fused_chunks = rerank_chunks(cleaned_question, fused_chunks)
    return FusedSearchResponse(chat_id=multi_response.chat_id, rrf_k=rrf_k, chunks=fused_chunks)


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
