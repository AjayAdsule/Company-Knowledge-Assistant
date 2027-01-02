"""Retrieve stored chunks from an owned uploaded document, with optional query strategies."""

from collections.abc import Callable
from types import SimpleNamespace

from company_rag.core.config import MemorySettings
from company_rag.guardrails.input import validate_question
from company_rag.repositories import upload_repository
from company_rag.schemas.answers import Citation
from company_rag.schemas.retrieval import (
    ChatAnswerResponse,
    FusedChunk,
)
from company_rag.services.chat_service import maybe_auto_title_chat
from company_rag.services.memory import (
    load_memory_context,
    record_conversation_turn,
    record_ltm_turn,
)
from company_rag.services.policy_service import generate_answer_from_chunks
from company_rag.services.retrieval.chat_search import retrieve_chat_documents_rrf


def _resolve_source_labels(
    db, owner_id: str, chat_id: str, chunks: list[FusedChunk]
) -> list[FusedChunk]:
    """Replace internal document UUID sources with original upload filenames for display."""
    if not chunks:
        return chunks
    try:
        uploads = upload_repository.list_chat_uploads(db, chat_id, owner_id)
    except Exception:
        return chunks
    id_to_name = {
        upload.id: upload.filename
        for upload in uploads
        if getattr(upload, "id", None) and getattr(upload, "filename", None)
    }
    if not id_to_name:
        return chunks
    return [
        chunk.model_copy(update={"source": id_to_name[chunk.source]})
        if chunk.source in id_to_name
        else chunk
        for chunk in chunks
    ]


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
    memory_settings: MemorySettings | None = None,
    schedule_ltm: Callable[..., None] | None = None,
    on_answer_preview: Callable[[str], None] | None = None,
    on_validation: Callable[[], None] | None = None,
) -> ChatAnswerResponse:
    """Retrieve RRF-fused chat chunks and generate a citation-validated structured answer."""
    cleaned_question = validate_question(question)
    settings = memory_settings or MemorySettings()
    memory_context = load_memory_context(
        db,
        owner_id=owner_id,
        chat_id=chat_id,
        query=cleaned_question,
        memory_settings=settings,
    )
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
    labeled_chunks = _resolve_source_labels(db, owner_id, fused.chat_id, fused.chunks)
    evidence_points = [
        SimpleNamespace(
            payload={"text": chunk.text, "source": chunk.source, "page": chunk.page - 1}
        )
        for chunk in labeled_chunks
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
        memory_context=memory_context,
        **({"on_answer_preview": on_answer_preview} if on_answer_preview is not None else {}),
    )
    if on_validation is not None:
        on_validation()
    record_conversation_turn(
        db,
        owner_id=owner_id,
        chat_id=fused.chat_id,
        user_message=cleaned_question,
        assistant_message=answer.answer,
        citations=answer.citations,
        memory_settings=settings,
        include_ltm=schedule_ltm is None,
    )
    maybe_auto_title_chat(
        db,
        owner_id=owner_id,
        chat_id=fused.chat_id,
        question=cleaned_question,
        answer=answer.answer,
    )
    if schedule_ltm is not None and settings.memory_enabled:
        schedule_ltm(
            record_ltm_turn,
            owner_id=owner_id,
            chat_id=fused.chat_id,
            user_message=cleaned_question,
            assistant_message=answer.answer,
            memory_settings=settings,
        )
    return ChatAnswerResponse(
        chat_id=fused.chat_id,
        answer=answer.answer,
        citations=[
            Citation(source=citation.source, page=citation.page) for citation in answer.citations
        ],
        chunks=labeled_chunks,
    )
