"""Select a fictional local demo user; this is not login or authentication."""

import argparse
import sys

from company_rag.models.user import UserContext as UserContext
from company_rag.services.leave_service import DemoSessionError, load_demo_user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Select a local demo user; not authentication")
    parser.add_argument(
        "employee_id", nargs="?", default="E002", help="Fictional demo ID (default: E002)"
    )
    args = parser.parse_args(argv)
    try:
        user = load_demo_user(args.employee_id)
    except DemoSessionError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("Local demo identity only; no login or record access performed.")
    print(user.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
