"""Offline configuration and CLI contract checks; provider calls are replaced."""

import socket
from unittest.mock import Mock

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from company_rag import __version__, cli
from company_rag.core.config import Settings


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)

    def deny_network(*args, **kwargs):
        raise AssertionError("Unit tests must not use the network")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    monkeypatch.setattr(socket.socket, "connect_ex", deny_network)
    monkeypatch.setattr(socket, "create_connection", deny_network)


def configure(monkeypatch, provider):
    monkeypatch.setenv("AI_PROVIDER", provider)
    if provider == "gemini":
        monkeypatch.setenv("GOOGLE_API_KEY", "test-secret")
        monkeypatch.setenv("GEMINI_MODEL", "test-gemini-model")
    else:
        monkeypatch.setenv("DASHSCOPE_API_KEY", "test-secret")
        monkeypatch.setenv("QWEN_MODEL", "test-qwen-model")
        monkeypatch.setenv("QWEN_BASE_URL", "https://example.invalid/compatible-mode/v1")


def test_package_import():
    assert __version__ == "0.1.0"


def test_missing_configuration_is_actionable(capsys):
    assert cli.main(["smoke"]) == 2
    assert "GOOGLE_API_KEY, GEMINI_MODEL" in capsys.readouterr().err


@pytest.mark.parametrize("provider", ["gemini", "qwen"])
def test_smoke_uses_selected_provider(monkeypatch, capsys, provider):
    configure(monkeypatch, provider)
    model = Mock()
    model.invoke.return_value = AIMessage(content="OK")
    factory = Mock(return_value=model)
    monkeypatch.setattr(cli, "build_model", factory)
    assert cli.main(["smoke"]) == 0
    assert factory.call_args.args[0].ai_provider == provider
    model.invoke.assert_called_once_with("Reply with only the word OK.")
    output = capsys.readouterr().out
    assert f"from {provider} (configured model: test-{provider}-model)" in output


@pytest.mark.parametrize("provider", ["gemini", "qwen"])
def test_provider_constructor_arguments(monkeypatch, provider):
    configure(monkeypatch, provider)
    if provider == "gemini":
        import langchain_google_genai

        constructor = Mock()
        monkeypatch.setattr(langchain_google_genai, "ChatGoogleGenerativeAI", constructor)
    else:
        import langchain_openai

        constructor = Mock()
        monkeypatch.setattr(langchain_openai, "ChatOpenAI", constructor)
    settings = Settings()
    assert cli.build_model(settings) is constructor.return_value
    kwargs = constructor.call_args.kwargs
    assert kwargs["model"] == f"test-{provider}-model"
    assert kwargs["api_key"].get_secret_value() == "test-secret"
    assert kwargs["max_retries"] == 0
    assert kwargs["timeout"] == 30
    if provider == "gemini":
        assert kwargs["vertexai"] is False
    else:
        assert kwargs["base_url"] == settings.qwen_base_url
        assert kwargs["use_responses_api"] is False


def test_dotenv_and_environment_precedence(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text(
        "GOOGLE_API_KEY=test-secret\nGEMINI_MODEL=from-file\n", encoding="utf-8"
    )
    monkeypatch.setenv("GEMINI_MODEL", "from-environment")
    settings = Settings()
    assert settings.gemini_model == "from-environment"
    assert "test-secret" not in repr(settings)


def test_blank_model_has_no_default(monkeypatch):
    configure(monkeypatch, "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "  ")
    with pytest.raises(ValidationError, match="GEMINI_MODEL"):
        Settings()


def test_qwen_requires_explicit_endpoint(monkeypatch):
    configure(monkeypatch, "qwen")
    monkeypatch.delenv("QWEN_BASE_URL")
    with pytest.raises(ValidationError, match="QWEN_BASE_URL"):
        Settings()


def test_qwen_rejects_insecure_endpoint(monkeypatch):
    configure(monkeypatch, "qwen")
    monkeypatch.setenv("QWEN_BASE_URL", "http://example.invalid/v1")
    with pytest.raises(ValidationError, match="HTTPS"):
        Settings()


def test_provider_failure_does_not_print_credentials(monkeypatch, capsys):
    configure(monkeypatch, "gemini")
    model = Mock()
    model.invoke.side_effect = RuntimeError("test-secret")
    monkeypatch.setattr(cli, "build_model", Mock(return_value=model))
    assert cli.main(["smoke"]) == 1
    output = capsys.readouterr()
    assert "Smoke failed" in output.err
    assert "test-secret" not in output.err


def test_empty_response_fails(monkeypatch):
    configure(monkeypatch, "qwen")
    model = Mock()
    model.invoke.return_value = AIMessage(content="")
    monkeypatch.setattr(cli, "build_model", Mock(return_value=model))
    assert cli.main(["smoke"]) == 1


def test_disabled_gemini_uses_qwen_without_gemini_credentials(monkeypatch, capsys):
    configure(monkeypatch, "qwen")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_ENABLED", "false")
    model = Mock()
    model.invoke.return_value = AIMessage(content="OK")
    factory = Mock(return_value=model)
    monkeypatch.setattr(cli, "build_model", factory)

    assert cli.main(["smoke"]) == 0
    settings = factory.call_args.args[0]
    assert settings.ai_provider == "qwen"
    assert settings.google_api_key is None
    assert "from qwen (configured model: test-qwen-model)" in capsys.readouterr().out


def test_disabled_gemini_requires_qwen_configuration(monkeypatch, capsys):
    configure(monkeypatch, "gemini")
    monkeypatch.setenv("GEMINI_ENABLED", "false")
    factory = Mock()
    monkeypatch.setattr(cli, "build_model", factory)

    assert cli.main(["smoke"]) == 2
    factory.assert_not_called()
    assert "DASHSCOPE_API_KEY, QWEN_MODEL, QWEN_BASE_URL" in capsys.readouterr().err


def test_enabled_gemini_preserves_provider_selection(monkeypatch):
    configure(monkeypatch, "gemini")
    monkeypatch.setenv("GEMINI_ENABLED", "true")
    assert Settings().ai_provider == "gemini"


def test_enabled_gemini_allows_explicit_qwen(monkeypatch):
    configure(monkeypatch, "qwen")
    monkeypatch.setenv("GEMINI_ENABLED", "true")
    assert Settings().ai_provider == "qwen"


def test_invalid_gemini_enabled_rejected(monkeypatch):
    configure(monkeypatch, "gemini")
    monkeypatch.setenv("GEMINI_ENABLED", "invalid")
    with pytest.raises(ValidationError, match="valid boolean"):
        Settings()
