"""Retrieve stored chunks from an owned uploaded document, with optional query strategies."""

from types import SimpleNamespace

from company_rag.guardrails.input import validate_question
from company_rag.schemas.retrieval import (
    ChatAnswerResponse,
)
from company_rag.services.policy_service import generate_answer_from_chunks
from company_rag.services.retrieval.chat_search import retrieve_chat_documents_rrf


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
        rerank=True,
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
