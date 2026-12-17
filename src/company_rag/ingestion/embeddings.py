"""Construct local embeddings for document indexing and question retrieval."""

from langchain_huggingface import HuggingFaceEmbeddings

from company_rag.core.config import EmbeddingSettings


def create_embeddings() -> HuggingFaceEmbeddings:
    settings = EmbeddingSettings()
    return HuggingFaceEmbeddings(
        model_name=settings.embedding_model,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
