"""Chat lifecycle workflows: safe deletion with cleanup and LLM auto-titling."""

import logging

from sqlalchemy.orm import Session

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model
from company_rag.llm.chat_title_prompt import chat_title_prompt
from company_rag.llm.provider import build_model
from company_rag.repositories.chat_repository import (
    delete_owned_chat,
    find_owned_chat,
    rename_owned_chat,
)
from company_rag.repositories.pdf_storage import delete_upload
from company_rag.repositories.upload_repository import list_chat_document_ids
from company_rag.repositories.vector_repository import delete_chat_documents
from company_rag.schemas.chat import GeneratedChatTitle

logger = logging.getLogger(__name__)

DEFAULT_CHAT_TITLES = frozenset({"untitled notebook", "new chat"})
MAX_TITLE_ANSWER_EXCERPT = 600


def is_default_chat_title(title: str) -> bool:
    """Return True when the chat still carries a default placeholder title."""
    return title.strip().lower() in DEFAULT_CHAT_TITLES


def delete_chat_with_cleanup(db: Session, owner_id: str, chat_id: str) -> bool:
    """Delete an owned chat and best-effort remove its vectors and uploaded PDF files."""
    if find_owned_chat(db, chat_id, owner_id) is None:
        return False

    document_ids = list_chat_document_ids(db, chat_id, owner_id)
    if document_ids:
        try:
            delete_chat_documents(owner_id, chat_id, document_ids)
        except Exception:
            logger.warning("Failed to remove Qdrant vectors for deleted chat %s.", chat_id)

    deleted = delete_owned_chat(db, owner_id, chat_id)
    if not deleted:
        return False

    for document_id in document_ids:
        try:
            delete_upload(document_id)
        except OSError:
            logger.warning("Failed to remove PDF file %s for deleted chat %s.", document_id, chat_id)

    return True


def _clean_generated_title(raw_title: str) -> str:
    cleaned = " ".join(raw_title.split()).strip(" \"'`“”‘’.")
    return cleaned[:80].strip()


def maybe_auto_title_chat(
    db: Session,
    *,
    owner_id: str,
    chat_id: str,
    question: str,
    answer: str,
) -> str | None:
    """Set an LLM-generated title if the owned chat still has a default placeholder name."""
    try:
        chat = find_owned_chat(db, chat_id, owner_id)
        if chat is None or not is_default_chat_title(chat.title):
            return None

        model = build_model(Settings()).with_structured_output(
            GeneratedChatTitle, method="json_schema"
        )
        prompt_value = chat_title_prompt.invoke(
            {
                "question": question[:400],
                "answer": answer[:MAX_TITLE_ANSWER_EXCERPT],
            }
        )
        result = invoke_model(
            model,
            prompt_value,
            operation="chat_title_generation",
            trigger_source="chat_rrf_answer",
            prompt_name="chat_title",
            user_id=owner_id,
            chat_id=chat_id,
        )
        title = _clean_generated_title(GeneratedChatTitle.model_validate(result).title)
        if not title:
            return None

        updated = rename_owned_chat(db, owner_id, chat_id, title)
        return updated.title if updated is not None else None
    except Exception:
        logger.warning("Auto-title generation failed for chat %s.", chat_id)
        return None
