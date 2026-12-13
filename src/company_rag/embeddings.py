"""Convert one example question into a vector using a local embedding model."""

from langchain_huggingface import HuggingFaceEmbeddings

from company_rag.chunking import split_chunks
from company_rag.config import EmbeddingSettings
from company_rag.document_loader import load_pdf


def create_embeddings() -> HuggingFaceEmbeddings:
    settings = EmbeddingSettings()
    return HuggingFaceEmbeddings(
        model_name=settings.embedding_model,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


def main() -> list[list[float]]:
    embeddings = create_embeddings()
    documents = load_pdf("policies/security_policy.pdf")
    chunks = split_chunks(documents)
    texts = [chunk.page_content for chunk in chunks]
    vector = embeddings.embed_documents(texts)

    # print(f"chunks: {len(chunks)}")
    # print(f"Vector: {len(vector)}")
    # print(f"First vector dimensions: {len(vector[0])}")
    # print(f"First chunk metadata: {chunks[0].metadata}")
    return vector


if __name__ == "__main__":
    main()
