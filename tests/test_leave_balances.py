"""Exercise authorized CSV reads with synthetic temporary data and no network."""

import json
from unittest.mock import Mock

import pytest

from company_rag import cli
from company_rag.core.authorization import AuthorizationError
from company_rag.repositories import employee_repository
from company_rag.schemas.user import UserContext
from company_rag.services import leave_service


@pytest.fixture
def employee_file(monkeypatch, tmp_path):
    path = tmp_path / "employees.csv"
    path.write_text(
        "employee_id,role,annual_remaining,sick_remaining,name,salary\n"
        "demo-a,employee,18,9,Fictional A,do-not-return\n"
        "demo-b,employee,12,6,Fictional B,do-not-return\n"
        "demo-hr,hr,20,10,Fictional HR,do-not-return\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", path)
    return path


@pytest.mark.parametrize(
    ("actor_id", "target_id", "annual", "sick"),
    [("demo-a", "demo-a", 18, 9), ("demo-hr", "demo-b", 12, 6)],
)
def test_allowed_reads_return_only_requested_balance(
    employee_file, actor_id, target_id, annual, sick
):
    user = leave_service.load_demo_user(actor_id)
    result = leave_service.get_leave_balance(user, target_id)
    assert result.model_dump() == {
        "employee_id": target_id,
        "annual_remaining": annual,
        "sick_remaining": sick,
        "source": "fixtures/employees.csv",
    }


@pytest.mark.parametrize(
    ("user", "target"),
    [
        (UserContext(employee_id="demo-a", role="employee"), "demo-b"),
        (UserContext(employee_id="demo-a", role="employee"), "unknown"),
        (None, "demo-a"),
        ({"employee_id": "demo-a", "role": "hr"}, "demo-b"),
        (UserContext(employee_id="demo-hr", role="hr"), ""),
    ],
)
def test_denied_reads_never_open_the_balance_file(monkeypatch, user, target):
    path = Mock()
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", path)
    with pytest.raises(AuthorizationError):
        leave_service.get_leave_balance(user, target)
    path.open.assert_not_called()


def test_authorized_id_and_read_id_have_same_normalization(employee_file):
    user = leave_service.load_demo_user("demo-a")
    result = leave_service.get_leave_balance(user, " demo-a ")
    assert result.employee_id == "demo-a"
    assert result.annual_remaining == 18


def test_hr_unknown_target_is_an_error_not_a_zero_balance(employee_file):
    user = leave_service.load_demo_user("demo-hr")
    with pytest.raises(leave_service.LeaveBalanceError, match="No leave balance"):
        leave_service.get_leave_balance(user, "unknown")


def test_duplicate_target_is_rejected(employee_file):
    with employee_file.open("a", encoding="utf-8") as file:
        file.write("demo-a,employee,99,99,Duplicate,do-not-return\n")
    user = UserContext(employee_id="demo-a", role="employee")
    with pytest.raises(leave_service.LeaveBalanceError, match="Duplicate"):
        leave_service.get_leave_balance(user, "demo-a")


@pytest.mark.parametrize("value", ["", "-1", "1.5", "private-invalid-value"])
def test_invalid_balance_is_rejected_without_exposing_values(employee_file, value):
    employee_file.write_text(
        f"employee_id,annual_remaining,sick_remaining\ndemo-a,{value},9\n", encoding="utf-8"
    )
    user = UserContext(employee_id="demo-a", role="employee")
    with pytest.raises(leave_service.LeaveBalanceError, match="remaining leave days are invalid"):
        leave_service.get_leave_balance(user, "demo-a")


def test_missing_columns_are_rejected(employee_file):
    employee_file.write_text("employee_id,name\ndemo-a,Fictional\n", encoding="utf-8")
    user = UserContext(employee_id="demo-a", role="employee")
    with pytest.raises(leave_service.LeaveBalanceError, match="missing required balance columns"):
        leave_service.get_leave_balance(user, "demo-a")


def test_unreadable_file_is_an_error(employee_file):
    employee_file.unlink()
    user = UserContext(employee_id="demo-a", role="employee")
    with pytest.raises(leave_service.LeaveBalanceError, match="Unable to read"):
        leave_service.get_leave_balance(user, "demo-a")


def test_cli_defaults_to_own_record(employee_file, capsys):
    assert cli.main(["balance", "--demo-user", "demo-a"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["employee_id"] == "demo-a"
    assert "do-not-return" not in output.out
    assert "Fictional" not in output.out
    assert output.err == ""


def test_cli_denial_returns_no_balance(employee_file, capsys):
    assert cli.main(["balance", "--demo-user", "demo-a", "--target", "demo-b"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "not allowed" in output.err


def test_cli_hr_can_read_selected_employee(employee_file, capsys):
    assert cli.main(["balance", "--demo-user", "demo-hr", "--target", "demo-b"]) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["employee_id"] == "demo-b"
    assert json.loads(output.out)["annual_remaining"] == 12
