"""Owner-scoped direct retrieval and opt-in advanced RAG endpoints."""

from uuid import UUID

from fastapi import APIRouter, HTTPException

from company_rag.controllers.auth import CurrentUser, Db
from company_rag.repositories import document_repository
from company_rag.schemas.retrieval import (
    ChatAnswerResponse,
    DocumentRetrievalResponse,
    FusedSearchResponse,
    MultiSearchRequest,
    MultiSearchResponse,
    RRFSearchRequest,
)
from company_rag.services.policy_service import AnswerGenerationError
from company_rag.services.uploaded_document_retrieval_service import (
    answer_chat_documents_with_rrf,
    retrieve_chat_documents,
    retrieve_chat_documents_multi_search,
    retrieve_chat_documents_rrf,
)

router = APIRouter(prefix="/documents", tags=["retrieval"])


@router.post("/{chat_id}/retrieve", response_model=DocumentRetrievalResponse)
def retrieve_documents_in_chat(
    chat_id: UUID, question: dict[str, str], user: CurrentUser, db: Db
) -> DocumentRetrievalResponse:
    try:
        return retrieve_chat_documents(db, user.id, str(chat_id), question.get("question"))
    except document_repository.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except ValueError:
        raise HTTPException(422, "A valid question is required.") from None


@router.post("/{chat_id}/multi-search", response_model=MultiSearchResponse)
def multi_search_documents_in_chat(
    chat_id: UUID, body: MultiSearchRequest, user: CurrentUser, db: Db
) -> MultiSearchResponse:
    """Run opt-in multi-strategy retrieval on an owned chat without altering default retrieve."""
    try:
        return retrieve_chat_documents_multi_search(
            db,
            user.id,
            str(chat_id),
            body.question,
            include_rewrite=body.include_rewrite,
            include_step_back=body.include_step_back,
            include_subquestions=body.include_subquestions,
            include_hyde=body.include_hyde,
            max_variants=body.max_variants,
            hits_per_search=body.hits_per_search,
        )
    except document_repository.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except ValueError:
        raise HTTPException(422, "A valid question is required.") from None


@router.post("/{chat_id}/rrf-search", response_model=FusedSearchResponse)
def rrf_search_documents_in_chat(
    chat_id: UUID, body: RRFSearchRequest, user: CurrentUser, db: Db
) -> FusedSearchResponse:
    """Run opt-in multi-search + RRF fusion on an owned chat."""
    try:
        return retrieve_chat_documents_rrf(
            db,
            user.id,
            str(chat_id),
            body.question,
            include_rewrite=body.include_rewrite,
            include_step_back=body.include_step_back,
            include_subquestions=body.include_subquestions,
            include_hyde=body.include_hyde,
            max_variants=body.max_variants,
            hits_per_search=body.hits_per_search,
            rrf_k=body.rrf_k,
            limit=body.limit,
        )
    except document_repository.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except ValueError:
        raise HTTPException(422, "A valid question is required.") from None


@router.post("/{chat_id}/answer", response_model=ChatAnswerResponse)
def answer_documents_in_chat(
    chat_id: UUID, body: RRFSearchRequest, user: CurrentUser, db: Db
) -> ChatAnswerResponse:
    """Run opt-in RRF retrieval and return a citation-validated structured answer."""
    try:
        return answer_chat_documents_with_rrf(
            db,
            user.id,
            str(chat_id),
            body.question,
            include_rewrite=body.include_rewrite,
            include_step_back=body.include_step_back,
            include_subquestions=body.include_subquestions,
            include_hyde=body.include_hyde,
            max_variants=body.max_variants,
            hits_per_search=body.hits_per_search,
            rrf_k=body.rrf_k,
            limit=body.limit,
        )
    except document_repository.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except ValueError:
        raise HTTPException(422, "A valid question is required.") from None
    except AnswerGenerationError:
        raise HTTPException(503, "Answer generation is temporarily unavailable.") from None
