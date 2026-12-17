"""Compatibility entry point for ingestion.embeddings."""

from company_rag.ingestion.embeddings import create_embeddings as create_embeddings
from company_rag.ingestion.embeddings import main as main

if __name__ == "__main__":
    main()
