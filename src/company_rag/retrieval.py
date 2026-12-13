from qdrant_client import QdrantClient

from company_rag.embeddings import create_embeddings
from company_rag.scope_guardrails import GuardrailError, guard_question


def retrieve_chunks(question: str):
    question = guard_question(question)
    client = QdrantClient(url="http://localhost:6333")
    try:
        embedding = create_embeddings()
        query_vector = embedding.embed_query(question)

        result = client.query_points(
            collection_name="company_policies", query=query_vector, limit=3, with_payload=True
        )
        return result.points
    finally:
        client.close()


if __name__ == "__main__":
    question = "Which employee records can HR access?"
    try:
        chunk = retrieve_chunks(question)
    except GuardrailError as exc:
        raise SystemExit(str(exc)) from None

    for rank, point in enumerate(chunk, start=1):
        payload = point.payload or {}
        print(f"\nResult {rank} | Similarity: {point.score:.4f}")
        print(f"Source: {payload['source']}")
        print(f"Page: {payload['page'] + 1}")
        print(payload["text"])
