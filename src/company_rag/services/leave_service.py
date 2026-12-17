"""Resolve demo identities and authorize balance reads before accessing storage."""

from pydantic import ValidationError

from company_rag.core.authorization import authorize_leave_read
from company_rag.repositories import employee_repository
from company_rag.schemas.leave import LeaveBalance
from company_rag.schemas.user import UserContext


class DemoSessionError(ValueError):
    """No unambiguous, valid demo identity could be loaded."""


def load_demo_user(employee_id: str) -> UserContext:
    """Read the selected user's ID and role from the local fictional fixture."""
    if not isinstance(employee_id, str) or not employee_id.strip():
        raise DemoSessionError("Provide a nonblank employee ID string.")
    employee_id = employee_id.strip()

    try:
        matches = employee_repository.find_records(employee_id, {"role"})
    except employee_repository.MissingColumnsError:
        raise DemoSessionError("Employee fixtures require employee_id and role columns.") from None
    except employee_repository.EmployeeReadError:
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


class LeaveBalanceError(ValueError):
    """An authorized lookup could not produce an unambiguous valid balance."""


def get_leave_balance(user: UserContext | None, target_employee_id: str) -> LeaveBalance:
    """Authorize first, then read the same target's balance from the demo CSV."""
    authorize_leave_read(user, target_employee_id)
    target_employee_id = target_employee_id.strip()

    try:
        matches = employee_repository.find_records(
            target_employee_id, {"annual_remaining", "sick_remaining"}
        )
    except employee_repository.MissingColumnsError:
        raise LeaveBalanceError("Employee fixtures are missing required balance columns.") from None
    except employee_repository.EmployeeReadError:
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
