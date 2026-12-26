import sys
from pathlib import Path

from company_rag.core.database import session_factory
from company_rag.services import retrieval_baseline_service


def record_baseline(chat_id: str, questions_file: str) -> int:
    """Print a JSON baseline for an uploaded-document chat and question set."""
    try:
        questions = retrieval_baseline_service.load_baseline_questions(Path(questions_file))
        with session_factory()() as db:
            baseline = retrieval_baseline_service.record_chat_retrieval_baseline(
                db, chat_id, questions
            )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(baseline.model_dump_json(indent=2))
    return 0


def compare_rewrite(chat_id: str, questions_file: str) -> int:
    """Print a JSON comparison of original vs. rewritten retrieval for one chat."""
    try:
        questions = retrieval_baseline_service.load_baseline_questions(Path(questions_file))
        with session_factory()() as db:
            comparison = retrieval_baseline_service.compare_chat_query_rewrite(
                db, chat_id, questions
            )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(comparison.model_dump_json(indent=2))
    return 0


def compare_step_back(chat_id: str, questions_file: str) -> int:
    """Print a JSON comparison of original vs. step-back retrieval for one chat."""
    try:
        questions = retrieval_baseline_service.load_baseline_questions(Path(questions_file))
        with session_factory()() as db:
            comparison = retrieval_baseline_service.compare_chat_step_back(db, chat_id, questions)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(comparison.model_dump_json(indent=2))
    return 0


def compare_subquestions(chat_id: str, questions_file: str) -> int:
    """Print a JSON comparison of original vs. subquestions retrieval for one chat."""
    try:
        questions = retrieval_baseline_service.load_baseline_questions(Path(questions_file))
        with session_factory()() as db:
            comparison = retrieval_baseline_service.compare_chat_subquestions(
                db, chat_id, questions
            )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(comparison.model_dump_json(indent=2))
    return 0


def compare_hyde(chat_id: str, questions_file: str) -> int:
    """Print a JSON comparison of original vs. HyDE retrieval for one chat."""
    try:
        questions = retrieval_baseline_service.load_baseline_questions(Path(questions_file))
        with session_factory()() as db:
            comparison = retrieval_baseline_service.compare_chat_hyde(db, chat_id, questions)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(comparison.model_dump_json(indent=2))
    return 0


def compare_rag(chat_id: str, questions_file: str, expected_sources_file: str) -> int:
    """Print aggregate comparison metrics, keeping answers and chunk text out of the report."""
    import json

    from pydantic import TypeAdapter

    from company_rag.services.retrieval.evaluation import compare_retrieval

    try:
        questions = retrieval_baseline_service.load_baseline_questions(Path(questions_file))
        expected = TypeAdapter(dict[str, list[str]]).validate_json(
            Path(expected_sources_file).read_text()
        )
        with session_factory()() as db:
            result = compare_retrieval(db, chat_id, questions, expected)
    except (OSError, ValueError):
        print(
            "Evaluation failed. Check chat, expected source IDs, question files "
            "and index configuration.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result.model_dump(), indent=2))
    return 0
