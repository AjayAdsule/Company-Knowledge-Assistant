"""Public command routing and safe failure behavior."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from company_rag import cli
from company_rag.services import retrieval_service


@pytest.mark.parametrize(
    "command",
    [
        "smoke",
        "adopt-index",
        "compare-rag",
        "index",
        "ask",
        "prompt",
        "retrieve",
        "session",
        "balance",
        "tool-preview",
        "tool-execute",
        "leave",
    ],
)
def test_command_help_is_available_without_credentials(command, capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exit_info:
        cli.main([command, "--help"])
    assert exit_info.value.code == 0
    assert command in capsys.readouterr().out


@pytest.mark.parametrize("command", ["balance", "tool-preview", "tool-execute", "leave"])
def test_private_commands_require_explicit_demo_user(command):
    with pytest.raises(SystemExit) as exit_info:
        cli.main([command])
    assert exit_info.value.code == 2


def test_retrieve_shows_one_based_page_and_source(monkeypatch, capsys):
    point = SimpleNamespace(
        score=0.875, payload={"source": "policies/test.pdf", "page": 0, "text": "Sample"}
    )
    retrieve = Mock(return_value=[point])
    monkeypatch.setattr(retrieval_service, "retrieve_chunks", retrieve)
    assert cli.main(["retrieve"]) == 0
    retrieve.assert_called_once_with("Which employee records can HR access?")
    assert "Source: policies/test.pdf\nPage: 1\nSample" in capsys.readouterr().out


def test_index_failure_hides_storage_details(monkeypatch, capsys):
    monkeypatch.setattr(cli, "index_policies", Mock(side_effect=OSError("private-path")))
    assert cli.main(["index"]) == 1
    captured = capsys.readouterr()
    assert "Indexing failed" in captured.err
    assert "private-path" not in captured.err + captured.out
