"""Select a fictional local demo user; this is not login or authentication."""

import argparse
import csv
import sys
from pathlib import Path

from pydantic import ValidationError

from company_rag.authorization import UserContext

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = PROJECT_ROOT / "data" / "fixtures"


class DemoSessionError(ValueError):
    """No unambiguous, valid demo identity could be loaded."""


def load_demo_user(employee_id: str) -> UserContext:
    """Read the selected user's ID and role from the local fictional fixture."""
    if not isinstance(employee_id, str) or not employee_id.strip():
        raise DemoSessionError("Provide a nonblank employee ID string.")
    employee_id = employee_id.strip()
    path = FIXTURES_DIR / "employees.csv"

    try:
        with path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if not {"employee_id", "role"}.issubset(reader.fieldnames or []):
                raise DemoSessionError("Employee fixtures require employee_id and role columns.")
            matches = [
                row for row in reader if (row.get("employee_id") or "").strip() == employee_id
            ]
    except (OSError, UnicodeError, csv.Error):
        raise DemoSessionError("Unable to read local data/fixtures/employees.csv.") from None

    if not matches:
        raise DemoSessionError("Employee ID was not found in the local demo fixtures.")
    if len(matches) != 1:
        raise DemoSessionError("Employee ID has duplicate records; demo session was not created.")

    row = matches[0]
    try:
        return UserContext(employee_id=row["employee_id"], role=row["role"])
    except ValidationError:
        raise DemoSessionError("The matched employee record has an invalid ID or role.") from None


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
