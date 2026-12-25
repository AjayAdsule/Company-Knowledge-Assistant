"""Company Knowledge Assistant command-line interface."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from company_rag.core.authorization import AuthorizationError
from company_rag.core.config import Settings
from company_rag.core.database import session_factory
from company_rag.core.logger import invoke_model
from company_rag.guardrails.input import validate_question
from company_rag.guardrails.output import CitationValidationError
from company_rag.guardrails.scope import GuardrailError
from company_rag.llm import prompts, tool_answer, tool_execution, tool_preview
from company_rag.llm.provider import build_model
from company_rag.repositories.document_repository import DocumentError, list_policy_ids
from company_rag.repositories.vector_repository import COLLECTION_NAME
from company_rag.services import (
    leave_service,
    policy_service,
    queue_service,
    retrieval_baseline_service,
    retrieval_service,
)
from company_rag.services.pdf_indexing_service import EmptyDocumentError, open_pdf_indexer


def smoke() -> int:
    try:
        settings = Settings()
    except ValidationError as exc:
        # Pydantic model-level errors can contain the entire input mapping: omit it.
        messages = "; ".join(error["msg"] for error in exc.errors(include_input=False))
        print(f"Configuration error: {messages}", file=sys.stderr)
        return 2

    try:
        response = invoke_model(
            build_model(settings),
            "Reply with only the word OK.",
            operation="smoke",
            trigger_source="cli",
            prompt_name="smoke_check",
        )
        if not response.content:
            print("Smoke failed: provider returned empty content.", file=sys.stderr)
            return 1
    except Exception:
        # Provider exception text can contain request details and credentials.
        print(
            "Smoke failed: check credentials, model access, endpoint, quota and connectivity.",
            file=sys.stderr,
        )
        return 1
    model_id = settings.gemini_model if settings.ai_provider == "gemini" else settings.qwen_model
    print(
        f"Smoke succeeded: received a response from {settings.ai_provider} "
        f"(configured model: {model_id})."
    )
    return 0


def index_policies(document_id: str | None = None) -> None:
    ids = list_policy_ids() if document_id is None else [document_id]
    if not ids:
        print("No PDFs found in data/policies")
        return
    with open_pdf_indexer() as service:
        first = True
        for source in ids:
            try:
                result = service.index_policy_pdf(source)
            except EmptyDocumentError:
                if document_id is not None:
                    raise
                print(f"Skipped: {source} (no text chunks)")
                continue
            if first:
                status = "Created" if service.policy_collection_created else "Already exists"
                print(f"{status}: {COLLECTION_NAME}")
                first = False
            print(
                f"Indexed: {result.document_id} | Pages: {result.text_page_count} "
                f"| Chunks: {result.chunk_count}"
            )
        if not first:
            print(f"Collection: {COLLECTION_NAME} | Total points: {service.count_policy_vectors()}")


def policy_command(command: str) -> None:
    if command == "retrieve":
        for rank, point in enumerate(
            retrieval_service.retrieve_chunks("Which employee records can HR access?"), start=1
        ):
            payload = point.payload or {}
            print(f"\nResult {rank} | Similarity: {point.score:.4f}")
            print(f"Source: {payload['source']}")
            print(f"Page: {payload['page'] + 1}")
            print(payload["text"])
        return

    question = validate_question(input("Ask a policy question: "))
    if command == "ask":
        print(policy_service.generate_answer(question).model_dump_json(indent=2))
        return

    chunks = retrieval_service.retrieve_chunks(question)
    messages = prompts.answer_prompt.invoke(
        {"question": question, "context": prompts.build_context(chunks)}
    )
    for message in messages.to_messages():
        print(f"\n{message.type.upper()}:\n{message.content}")


def leave_command(args: argparse.Namespace) -> None:
    user = leave_service.load_demo_user(args.demo_user)
    if args.command == "session":
        print("Local demo identity only; no login or record access performed.")
        print(user.model_dump_json(indent=2))
        return
    if args.command == "balance":
        target = args.target if args.target is not None else user.employee_id
        print(leave_service.get_leave_balance(user, target).model_dump_json(indent=2))
        return

    question = input("Ask about your remaining leave balance: ")
    if args.command == "tool-preview":
        calls = tool_preview.preview_leave_tool_call(question, user)
        print(json.dumps({"tool_calls": calls, "executed": False}, indent=2))
    elif args.command == "tool-execute":
        balance = tool_execution.run_leave_tool(question, user)
        result = balance.model_dump() if balance is not None else None
        print(json.dumps({"executed": balance is not None, "result": result}, indent=2))
    else:
        answer = tool_answer.answer_leave_question(question, user)
        if answer is None:
            print(
                "No balance tool was selected. Please ask about your own remaining leave balance."
            )
        elif args.json:
            print(answer.model_dump_json(indent=2))
        else:
            print(answer.answer)
            print(f"Source: {answer.source}")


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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("smoke", help="Make one live model connectivity check")
    commands.add_parser("queue-check", help="Verify Redis/BullMQ with a temporary diagnostic job")
    commands.add_parser("worker", help="Listen for uploaded PDF jobs and index them in Qdrant")
    index = commands.add_parser("index", help="Index one PDF or all local policies")
    index.add_argument("--document", help="Policy ID, e.g. policies/leave_policy.pdf")
    commands.add_parser("ask", help="Ask a policy question with checked citations")
    commands.add_parser("prompt", help="Inspect the prompt and retrieved evidence")
    commands.add_parser("retrieve", help="Inspect matches for the sample HR question")
    baseline = commands.add_parser("baseline", help="Record retrieval results for an uploaded chat")
    baseline.add_argument(
        "--chat-id", required=True, help="Chat ID whose uploaded files are searched"
    )
    baseline.add_argument("--questions-file", required=True, help="JSON array of labeled questions")
    compare = commands.add_parser(
        "compare-rewrite", help="Compare original vs. rewritten retrieval for an uploaded chat"
    )
    compare.add_argument(
        "--chat-id", required=True, help="Chat ID whose uploaded files are searched"
    )
    compare.add_argument("--questions-file", required=True, help="JSON array of labeled questions")
    compare_sb = commands.add_parser(
        "compare-step-back", help="Compare original vs. step-back retrieval for an uploaded chat"
    )
    compare_sb.add_argument(
        "--chat-id", required=True, help="Chat ID whose uploaded files are searched"
    )
    compare_sb.add_argument(
        "--questions-file", required=True, help="JSON array of labeled questions"
    )
    compare_sub = commands.add_parser(
        "compare-subquestions",
        help="Compare original vs. subquestions retrieval for an uploaded chat",
    )
    compare_sub.add_argument(
        "--chat-id", required=True, help="Chat ID whose uploaded files are searched"
    )
    compare_sub.add_argument(
        "--questions-file", required=True, help="JSON array of labeled questions"
    )
    compare_h = commands.add_parser(
        "compare-hyde",
        help="Compare original vs. HyDE retrieval for an uploaded chat",
    )
    compare_h.add_argument(
        "--chat-id", required=True, help="Chat ID whose uploaded files are searched"
    )
    compare_h.add_argument(
        "--questions-file", required=True, help="JSON array of labeled questions"
    )
    session = commands.add_parser("session", help="Inspect a fictional local identity")
    session.add_argument("demo_user", nargs="?", default="E002")
    demo = argparse.ArgumentParser(add_help=False)
    demo.add_argument("--demo-user", required=True, help="Local fixture identity, not login")
    balance = commands.add_parser("balance", parents=[demo], help="Read authorized CSV data")
    balance.add_argument("--target", help="Employee ID, defaults to the demo user")
    commands.add_parser("tool-preview", parents=[demo], help="Preview selection without execution")
    commands.add_parser("tool-execute", parents=[demo], help="Execute one checked tool call")
    leave = commands.add_parser("leave", parents=[demo], help="Ask about your remaining leave")
    leave.add_argument("--json", action="store_true", help="Print the checked structured answer")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "smoke":
        return smoke()
    try:
        if args.command == "queue-check":
            print(asyncio.run(queue_service.check_queue()))
        elif args.command == "worker":
            from company_rag.workers.indexing_worker import run_indexing_worker

            asyncio.run(run_indexing_worker())
        elif args.command == "index":
            index_policies(args.document)
        elif args.command == "baseline":
            return record_baseline(args.chat_id, args.questions_file)
        elif args.command == "compare-rewrite":
            return compare_rewrite(args.chat_id, args.questions_file)
        elif args.command == "compare-step-back":
            return compare_step_back(args.chat_id, args.questions_file)
        elif args.command == "compare-subquestions":
            return compare_subquestions(args.chat_id, args.questions_file)
        elif args.command == "compare-hyde":
            return compare_hyde(args.chat_id, args.questions_file)
        elif args.command in {"ask", "prompt", "retrieve"}:
            policy_command(args.command)
        else:
            leave_command(args)
    except ValidationError:
        print(
            "Invalid question, user context or settings. Check input and limits.", file=sys.stderr
        )
        return 2
    except DocumentError as exc:
        print(f"Indexing failed: {exc}", file=sys.stderr)
        return 1
    except (
        GuardrailError,
        CitationValidationError,
        policy_service.AnswerGenerationError,
        AuthorizationError,
        leave_service.DemoSessionError,
        leave_service.LeaveBalanceError,
        tool_preview.ToolPreviewError,
        tool_execution.ToolExecutionError,
        tool_answer.ToolAnswerError,
    ) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception:
        if args.command == "queue-check":
            message = "Queue check failed. Check local Redis and queue settings."
        elif args.command == "worker":
            message = "Indexing worker failed. Check Redis, Qdrant and embedding settings."
        elif args.command == "index":
            message = "Indexing failed. Check PDF access, embeddings and local Qdrant."
        elif args.command in {
            "ask",
            "prompt",
            "retrieve",
            "baseline",
            "compare-rewrite",
            "compare-step-back",
            "compare-subquestions",
            "compare-hyde",
        }:
            message = "Document retrieval failed. Check PostgreSQL, Qdrant and embedding settings."
        else:
            message = "Leave lookup failed. Check demo data and model settings."
        print(message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
