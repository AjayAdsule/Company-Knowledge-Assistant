"""Use embedded Qdrant to verify identities without network access."""

import pytest
from qdrant_client import QdrantClient, models

from company_rag.repositories import vector_repository as vectors


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "test-model")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "3")
    client = QdrantClient(":memory:")
    try:
        yield client
    finally:
        client.close()


def test_new_collection_records_and_validates_identity(client, monkeypatch):
    assert vectors.ensure_collection(client)
    assert not vectors.ensure_collection(client)
    monkeypatch.setenv("EMBEDDING_MODEL", "another-model")
    with pytest.raises(vectors.IndexCompatibilityError, match="model differs"):
        vectors.validate_collection(client, vectors.COLLECTION_NAME)


def test_legacy_adoption_preserves_points_and_rejects_wrong_confirmation(client):
    client.create_collection(
        vectors.COLLECTION_NAME,
        vectors_config=models.VectorParams(size=3, distance=models.Distance.COSINE),
    )
    client.upsert(
        vectors.COLLECTION_NAME,
        [models.PointStruct(id=1, vector=[1.0, 0.0, 0.0], payload={"text": "synthetic"})],
    )
    with pytest.raises(vectors.IndexCompatibilityError, match="no embedding identity"):
        vectors.ensure_collection(client)
    with pytest.raises(vectors.IndexCompatibilityError, match="must match"):
        vectors.adopt_collection(client, vectors.COLLECTION_NAME, "wrong", 3)
    vectors.adopt_collection(client, vectors.COLLECTION_NAME, "test-model", 3)
    assert client.count(vectors.COLLECTION_NAME).count == 1
    assert client.retrieve(vectors.COLLECTION_NAME, [1])[0].payload["text"] == "synthetic"


def test_dimension_mismatch_and_conflicting_adoption_fail(client, monkeypatch):
    vectors.ensure_collection(client)
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "4")
    with pytest.raises(vectors.IndexCompatibilityError, match="configuration differs"):
        vectors.validate_collection(client, vectors.COLLECTION_NAME)
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "3")
    monkeypatch.setenv("EMBEDDING_MODEL", "different")
    with pytest.raises(vectors.IndexCompatibilityError, match="another embedding"):
        vectors.adopt_collection(client, vectors.COLLECTION_NAME, "different", 3)
