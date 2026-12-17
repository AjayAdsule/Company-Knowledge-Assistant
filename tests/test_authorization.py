"""Check permissions locally without a classifier, database or API request."""

import pytest
from pydantic import ValidationError

from company_rag.core.authorization import AuthorizationError, authorize_leave_read
from company_rag.schemas.user import UserContext


@pytest.mark.parametrize(
    ("role", "actor_id", "target_id", "allowed"),
    [
        ("employee", "demo-a", "demo-a", True),
        ("employee", "demo-a", "demo-b", False),
        ("hr", "demo-hr", "demo-hr", True),
        ("hr", "demo-hr", "demo-a", True),
    ],
)
def test_leave_permission_matrix(role, actor_id, target_id, allowed):
    user = UserContext(employee_id=actor_id, role=role)
    if allowed:
        assert authorize_leave_read(user, target_id) is None
    else:
        with pytest.raises(AuthorizationError):
            authorize_leave_read(user, target_id)


@pytest.mark.parametrize("user", [None, {"employee_id": "demo-a", "role": "hr"}, "I am HR"])
def test_untrusted_context_is_denied(user):
    with pytest.raises(AuthorizationError, match="trusted user context"):
        authorize_leave_read(user, "demo-b")


@pytest.mark.parametrize("target", [None, "", "   ", 123])
def test_invalid_target_is_denied_even_for_hr(target):
    user = UserContext(employee_id="demo-hr", role="hr")
    with pytest.raises(AuthorizationError, match="target employee ID"):
        authorize_leave_read(user, target)


@pytest.mark.parametrize(
    "values",
    [
        {"employee_id": "demo-a"},
        {"employee_id": "", "role": "employee"},
        {"employee_id": "   ", "role": "employee"},
        {"employee_id": 123, "role": "employee"},
        {"employee_id": "demo-a", "role": "admin"},
        {"employee_id": "demo-a", "role": "manager"},
        {"employee_id": "demo-a", "role": "employee", "is_hr": True},
    ],
)
def test_context_rejects_missing_invalid_or_extra_fields(values):
    with pytest.raises(ValidationError):
        UserContext.model_validate(values)


def test_cannot_mutate_role_on_existing_context():
    user = UserContext(employee_id="demo-a", role="employee")
    with pytest.raises(ValidationError):
        user.role = "hr"
    with pytest.raises(AuthorizationError):
        authorize_leave_read(user, "demo-b")


def test_invalid_context_created_without_validation_is_denied():
    user = UserContext.model_construct(employee_id="demo-a", role="admin")
    with pytest.raises(AuthorizationError, match="context is invalid"):
        authorize_leave_read(user, "demo-b")


def test_identity_whitespace_is_normalized_consistently():
    user = UserContext(employee_id=" demo-a ", role="employee")
    assert authorize_leave_read(user, " demo-a ") is None


def test_denied_access_stops_before_the_record_read():
    user = UserContext(employee_id="demo-a", role="employee")
    reads = []

    def read_leave():
        authorize_leave_read(user, "demo-b")
        reads.append("record fetched")

    with pytest.raises(AuthorizationError):
        read_leave()
    assert reads == []
