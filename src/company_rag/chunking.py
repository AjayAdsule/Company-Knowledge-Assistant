"""Compatibility entry point for ingestion.chunking."""

from company_rag.ingestion.chunking import split_chunks as split_chunks

if __name__ == "__main__":
    from company_rag.ingestion.pdf_loader import load_pdf

    split_chunks(load_pdf("policies/security_policy.pdf"))
