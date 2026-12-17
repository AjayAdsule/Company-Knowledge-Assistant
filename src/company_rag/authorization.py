"""Local leave-record permissions, independent of question text and LLM output."""

from pydantic import ValidationError

from company_rag.models.user import UserContext as UserContext


class AuthorizationError(PermissionError):
    """Access is denied; callers must stop before reading a record."""


def authorize_leave_read(user: UserContext | None, target_employee_id: str) -> None:
    """Allow own records or HR access; raise on every other case.

    Call before fetching any leave record. This helper does not fetch data,
    establish identity, call a model, or grant access to other record types.
    """
    if not isinstance(user, UserContext):
        raise AuthorizationError("A trusted user context is required.")
    try:
        user = UserContext.model_validate(user)
    except ValidationError:
        raise AuthorizationError("The user context is invalid.") from None

    if not isinstance(target_employee_id, str) or not target_employee_id.strip():
        raise AuthorizationError("A nonblank target employee ID is required.")
    target_employee_id = target_employee_id.strip()

    if user.role == "hr" or user.employee_id == target_employee_id:
        return

    raise AuthorizationError("You are not allowed to read this employee's leave records.")
