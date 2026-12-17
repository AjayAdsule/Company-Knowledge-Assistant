"""CLI and compatibility imports for structured policy answers."""

import sys

from pydantic import ValidationError

from company_rag.guardrails.output import CitationValidationError
from company_rag.guardrails.output import build_citation_allowlist as build_citation_allowlist
from company_rag.guardrails.output import validate_citations as validate_citations
from company_rag.guardrails.scope import GuardrailError
from company_rag.models.answers import Answer as Answer
from company_rag.models.answers import Citation as Citation
from company_rag.services.policy_service import INSUFFICIENT_CONTEXT as INSUFFICIENT_CONTEXT
from company_rag.services.policy_service import (
    AnswerGenerationError,
    generate_answer,
)


def main() -> int:
    """Print JSON only after schema and citation checks have completed."""
    try:
        question = input("Ask a policy question: ")
        answer = generate_answer(question)
    except ValidationError:
        print(
            "Invalid question or input settings. Check the question and length limit.",
            file=sys.stderr,
        )
        return 2
    except (GuardrailError, CitationValidationError, AnswerGenerationError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception:
        print(
            "Policy retrieval failed. Check the local Qdrant server and embedding configuration.",
            file=sys.stderr,
        )
        return 1
    print(answer.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
