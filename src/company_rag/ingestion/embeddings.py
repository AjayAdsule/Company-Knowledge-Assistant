"""Reuse one local model per configuration and serialize inference within a process."""

from functools import lru_cache
from threading import Lock

from langchain_core.embeddings import Embeddings
from langchain_huggingface import HuggingFaceEmbeddings

from company_rag.core.config import EmbeddingSettings

_initialization_lock = Lock()


class LocalEmbeddings(Embeddings):
    """Protect shared model inference while allowing API and worker reuse."""

    def __init__(self, model_name: str):
        self.model = HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
        self._inference_lock = Lock()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        with self._inference_lock:
            return self.model.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        with self._inference_lock:
            return self.model.embed_query(text)


@lru_cache(maxsize=1)
def _cached_embeddings(model_name: str) -> LocalEmbeddings:
    return LocalEmbeddings(model_name)


def create_embeddings() -> Embeddings:
    """Load the configured CPU model once, including concurrent first requests."""
    settings = EmbeddingSettings()
    with _initialization_lock:
        return _cached_embeddings(settings.embedding_model)
