"""Read fictional leave balances only after an independent permission check."""

import argparse
import csv
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from company_rag.authorization import AuthorizationError, UserContext, authorize_leave_read
from company_rag.session import DemoSessionError, load_demo_user

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EMPLOYEES_PATH = PROJECT_ROOT / "data" / "fixtures" / "employees.csv"


class LeaveBalance(BaseModel):
    """Only the requested employee's remaining days and their source."""

    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    employee_id: str = Field(min_length=1)
    annual_remaining: int = Field(ge=0)
    sick_remaining: int = Field(ge=0)
    source: Literal["fixtures/employees.csv"] = "fixtures/employees.csv"


class LeaveBalanceError(ValueError):
    """An authorized lookup could not produce an unambiguous valid balance."""


def get_leave_balance(user: UserContext | None, target_employee_id: str) -> LeaveBalance:
    """Authorize first, then read the same target's balance from the demo CSV."""
    authorize_leave_read(user, target_employee_id)
    target_employee_id = target_employee_id.strip()

    try:
        with EMPLOYEES_PATH.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            required = {"employee_id", "annual_remaining", "sick_remaining"}
            if not required.issubset(reader.fieldnames or []):
                raise LeaveBalanceError("Employee fixtures are missing required balance columns.")
            matches = [
                row
                for row in reader
                if (row.get("employee_id") or "").strip() == target_employee_id
            ]
    except (OSError, UnicodeError, csv.Error):
        raise LeaveBalanceError("Unable to read the local employee fixtures.") from None

    if not matches:
        raise LeaveBalanceError("No leave balance was found for the authorized employee ID.")
    if len(matches) != 1:
        raise LeaveBalanceError("Duplicate employee records prevent a reliable balance lookup.")

    row = matches[0]
    try:
        # CSV values are strings: convert only the two allowed balance fields.
        return LeaveBalance(
            employee_id=target_employee_id,
            annual_remaining=int(row["annual_remaining"]),
            sick_remaining=int(row["sick_remaining"]),
        )
    except (TypeError, ValueError):
        raise LeaveBalanceError("The employee's remaining leave days are invalid.") from None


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
