# PDF loading

> Extract readable PDF text into one LangChain Document per nonempty page.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

A model cannot search binary PDF bytes directly; we first need text and provenance.

## Source and responsibility

`src/company_rag/ingestion/pdf_loader.py: load_pdf(pdf_path)`

## Flow

```text
Path relative to data/ → pypdf.PdfReader → extract pages → skip blank text → Documents.
```

## Inputs, outputs and settings

Input: policies/security_policy.pdf. Output: page_content plus absolute source path and zero-based page index.

## Try it

```text
uv run python scripts/learning/inspect_pdf.py pages
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

The preview prints the number of pages containing text. No OCR is implemented. Empty/scanned pages yield no searchable text; unreadable PDFs raise errors.

## Progress

The learning script imports the shared loader. The API upload adapter is not implemented.
