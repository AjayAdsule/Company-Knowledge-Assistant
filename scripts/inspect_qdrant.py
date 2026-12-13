"""Inspect one stored vector without changing any Qdrant collection."""

import math

from qdrant_client import QdrantClient


def main() -> None:
    collection = "company_policies"
    client = QdrantClient(url="http://localhost:6333", timeout=5)
    try:
        info = client.get_collection(collection)
        count = client.count(collection_name=collection, exact=True).count
        points, _ = client.scroll(
            collection_name=collection, limit=1, with_vectors=True, with_payload=True
        )
        if not points:
            raise ValueError(f"{collection} contains no points")

        point = points[0]
        vector = point.vector
        if not isinstance(vector, list) or not all(isinstance(value, float) for value in vector):
            raise ValueError("Expected an unnamed dense vector")

        payload = point.payload or {}
        print(f"Collection: {collection} | Points: {count}")
        print(f"Vector configuration: {info.config.params.vectors}")
        print(f"Point ID: {point.id}")
        print(f"Stored vector dimensions: {len(vector)}")
        print(f"All vector values finite: {all(math.isfinite(value) for value in vector)}")
        print(f"Vector norm: {math.sqrt(sum(value * value for value in vector)):.6f}")
        print(f"First five values: {vector[:5]}")
        print(f"Payload fields: {sorted(payload)}")
        print(f"Source: {payload.get('source')} | Page index: {payload.get('page')}")
        print(f"Chunk index: {payload.get('chunk_index')}")
        print(f"Stored text characters: {len(payload.get('text', ''))}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
