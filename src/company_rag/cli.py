"""One explicit, opt-in model connectivity check; no RAG pipeline."""

import argparse
import sys

from pydantic import ValidationError

from company_rag.core.config import Settings
from company_rag.core.logger import invoke_model
from company_rag.integrations.llm import build_model


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Company RAG — Phase 00")
    parser.add_argument("command", choices=["smoke"], help="Make one live model connectivity check")
    parser.parse_args(argv)
    try:
        settings = Settings()
    except ValidationError as exc:
        # Pydantic model-level errors can contain the entire input mapping: omit it.
        messages = "; ".join(error["msg"] for error in exc.errors(include_input=False))
        print(f"Configuration error: {messages}", file=sys.stderr)
        return 2

    try:
        response = invoke_model(
            build_model(settings), "Reply with only the word OK.", operation="smoke"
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


if __name__ == "__main__":
    raise SystemExit(main())
