"""Exercise real PDF parsing, splitting and embedded Qdrant without a model download."""

from unittest.mock import Mock

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from qdrant_client import QdrantClient

from company_rag import cli
from company_rag.repositories import document_repository, vector_repository
from company_rag.services import pdf_indexing_service as service


def write_pdf(path, text=None):
    writer = PdfWriter()
    writer.add_blank_page(width=600, height=800)
    if text:
        page = writer.add_blank_page(width=600, height=800)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 20 750 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = stream
    writer.write(path)


@pytest.fixture
def policies(tmp_path, monkeypatch):
    folder = tmp_path / "policies"
    folder.mkdir()
    monkeypatch.setattr(document_repository, "DATA_DIR", tmp_path)
    return folder


def test_single_document_then_repeat_and_batch(policies, monkeypatch, capsys):
    for name in ("one.pdf", "two.pdf"):
        write_pdf(policies / name, "Fictional leave policy. " * 20)

    db = str(policies.parent / "vectors")
    monkeypatch.setattr(vector_repository, "QdrantClient", lambda **kwargs: QdrantClient(path=db))
    model = Mock()
    model.embed_documents.side_effect = lambda texts: [[1.0] * 384 for text in texts]
    monkeypatch.setattr(service, "create_embeddings", Mock(return_value=model))

    def stored():
        with vector_repository.connection() as client:
            points, _ = client.scroll("company_policies", limit=100)
            return {p.id: p.payload for p in points}

    with monkeypatch.context() as context:
        context.setattr(cli, "list_policy_ids", Mock(side_effect=AssertionError("batch scan")))
        result = service.index_policy_pdf("policies/one.pdf")
        assert result.text_page_count == 1
        first = stored()
        assert len(first) == result.chunk_count > 1
        assert {payload["page"] for payload in first.values()} == {1}
        assert {payload["source"] for payload in first.values()} == {"policies/one.pdf"}
        assert cli.main(["index", "--document", "policies/one.pdf"]) == 0
        assert "Indexed: policies/one.pdf" in capsys.readouterr().out
        assert stored() == first
        service.index_policy_pdf("policies/two.pdf")
        both = stored()
        assert len(both) == 2 * len(first)
        assert {v["source"] for v in both.values()} == {"policies/one.pdf", "policies/two.pdf"}
        assert first.items() <= both.items()
    assert (
        cli.main(
            [
                "index",
            ]
        )
        == 0
    )
    assert stored() == both
    assert model.embed_documents.call_count == 5


def test_repeat_uploaded_document_upserts_same_points(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr(document_repository, "UPLOADS_DIR", uploads)
    document_id = "9e2a6fe3-4331-4a7c-a86f-e364cf514480"
    write_pdf(uploads / f"{document_id}.pdf", "Fictional upload content. " * 20)
    database = str(tmp_path / "uploaded-vectors")
    monkeypatch.setattr(
        vector_repository, "QdrantClient", lambda **kwargs: QdrantClient(path=database)
    )
    model = Mock()
    model.embed_documents.side_effect = lambda texts: [[1.0] * 384 for text in texts]
    monkeypatch.setattr(service, "create_embeddings", Mock(return_value=model))
    monkeypatch.setattr(
        service.user_repository,
        "find_document_description_state",
        Mock(return_value=("ready", "A fictional upload.")),
    )

    first_result = service.index_uploaded_pdf(
        document_id, "8e2a6fe3-4331-4a7c-a86f-e364cf514480", "7e2a6fe3-4331-4a7c-a86f-e364cf514480"
    )
    with vector_repository.connection() as client:
        first_points, _ = client.scroll(vector_repository.UPLOAD_COLLECTION_NAME, limit=100)
    second_result = service.index_uploaded_pdf(
        document_id, "8e2a6fe3-4331-4a7c-a86f-e364cf514480", "7e2a6fe3-4331-4a7c-a86f-e364cf514480"
    )
    with vector_repository.connection() as client:
        second_points, _ = client.scroll(vector_repository.UPLOAD_COLLECTION_NAME, limit=100)

    assert first_result == second_result
    assert first_result.chunk_count > 1
    assert {point.id for point in first_points} == {point.id for point in second_points}
    assert len(first_points) == len(second_points) == first_result.chunk_count
    assert {point.payload["source"] for point in second_points} == {document_id}


@pytest.mark.parametrize(
    "source",
    [
        "../other.pdf",
        "/tmp/file.pdf",
        "policies/../other.pdf",
        "policies/wrong.txt",
        "policies/missing.pdf",
        "policies/link.pdf",
        "policies//link.pdf",
    ],
)
def test_reject_invalid_document_ids(policies, source):
    outside = policies.parent / "other.pdf"
    write_pdf(outside, "Outside")
    (policies / "link.pdf").symlink_to(outside)
    with pytest.raises(document_repository.DocumentError):
        document_repository.resolve_policy(source)


@pytest.mark.parametrize(
    ("content", "message"),
    [(b"", "empty"), (None, "no searchable text"), (b"malformed", "Unable to read")],
)
def test_bad_pdf_fails_before_embedding_or_writing(policies, monkeypatch, capsys, content, message):
    path = policies / "invalid.pdf"
    if content is None:
        write_pdf(path)
    else:
        path.write_bytes(content)
    client = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", Mock(return_value=client))
    factory = Mock()
    monkeypatch.setattr(service, "create_embeddings", factory)
    assert cli.main(["index", "--document", "policies/invalid.pdf"]) == 1
    error = capsys.readouterr().err
    assert message in error
    assert str(policies) not in error
    client.upsert.assert_not_called()
    client.create_collection.assert_not_called()
    client.close.assert_called_once()
    factory.assert_not_called()
