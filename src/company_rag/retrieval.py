from qdrant_client import QdrantClient

from company_rag.embeddings import create_embeddings

if __name__ == "__main__":
    question = "who will access all employee leave records?"

    embedding = create_embeddings()
    query_vector = embedding.embed_query(question)

    client = QdrantClient(url="http://localhost:6333")

    result = client.query_points(
        collection_name="company_policies", query=query_vector, limit=3, with_payload=True
    )

    for rank, point in enumerate(result.points, start=1):
        payload = point.payload or {}
        print(f"\nResult {rank} | Similarity: {point.score:.4f}")
        print(f"Source: {payload['source']}")
        print(f"Page: {payload['page'] + 1}")
        print(payload["text"])

    client.close()
