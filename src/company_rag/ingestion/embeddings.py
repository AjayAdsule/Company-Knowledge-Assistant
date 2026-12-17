"""Construct local embeddings for document indexing and question retrieval."""

from langchain_huggingface import HuggingFaceEmbeddings

from company_rag.core.config import EmbeddingSettings
from company_rag.ingestion.chunking import split_chunks
from company_rag.ingestion.pdf_loader import load_pdf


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

    return vector
