"""Index every policy PDF into the project's existing Qdrant collection."""

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from company_rag.chunking import split_chunks
from company_rag.document_loader import load_pdf
from company_rag.embeddings import create_embeddings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
POLICIES_DIR = PROJECT_ROOT / "data" / "policies"
COLLECTION_NAME = "company_policies"


def main() -> None:
    pdf_paths = sorted(POLICIES_DIR.glob("*.pdf"))
    if not pdf_paths:
        print(f"No PDFs found in {POLICIES_DIR}")
        return

    embeddings = create_embeddings()
    client = QdrantClient(url="http://localhost:6333")
    try:
        if not client.collection_exists(COLLECTION_NAME):
            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
            )
            print(f"Created: {COLLECTION_NAME}")
        else:
            print(f"Already exists: {COLLECTION_NAME}")

        for pdf_path in pdf_paths:
            # load_pdf resolves paths relative to the project's data directory.
            source_id = pdf_path.relative_to(PROJECT_ROOT / "data").as_posix()
            documents = load_pdf(source_id)
            chunks = split_chunks(documents)
            if not chunks:
                print(f"Skipped: {source_id} (no text chunks)")
                continue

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

            client.upsert(collection_name=COLLECTION_NAME, points=points, wait=True)
            print(f"Indexed: {source_id} | Pages: {len(documents)} | Chunks: {len(points)}")

        count = client.count(collection_name=COLLECTION_NAME, exact=True).count
        print(f"Collection: {COLLECTION_NAME} | Total points: {count}")
    finally:
        client.close()


if __name__ == "__main__":
    main()
