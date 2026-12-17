"""Index one local policy by ID or all policies when no ID is given."""

import argparse
import sys

from company_rag.repositories.document_repository import DocumentError, list_policy_ids
from company_rag.repositories.vector_repository import COLLECTION_NAME
from company_rag.services.ingestion_service import EmptyDocumentError, open_ingestion


def main(document_id: str | None = None) -> None:
    ids = list_policy_ids() if document_id is None else [document_id]
    if not ids:
        print("No PDFs found in data/policies")
        return
    with open_ingestion() as service:
        first = True
        for source in ids:
            try:
                result = service.ingest_document(source)
            except EmptyDocumentError:
                if document_id is not None:
                    raise
                print(f"Skipped: {source} (no text chunks)")
                continue
            if first:
                status = "Created" if service.collection_created else "Already exists"
                print(f"{status}: {COLLECTION_NAME}")
                first = False
            print(f"Indexed: {result.source} | Pages: {result.pages} | Chunks: {result.chunks}")
        if not first:
            print(f"Collection: {COLLECTION_NAME} | Total points: {service.count_points()}")


def cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--document", help="One policy ID, e.g. policies/leave_policy.pdf")
    args = parser.parse_args(argv)
    try:
        main(args.document)
    except DocumentError as exc:
        print(f"Indexing failed: {exc}", file=sys.stderr)
        return 1
    except Exception:
        print("Indexing failed. Check PDF access, embeddings and local Qdrant.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
