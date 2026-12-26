"""Verify multi-PDF indexing without PDF parsing, model downloads or Qdrant."""

from types import SimpleNamespace
from unittest.mock import Mock
from uuid import NAMESPACE_URL, uuid5

import pytest
from langchain_core.documents import Document

from company_rag import cli
from company_rag.repositories import pdf_storage, vector_repository
from company_rag.services.documents import indexing as pdf_indexing_service


def test_indexes_each_pdf_and_reuses_ids_on_repeat(monkeypatch, tmp_path):
    policies = tmp_path / "data" / "policies"
    policies.mkdir(parents=True)
    for name in ["security_policy.pdf", "leave_policy.pdf", "ignore.txt", "empty.pdf"]:
        (policies / name).write_bytes(b"stub")
    monkeypatch.setattr(pdf_storage, "DATA_DIR", tmp_path / "data")

    def load(source):
        if source.name == "empty.pdf":
            return []
        return [Document(page_content="Synthetic shared text", metadata={"page": 0})]

    loader = Mock(side_effect=load)
    monkeypatch.setattr(pdf_indexing_service, "load_pdf", loader)
    monkeypatch.setattr(pdf_indexing_service, "split_chunks", lambda documents: documents)
    model = Mock()
    model.embed_documents.return_value = [[0.1] * 384]
    factory = Mock(return_value=model)
    monkeypatch.setattr(pdf_indexing_service, "create_embeddings", factory)

    stored = {}
    client = Mock()
    monkeypatch.setenv("EMBEDDING_MODEL", "test-model")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "384")
    client.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(
            params=SimpleNamespace(
                vectors=vector_repository.models.VectorParams(
                    size=384, distance=vector_repository.models.Distance.COSINE
                )
            ),
            metadata={
                "company_rag_embedding": {
                    "model": "test-model",
                    "dimensions": 384,
                    "normalize": True,
                }
            },
        )
    )
    client.collection_exists.return_value = True

    def upsert(*, collection_name, points, wait):
        assert collection_name == "company_policies"
        assert wait is True
        stored.update({point.id: point for point in points})

    client.upsert.side_effect = upsert
    client.count.side_effect = lambda **kwargs: Mock(count=len(stored))
    monkeypatch.setattr(vector_repository, "QdrantClient", Mock(return_value=client))

    cli.index_policies()
    first_ids = set(stored)
    assert len(first_ids) == 2
    expected_sources = ["policies/leave_policy.pdf", "policies/security_policy.pdf"]
    assert [point.payload["source"] for point in stored.values()] == expected_sources
    for point in stored.values():
        payload = point.payload
        assert payload["page"] == 0
        assert payload["chunk_index"] == 0
        identity = f"{payload['source']}:0:0:Synthetic shared text"
        assert point.id == str(uuid5(NAMESPACE_URL, identity))
        assert len(point.vector) == 384

    cli.index_policies()
    assert set(stored) == first_ids
    assert factory.call_count == 2  # Once per run, not once per PDF.
    assert model.embed_documents.call_count == 4
    assert [
        call.args[0].relative_to(tmp_path / "data").as_posix() for call in loader.call_args_list[:3]
    ] == [
        "policies/empty.pdf",
        *expected_sources,
    ]
    assert client.close.call_count == 2


def test_closes_client_if_loading_fails(monkeypatch, tmp_path):
    policies = tmp_path / "data" / "policies"
    policies.mkdir(parents=True)
    (policies / "broken.pdf").write_bytes(b"stub")
    monkeypatch.setattr(pdf_storage, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(pdf_indexing_service, "create_embeddings", Mock())
    monkeypatch.setattr(
        pdf_indexing_service, "load_pdf", Mock(side_effect=ValueError("Invalid PDF"))
    )
    client = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", Mock(return_value=client))

    with pytest.raises(ValueError, match="Invalid PDF"):
        cli.index_policies()

    client.close.assert_called_once()
    client.upsert.assert_not_called()
