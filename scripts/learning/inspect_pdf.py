"""Inspect one local policy at the page, chunk or embedding stage without indexing."""

import argparse

from company_rag.ingestion import chunking, embeddings, pdf_loader
from company_rag.repositories.document_repository import resolve_policy


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["pages", "chunks", "vectors"])
    parser.add_argument("--document", default="policies/security_policy.pdf")
    args = parser.parse_args(argv)
    pages = pdf_loader.load_pdf(resolve_policy(args.document))
    print(f"Pages with text: {len(pages)}")
    if not pages or args.stage == "pages":
        return
    chunks = chunking.split_chunks(pages)
    print(f"Chunks: {len(chunks)}")
    if chunks and args.stage == "vectors":
        model = embeddings.create_embeddings()
        vectors = model.embed_documents([chunk.page_content for chunk in chunks])
        print(f"Vectors: {len(vectors)} | Dimensions: {len(vectors[0])}")


if __name__ == "__main__":
    main()
