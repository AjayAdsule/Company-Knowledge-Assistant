"""Test demo identity lookup using temporary fictional CSV files."""

import pytest

from company_rag import cli
from company_rag.core.authorization import AuthorizationError, authorize_leave_read
from company_rag.repositories import employee_repository
from company_rag.services import leave_service


@pytest.fixture
def employee_file(monkeypatch, tmp_path):
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", tmp_path / "employees.csv")
    path = tmp_path / "employees.csv"
    path.write_text(
        "employee_id,role,name\ndemo-a,employee,Fictional A\ndemo-hr,hr,Fictional HR\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize(("employee_id", "role"), [("demo-a", "employee"), ("demo-hr", "hr")])
def test_role_comes_from_matching_record(employee_file, employee_id, role):
    user = leave_service.load_demo_user(employee_id)
    assert user.employee_id == employee_id
    assert user.role == role
    assert set(user.model_dump()) == {"employee_id", "role"}


def test_unknown_employee_is_rejected(employee_file):
    with pytest.raises(leave_service.DemoSessionError, match="not found"):
        leave_service.load_demo_user("missing")


@pytest.mark.parametrize("employee_id", [None, 1, "", "   "])
def test_invalid_id_is_rejected_before_file_access(monkeypatch, tmp_path, employee_id):
    monkeypatch.setattr(employee_repository, "EMPLOYEES_PATH", tmp_path / "employees.csv")
    with pytest.raises(leave_service.DemoSessionError, match="nonblank employee ID string"):
        leave_service.load_demo_user(employee_id)


def test_duplicate_identity_is_rejected_even_if_one_row_is_hr(employee_file):
    with employee_file.open("a", encoding="utf-8") as file:
        file.write("demo-a,hr,Duplicate\n")
    with pytest.raises(leave_service.DemoSessionError, match="duplicate"):
        leave_service.load_demo_user("demo-a")


@pytest.mark.parametrize("role", ["", "admin"])
def test_invalid_fixture_role_is_rejected(employee_file, role):
    employee_file.write_text(f"employee_id,role\ndemo-a,{role}\n", encoding="utf-8")
    with pytest.raises(leave_service.DemoSessionError, match="invalid ID or role"):
        leave_service.load_demo_user("demo-a")


def test_missing_required_column_is_rejected(employee_file):
    employee_file.write_text("employee_id,name\ndemo-a,Fictional\n", encoding="utf-8")
    with pytest.raises(leave_service.DemoSessionError, match="require employee_id and role"):
        leave_service.load_demo_user("demo-a")


def test_missing_fixture_file_is_rejected(employee_file):
    employee_file.unlink()
    with pytest.raises(leave_service.DemoSessionError, match="Unable to read"):
        leave_service.load_demo_user("demo-a")


def test_selected_employee_cannot_read_another_record(employee_file):
    user = leave_service.load_demo_user(" demo-a ")
    with pytest.raises(AuthorizationError):
        authorize_leave_read(user, "demo-other")
    hr = leave_service.load_demo_user("demo-hr")
    assert authorize_leave_read(hr, "demo-other") is None


def test_cli_outputs_only_identity_fields(employee_file, capsys):
    assert cli.main(["session", "demo-a"]) == 0
    output = capsys.readouterr()
    assert '"employee_id": "demo-a"' in output.out
    assert '"role": "employee"' in output.out
    assert "Fictional A" not in output.out
    assert output.err == ""


def test_cli_reports_unknown_id_without_identity(employee_file, capsys):
    assert cli.main(["session", "missing"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "not found" in output.err
