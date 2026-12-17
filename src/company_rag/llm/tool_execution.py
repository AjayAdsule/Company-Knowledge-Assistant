"""Execute one checked own-balance request and return validated data directly."""

import argparse
import json
import sys

from langchain_core.tools import BaseTool
from pydantic import ValidationError

from company_rag.core.authorization import AuthorizationError
from company_rag.llm.tool_preview import ToolPreviewError, preview_leave_tool_call
from company_rag.llm.tools import create_leave_balance_tool
from company_rag.models.leave import LeaveBalance
from company_rag.models.tools import MyLeaveBalanceInput
from company_rag.models.user import UserContext
from company_rag.services.leave_service import DemoSessionError, LeaveBalanceError, load_demo_user


class ToolExecutionError(RuntimeError):
    """A tool failed or its output could not be safely returned."""


def run_leave_tool(question: str, user: UserContext) -> LeaveBalance | None:
    """Request selection once, execute at most once, and check the returned balance."""
    calls = preview_leave_tool_call(question, user)
    return execute_leave_tool_calls(calls, user)


def execute_leave_tool_calls(
    calls: list[dict], user: UserContext, *, balance_tool: BaseTool | None = None
) -> LeaveBalance | None:
    """Execute checked selection using an optional already-bound backend tool."""
    if not calls:
        return None

    # Dispatch only our known local tool, never a function selected through globals/eval.
    if balance_tool is None:
        balance_tool = create_leave_balance_tool(user)
    if len(calls) != 1 or calls[0].get("name") != balance_tool.name:
        raise ToolExecutionError("Only one own-balance tool request may be executed.")
    try:
        MyLeaveBalanceInput.model_validate(calls[0].get("args"))
    except ValidationError:
        raise ToolExecutionError("The own-balance tool accepts no supplied arguments.") from None

    try:
        result = balance_tool.invoke({})
    except (AuthorizationError, LeaveBalanceError):
        raise
    except Exception:
        raise ToolExecutionError("The own-balance tool failed; no balance was returned.") from None

    try:
        balance = LeaveBalance.model_validate(result)
    except ValidationError:
        raise ToolExecutionError("The tool returned an invalid leave balance.") from None
    if balance.employee_id != user.employee_id:
        raise ToolExecutionError("The tool returned a balance for a different employee.")
    return balance


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute a checked own-balance tool using demo ID")
    parser.add_argument("--demo-user", required=True, help="Local fixture identity; not login")
    args = parser.parse_args(argv)
    try:
        user = load_demo_user(args.demo_user)
        question = input("Ask about your remaining leave balance: ")
        balance = run_leave_tool(question, user)
    except ValidationError:
        print("Invalid question or demo user context.", file=sys.stderr)
        return 2
    except (
        DemoSessionError,
        AuthorizationError,
        LeaveBalanceError,
        ToolPreviewError,
        ToolExecutionError,
    ) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "executed": balance is not None,
                "result": balance.model_dump() if balance is not None else None,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
