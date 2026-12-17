"""Read only the requested columns of matching fictional employee records."""

import csv
from pathlib import Path

EMPLOYEES_PATH = Path(__file__).resolve().parents[3] / "data" / "fixtures" / "employees.csv"


class EmployeeReadError(Exception):
    """The fixture is unavailable or unreadable."""


class MissingColumnsError(EmployeeReadError):
    """The requested fields are absent from the CSV header."""


def find_records(employee_id: str, fields: set[str]) -> list[dict[str, str | None]]:
    required = fields | {"employee_id"}
    try:
        with EMPLOYEES_PATH.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            if not required.issubset(reader.fieldnames or []):
                raise MissingColumnsError
            return [
                {field: row.get(field) for field in required}
                for row in reader
                if (row.get("employee_id") or "").strip() == employee_id
            ]
    except (OSError, UnicodeError, csv.Error):
        raise EmployeeReadError from None
