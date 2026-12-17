"""Read fictional leave balances only after an independent permission check."""

import argparse
import sys

from pydantic import ValidationError

from company_rag.core.authorization import AuthorizationError
from company_rag.models.leave import LeaveBalance as LeaveBalance
from company_rag.services.leave_service import (
    DemoSessionError,
    LeaveBalanceError,
    get_leave_balance,
    load_demo_user,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read a fictional balance using a demo identity")
    parser.add_argument("--demo-user", required=True, help="Local fixture identity; not login")
    parser.add_argument(
        "--target", help="Employee whose balance to read; defaults to the demo user"
    )
    args = parser.parse_args(argv)
    try:
        user = load_demo_user(args.demo_user)
        target = args.target if args.target is not None else user.employee_id
        balance = get_leave_balance(user, target)
    except (DemoSessionError, AuthorizationError, LeaveBalanceError, ValidationError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(balance.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
