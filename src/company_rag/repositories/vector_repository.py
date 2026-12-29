"""Qdrant connection lifetime, collection and vector storage operations."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from uuid import NAMESPACE_URL, uuid5

from langchain_core.documents import Document
from qdrant_client import QdrantClient, models

from company_rag.core.config import EmbeddingSettings, VectorSettings

COLLECTION_NAME = "company_policies"
UPLOAD_COLLECTION_NAME = "uploaded_documents"


@contextmanager
def connection() -> Iterator[QdrantClient]:
    client = QdrantClient(url=VectorSettings().qdrant_url)
    try:
        yield client
    finally:
        client.close()


class IndexCompatibilityError(ValueError):
    """The configured embedding model cannot safely use this collection."""


def embedding_identity() -> dict[str, str | int]:
    settings = EmbeddingSettings()
    return {
        "model": settings.embedding_model,
        "dimensions": settings.embedding_dimensions,
        "normalize": True,
    }


def validate_collection(client: QdrantClient, collection_name: str) -> None:
    """Check vector shape and recorded model identity before reading or writing."""
    expected = embedding_identity()
    config = client.get_collection(collection_name).config
    vectors = config.params.vectors
    if (
        not isinstance(vectors, models.VectorParams)
        or vectors.size != expected["dimensions"]
        or vectors.distance != models.Distance.COSINE
    ):
        raise IndexCompatibilityError(
            "Collection vector configuration differs from embedding settings."
        )
    identity = (config.metadata or {}).get("company_rag_embedding")
    if identity is None:
        raise IndexCompatibilityError(
            "Collection has no embedding identity. Verify its original model, then run "
            "company-rag adopt-index with --model and --dimensions matching that model."
        )
    if identity != expected:
        raise IndexCompatibilityError("Collection embedding model differs from embedding settings.")


def adopt_collection(
    client: QdrantClient, collection_name: str, model: str, dimensions: int
) -> None:
    """Record an operator-confirmed identity for a legacy collection without changing points."""
    expected = embedding_identity()
    if model != expected["model"] or dimensions != expected["dimensions"]:
        raise IndexCompatibilityError(
            "Confirmed model and dimensions must match embedding settings."
        )
    config = client.get_collection(collection_name).config
    vectors = config.params.vectors
    if (
        not isinstance(vectors, models.VectorParams)
        or vectors.size != dimensions
        or vectors.distance != models.Distance.COSINE
    ):
        raise IndexCompatibilityError("Legacy collection vector configuration does not match.")
    existing = (config.metadata or {}).get("company_rag_embedding")
    if existing is not None and existing != expected:
        raise IndexCompatibilityError("Collection already records another embedding identity.")
    client.update_collection(collection_name, metadata={"company_rag_embedding": expected})
    validate_collection(client, collection_name)


def ensure_collection(client: QdrantClient, collection_name: str = COLLECTION_NAME) -> bool:
    if client.collection_exists(collection_name):
        validate_collection(client, collection_name)
        return False
    identity = embedding_identity()
    client.create_collection(
        collection_name=collection_name,
        vectors_config=models.VectorParams(
            size=identity["dimensions"], distance=models.Distance.COSINE
        ),
        metadata={"company_rag_embedding": identity},
    )
    validate_collection(client, collection_name)
    return True


def upsert_chunks(
    client: QdrantClient,
    source: str,
    chunks: Sequence[Document],
    vectors: list[list[float]],
    *,
    collection_name: str = COLLECTION_NAME,
    metadata: dict[str, str] | None = None,
) -> None:
    validate_collection(client, collection_name)
    dimensions = EmbeddingSettings().embedding_dimensions
    if any(len(vector) != dimensions for vector in vectors):
        raise IndexCompatibilityError("Embedding output dimensions differ from configuration.")
    points = []
    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        page = chunk.metadata["page"]
        identity = f"{source}:{page}:{index}:{chunk.page_content}"
        points.append(
            models.PointStruct(
                id=str(uuid5(NAMESPACE_URL, identity)),
                vector=vector,
                payload={
                    "text": chunk.page_content,
                    "source": source,
                    "page": page,
                    "chunk_index": index,
                    **(metadata or {}),
                },
            )
        )
    client.upsert(collection_name=collection_name, points=points, wait=True)


def count_points(client: QdrantClient) -> int:
    return client.count(collection_name=COLLECTION_NAME, exact=True).count


def search(query: list[float]) -> list[models.ScoredPoint]:
    with connection() as client:
        validate_collection(client, COLLECTION_NAME)
        if len(query) != EmbeddingSettings().embedding_dimensions:
            raise IndexCompatibilityError("Query dimensions differ from embedding settings.")
        return client.query_points(
            collection_name=COLLECTION_NAME, query=query, limit=3, with_payload=True
        ).points


def _build_chat_document_filter(
    owner_id: str, chat_id: str, document_ids: list[str]
) -> models.Filter:
    """Build the Qdrant payload filter scoping results to an owned chat and its files."""
    return models.Filter(
        must=[
            models.FieldCondition(key="owner_id", match=models.MatchValue(value=owner_id)),
            models.FieldCondition(key="chat_id", match=models.MatchValue(value=chat_id)),
            models.FieldCondition(key="source", match=models.MatchAny(any=document_ids)),
        ]
    )


def search_chat_documents(
    query: list[float], owner_id: str, chat_id: str, document_ids: list[str]
) -> list[models.ScoredPoint]:
    """Return matching chunks that belong to the authorized chat and its files."""
    return search_chat_documents_batch([query], owner_id, chat_id, document_ids)[0]


def search_chat_documents_batch(
    queries: Sequence[list[float]],
    owner_id: str,
    chat_id: str,
    document_ids: list[str],
    *,
    limit: int = 10,
) -> list[list[models.ScoredPoint]]:
    """Run multiple vector searches over one Qdrant connection with shared chat filters."""
    if not queries:
        return []
    query_filter = _build_chat_document_filter(owner_id, chat_id, document_ids)
    with connection() as client:
        if not client.collection_exists(UPLOAD_COLLECTION_NAME):
            return [[] for _ in queries]
        validate_collection(client, UPLOAD_COLLECTION_NAME)
        if any(len(query) != EmbeddingSettings().embedding_dimensions for query in queries):
            raise IndexCompatibilityError("Query dimensions differ from embedding settings.")
        return [
            client.query_points(
                collection_name=UPLOAD_COLLECTION_NAME,
                query=query,
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            ).points
            for query in queries
        ]


def delete_chat_documents(owner_id: str, chat_id: str, document_ids: list[str]) -> None:
    """Delete all uploaded-document vectors scoped to an owned chat and its files."""
    if not document_ids:
        return
    query_filter = _build_chat_document_filter(owner_id, chat_id, document_ids)
    with connection() as client:
        if not client.collection_exists(UPLOAD_COLLECTION_NAME):
            return
        client.delete(
            collection_name=UPLOAD_COLLECTION_NAME,
            points_selector=models.FilterSelector(filter=query_filter),
            wait=True,
        )
