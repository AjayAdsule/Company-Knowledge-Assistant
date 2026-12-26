"""Check bounded topic samples and safe description persistence behavior."""

from unittest.mock import Mock

import pytest
from langchain_core.documents import Document

from company_rag.repositories import upload_repository
from company_rag.repositories.pdf_storage import DocumentError
from company_rag.services.documents import description as description_service
from company_rag.services.documents import indexing as pdf_indexing_service


def test_build_document_sample_is_bounded_and_spans_document():
    pages = [
        Document(page_content=f"Page content {number}. " * 200, metadata={"page": number})
        for number in range(20)
    ]

    sample = description_service.build_document_sample(pages)

    assert len(sample) <= description_service.MAX_SAMPLE_CHARS
    assert sample.count("\n\n") <= 4
    assert "Page 1:" in sample
    assert "Page 20:" in sample


def test_build_document_sample_returns_empty_for_no_pages():
    assert description_service.build_document_sample([]) == ""


def test_generate_document_description_validates_structured_model_output(monkeypatch):
    model = Mock()
    model.with_structured_output.return_value = "structured-model"
    monkeypatch.setattr(description_service, "Settings", Mock(return_value="settings"))
    monkeypatch.setattr(description_service, "build_model", Mock(return_value=model))
    invoke = Mock(return_value={"description": "Introductory biology and genetics."})
    monkeypatch.setattr(description_service, "invoke_model", invoke)
    pages = [Document(page_content="Cells and genetics", metadata={"page": 0})]

    result = description_service.generate_document_description(
        pages,
        owner_id="owner-id",
        chat_id="chat-id",
        document_id="document-id",
    )

    assert result == "Introductory biology and genetics."
    invoke.assert_called_once()
    assert invoke.call_args.kwargs["operation"] == "document_description"
    assert invoke.call_args.kwargs["trigger_source"] == "upload_worker"
    assert invoke.call_args.kwargs["user_id"] == "owner-id"
    assert invoke.call_args.kwargs["chat_id"] == "chat-id"
    assert invoke.call_args.kwargs["document_id"] == "document-id"


@pytest.mark.parametrize(
    ("state", "description", "expected_status"),
    [
        (("pending", None), "A short topic description.", "ready"),
        (("failed", None), None, "failed"),
    ],
)
def test_uploaded_description_records_generation_outcome(
    monkeypatch, state, description, expected_status
):
    monkeypatch.setattr(
        upload_repository, "find_document_description_state", Mock(return_value=state)
    )
    save = Mock()
    monkeypatch.setattr(upload_repository, "save_document_description", save)
    generate = Mock(return_value=description)
    if expected_status == "failed":
        generate.side_effect = RuntimeError("provider error")
    monkeypatch.setattr(pdf_indexing_service, "generate_document_description", generate)
    pages = [Document(page_content="Some topics", metadata={"page": 0})]

    pdf_indexing_service.PdfIndexingService._describe_uploaded_document(
        "document-id", {"owner_id": "owner-id", "chat_id": "chat-id"}, pages
    )

    save.assert_called_once_with("document-id", "owner-id", "chat-id", description, expected_status)


def test_ready_description_is_reused_without_another_model_call(monkeypatch):
    monkeypatch.setattr(
        upload_repository,
        "find_document_description_state",
        Mock(return_value=("ready", "Existing topic description.")),
    )
    generate = Mock()
    save = Mock()
    monkeypatch.setattr(pdf_indexing_service, "generate_document_description", generate)
    monkeypatch.setattr(upload_repository, "save_document_description", save)

    pdf_indexing_service.PdfIndexingService._describe_uploaded_document(
        "document-id",
        {"owner_id": "owner-id", "chat_id": "chat-id"},
        [Document(page_content="Some topics")],
    )

    generate.assert_not_called()
    save.assert_not_called()


def test_description_rejects_upload_not_found_for_owner_and_chat(monkeypatch):
    monkeypatch.setattr(
        upload_repository, "find_document_description_state", Mock(return_value=None)
    )

    with pytest.raises(DocumentError, match="ownership does not match"):
        pdf_indexing_service.PdfIndexingService._describe_uploaded_document(
            "document-id",
            {"owner_id": "wrong-owner", "chat_id": "wrong-chat"},
            [Document(page_content="Some topics")],
        )
