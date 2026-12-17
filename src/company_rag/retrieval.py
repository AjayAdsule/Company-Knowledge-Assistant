"""CLI for inspecting the highest-ranking policy chunks."""

from company_rag.scope_guardrails import GuardrailError
from company_rag.services.retrieval_service import retrieve_chunks as retrieve_chunks

if __name__ == "__main__":
    question = "Which employee records can HR access?"
    try:
        chunk = retrieve_chunks(question)
    except GuardrailError as exc:
        raise SystemExit(str(exc)) from None

    for rank, point in enumerate(chunk, start=1):
        payload = point.payload or {}
        print(f"\nResult {rank} | Similarity: {point.score:.4f}")
        print(f"Source: {payload['source']}")
        print(f"Page: {payload['page'] + 1}")
        print(payload["text"])
