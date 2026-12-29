"""Owner-scoped direct retrieval and opt-in advanced RAG endpoints."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse

from company_rag.controllers.dependencies import CurrentUser, Db
from company_rag.repositories import pdf_storage
from company_rag.repositories.chat_repository import find_owned_chat
from company_rag.repositories.vector_repository import IndexCompatibilityError
from company_rag.schemas.retrieval import (
    AnswerRequest,
    ChatAnswerResponse,
    DocumentRetrievalRequest,
    DocumentRetrievalResponse,
    FusedSearchResponse,
    MultiSearchRequest,
    MultiSearchResponse,
    RRFSearchRequest,
)
from company_rag.services.policy_service import AnswerGenerationError
from company_rag.services.retrieval.answer_stream import stream_chat_answer
from company_rag.services.retrieval.chat_answer import answer_chat_documents_with_rrf
from company_rag.services.retrieval.chat_search import (
    retrieve_chat_documents,
    retrieve_chat_documents_multi_search,
    retrieve_chat_documents_rrf,
)

router = APIRouter(prefix="/documents", tags=["retrieval"])


@router.post("/{chat_id}/retrieve", response_model=DocumentRetrievalResponse)
def retrieve_documents_in_chat(
    chat_id: UUID, question: DocumentRetrievalRequest, user: CurrentUser, db: Db
) -> DocumentRetrievalResponse:
    try:
        return retrieve_chat_documents(db, user.id, str(chat_id), question.question)
    except pdf_storage.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except IndexCompatibilityError:
        raise HTTPException(503, "Document index configuration requires maintenance.") from None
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
    except pdf_storage.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except IndexCompatibilityError:
        raise HTTPException(503, "Document index configuration requires maintenance.") from None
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
    except pdf_storage.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except IndexCompatibilityError:
        raise HTTPException(503, "Document index configuration requires maintenance.") from None
    except ValueError:
        raise HTTPException(422, "A valid question is required.") from None


@router.post("/{chat_id}/answer", response_model=ChatAnswerResponse)
def answer_documents_in_chat(
    chat_id: UUID,
    body: RRFSearchRequest,
    user: CurrentUser,
    db: Db,
    background_tasks: BackgroundTasks,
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
            schedule_ltm=background_tasks.add_task,
        )
    except pdf_storage.DocumentError:
        raise HTTPException(404, "Chat was not found.") from None
    except IndexCompatibilityError:
        raise HTTPException(503, "Document index configuration requires maintenance.") from None
    except ValueError:
        raise HTTPException(422, "A valid question is required.") from None
    except AnswerGenerationError:
        raise HTTPException(503, "Answer generation is temporarily unavailable.") from None


@router.post("/{chat_id}/answer/stream", response_class=StreamingResponse)
def stream_answer_documents_in_chat(
    chat_id: UUID,
    body: AnswerRequest,
    user: CurrentUser,
    db: Db,
    background_tasks: BackgroundTasks,
) -> StreamingResponse:
    """Authorize before opening a stream; generation owns its database lifetime."""
    if find_owned_chat(db, str(chat_id), user.id) is None:
        raise HTTPException(404, "Chat was not found.")
    return StreamingResponse(
        stream_chat_answer(user.id, str(chat_id), body, background_tasks.add_task),
        background=background_tasks,
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
