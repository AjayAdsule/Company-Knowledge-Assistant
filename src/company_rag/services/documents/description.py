"""Generate a small, reusable topic description from bounded PDF excerpts."""

from collections.abc import Sequence

from langchain_core.documents import Document
from sqlalchemy.orm import Session

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model
from company_rag.llm.document_description_prompt import document_description_prompt
from company_rag.llm.provider import build_model
from company_rag.repositories import upload_repository
from company_rag.schemas.document_description import DocumentDescription

MAX_SAMPLE_CHARS = 6000
MAX_CHARS_PER_PAGE = 1200
MAX_DESCRIPTION_CONTEXT_CHARS = 1500


def build_document_sample(pages: Sequence[Document]) -> str:
    """Choose bounded excerpts from evenly spaced pages, retaining page labels."""
    if not pages:
        return ""

    page_count = min(len(pages), MAX_SAMPLE_CHARS // MAX_CHARS_PER_PAGE)
    if page_count == 1:
        indexes = [0]
    else:
        indexes = [
            round(position * (len(pages) - 1) / (page_count - 1)) for position in range(page_count)
        ]

    excerpts = []
    remaining = MAX_SAMPLE_CHARS
    for index in indexes:
        page = pages[index]
        page_number = page.metadata.get("page", index) + 1
        label = f"Page {page_number}: "
        separator = "\n\n" if excerpts else ""
        if remaining <= len(label) + len(separator):
            break
        text = " ".join(page.page_content.split())[
            : min(MAX_CHARS_PER_PAGE, remaining - len(label) - len(separator))
        ]
        if text:
            excerpt = f"{label}{text}"
            excerpts.append(excerpt)
            remaining -= len(separator) + len(excerpt)
        if remaining <= 0:
            break
    return "\n\n".join(excerpts)


def generate_document_description(
    pages: Sequence[Document], *, owner_id: str, chat_id: str, document_id: str
) -> str:
    """Ask the configured model for a validated short description of sampled pages."""
    sample = build_document_sample(pages)
    if not sample:
        raise ValueError("No PDF text was available for a topic description.")

    model = build_model(Settings()).with_structured_output(
        DocumentDescription, method="function_calling"
    )
    message = document_description_prompt.invoke({"document_text": sample})
    result = invoke_model(
        model,
        message,
        operation="document_description",
        trigger_source="upload_worker",
        prompt_name="document_description",
        user_id=owner_id,
        chat_id=chat_id,
        document_id=document_id,
    )
    description = DocumentDescription.model_validate(result).description.strip()
    if not description:
        raise ValueError("The model returned an empty document description.")
    return description


def build_description_context(
    descriptions: Sequence[str], *, max_chars: int = MAX_DESCRIPTION_CONTEXT_CHARS
) -> str:
    """Format unique, normalized topic descriptions within a strict character budget."""
    if max_chars <= 0 or not descriptions:
        return ""

    entries: list[str] = []
    seen: set[str] = set()
    used_chars = 0
    for raw in descriptions:
        cleaned = " ".join(raw.split())
        if not cleaned or cleaned in seen:
            continue
        entry = f"- {cleaned}"
        separator = "\n" if entries else ""
        next_size = used_chars + len(separator) + len(entry)
        if next_size > max_chars:
            continue
        entries.append(entry)
        seen.add(cleaned)
        used_chars = next_size
    return "\n".join(entries)


def load_chat_description_context(
    db: Session,
    owner_id: str,
    chat_id: str,
    *,
    max_chars: int = MAX_DESCRIPTION_CONTEXT_CHARS,
) -> str:
    """Load bounded, ready topic hints scoped to the authenticated owner and chat."""
    if max_chars <= 0:
        return ""
    descriptions = upload_repository.list_ready_document_descriptions(db, chat_id, owner_id)
    return build_description_context(descriptions, max_chars=max_chars)
