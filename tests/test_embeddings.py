"""Check embedding configuration and the example without downloading a model."""

import runpy
import socket
from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document
from pydantic import ValidationError

from company_rag.core.config import EmbeddingSettings
from company_rag.ingestion import chunking, embeddings, pdf_loader


@pytest.fixture(autouse=True)
def isolate_settings_and_network(monkeypatch, tmp_path):
    embeddings._cached_embeddings.cache_clear()
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)

    def deny_network(*args, **kwargs):
        raise AssertionError("Embedding tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    monkeypatch.setattr(socket.socket, "connect_ex", deny_network)
    monkeypatch.setattr(socket, "create_connection", deny_network)


@pytest.mark.parametrize("value", [None, "", "   "])
def test_embedding_model_is_required(monkeypatch, value):
    if value is not None:
        monkeypatch.setenv("EMBEDDING_MODEL", value)
    with pytest.raises(ValidationError):
        EmbeddingSettings()


def test_embedding_settings_load_dotenv_and_environment(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("EMBEDDING_MODEL=test-from-file\n", encoding="utf-8")
    assert EmbeddingSettings().embedding_model == "test-from-file"
    monkeypatch.setenv("EMBEDDING_MODEL", "test-from-environment")
    assert EmbeddingSettings().embedding_model == "test-from-environment"


def test_example_uses_configured_model_and_embeds_document_chunks(monkeypatch, capsys):
    monkeypatch.setenv("EMBEDDING_MODEL", "test-embedding-model")
    constructor = Mock()
    model = constructor.return_value
    expected_vectors = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
    model.embed_documents.return_value = expected_vectors
    monkeypatch.setattr(embeddings, "HuggingFaceEmbeddings", constructor)

    documents = [Document(page_content="A complete synthetic page", metadata={"page": 0})]
    chunks = [
        Document(page_content="First synthetic chunk", metadata={"page": 0}),
        Document(page_content="Second synthetic chunk", metadata={"page": 0}),
    ]
    loader = Mock(return_value=documents)
    splitter = Mock(return_value=chunks)
    monkeypatch.setattr(pdf_loader, "load_pdf", loader)
    monkeypatch.setattr(chunking, "split_chunks", splitter)

    script = Path(__file__).resolve().parents[1] / "scripts/learning/inspect_pdf.py"
    monkeypatch.setattr("company_rag.repositories.pdf_storage.resolve_policy", lambda x: x)
    runpy.run_path(str(script))["main"](["vectors"])

    constructor.assert_called_once_with(
        model_name="test-embedding-model",
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    loader.assert_called_once_with("policies/security_policy.pdf")
    splitter.assert_called_once_with(documents)
    model.embed_documents.assert_called_once_with(
        ["First synthetic chunk", "Second synthetic chunk"]
    )
    model.embed_query.assert_not_called()
    assert "Vectors: 2 | Dimensions: 3" in capsys.readouterr().out


def test_embedding_model_is_reused_for_concurrent_calls(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setenv("EMBEDDING_MODEL", "concurrency-test-model")
    constructor = Mock()
    constructor.return_value.embed_query.return_value = [0.1, 0.2]
    monkeypatch.setattr(embeddings, "HuggingFaceEmbeddings", constructor)
    with ThreadPoolExecutor(max_workers=4) as pool:
        models = list(pool.map(lambda _: embeddings.create_embeddings(), range(8)))
        vectors = list(pool.map(lambda model: model.embed_query("synthetic"), models))
    assert all(model is models[0] for model in models)
    assert vectors == [[0.1, 0.2]] * 8
    constructor.assert_called_once()
