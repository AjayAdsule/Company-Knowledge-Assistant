"""Compatibility entry point for ingestion.pdf_loader."""

from company_rag.ingestion.pdf_loader import load_pdf as load_pdf

if __name__ == "__main__":
    load_pdf("policies/security_policy.pdf")
