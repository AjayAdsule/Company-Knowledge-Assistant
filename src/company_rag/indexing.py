from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from company_rag.chunking import split_chunks
from company_rag.document_loader import load_pdf
from company_rag.embeddings import create_embeddings

if __name__ == "__main__":
    client = QdrantClient(url="http://localhost:6333")
    collection_name = "company_policies"

    if not client.collection_exists(collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=384,
                distance=models.Distance.COSINE,
            ),
        )
        print(f"Created: {collection_name}")
    else:
        print(f"Already exit: {collection_name}")
    print(client.get_collections())

    source_id = "policies/security_policy.pdf"
    documents = load_pdf(source_id)
    chunks = split_chunks(documents)

    embeddings = create_embeddings()

    vectors = embeddings.embed_documents([chunk.page_content for chunk in chunks])

    points = []

    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        identify = f"{source_id}:{chunk.metadata['page']}:{index}:{chunk.page_content}"

        points.append(
            models.PointStruct(
                id=str(uuid5(NAMESPACE_URL, identify)),
                vector=vector,
                payload={
                    "text": chunk.page_content,
                    "source": source_id,
                    "page": chunk.metadata["page"],
                    "chunk_index": index,
                },
            )
        )
    client.upsert(collection_name=collection_name, points=points, wait=True)
    print(client.count(collection_name=collection_name, exact=True).count)

    client.close()
