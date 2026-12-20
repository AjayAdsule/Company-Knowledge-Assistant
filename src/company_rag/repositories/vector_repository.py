"""Qdrant connection lifetime, collection and vector storage operations."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from uuid import NAMESPACE_URL, uuid5

from langchain_core.documents import Document
from qdrant_client import QdrantClient, models

COLLECTION_NAME = "company_policies"
UPLOAD_COLLECTION_NAME = "uploaded_documents"


@contextmanager
def connection() -> Iterator[QdrantClient]:
    client = QdrantClient(url="http://localhost:6333")
    try:
        yield client
    finally:
        client.close()


def ensure_collection(client: QdrantClient, collection_name: str = COLLECTION_NAME) -> bool:
    if client.collection_exists(collection_name):
        return False
    client.create_collection(
        collection_name=collection_name,
        vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
    )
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
        return client.query_points(
            collection_name=COLLECTION_NAME, query=query, limit=3, with_payload=True
        ).points


def search_chat_documents(
    query: list[float], owner_id: str, chat_id: str, document_ids: list[str]
) -> list[models.ScoredPoint]:
    """Return matching chunks that belong to the authorized chat and its files."""
    with connection() as client:
        if not client.collection_exists(UPLOAD_COLLECTION_NAME):
            return []
        return client.query_points(
            collection_name=UPLOAD_COLLECTION_NAME,
            query=query,
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(key="owner_id", match=models.MatchValue(value=owner_id)),
                    models.FieldCondition(key="chat_id", match=models.MatchValue(value=chat_id)),
                    models.FieldCondition(key="source", match=models.MatchAny(any=document_ids)),
                ]
            ),
            limit=10,
            with_payload=True,
        ).points
