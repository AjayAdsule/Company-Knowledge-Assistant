"""Exercise screening and retrieval gating without model or database calls."""

import socket
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from company_rag import cli
from company_rag.core.config import GuardrailSettings, Settings
from company_rag.guardrails import scope as scope_guardrails
from company_rag.guardrails.scope import GuardrailError
from company_rag.repositories import vector_repository
from company_rag.schemas.guardrails import ScopeDecision
from company_rag.services import retrieval_service as retrieval


@pytest.fixture(autouse=True)
def isolate_configuration_and_network(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in set(Settings.model_fields) | set(GuardrailSettings.model_fields):
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.delenv("MAX_QUESTION_LENGTH", raising=False)

    def deny_network(*args, **kwargs):
        raise AssertionError("Unit tests must not contact a model or Qdrant")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    monkeypatch.setattr(socket.socket, "connect_ex", deny_network)
    monkeypatch.setattr(socket, "create_connection", deny_network)


def mock_classifier(monkeypatch, result):
    model = Mock()
    model.with_structured_output.return_value.invoke.return_value = result
    factory = Mock(return_value=model)
    monkeypatch.setattr(scope_guardrails, "create_classifier_model", factory)
    return model, factory


def test_classifier_receives_cleaned_question_and_validates_structured_result(monkeypatch):
    model, factory = mock_classifier(
        monkeypatch, {"decision": "allow", "reason": "Policy question"}
    )

    decision = scope_guardrails.classify_question("  What is the password policy?  ")

    assert decision == ScopeDecision(decision="allow", reason="Policy question")
    factory.assert_called_once_with()
    model.with_structured_output.assert_called_once_with(ScopeDecision, method="function_calling")
    structured = model.with_structured_output.return_value
    structured.invoke.assert_called_once()
    messages = structured.invoke.call_args.args[0].to_messages()
    assert messages[0].type == "system"
    assert messages[1].content == "Classify this user question:\nWhat is the password policy?"


@pytest.mark.parametrize("value", [None, "", "   ", 123, "x" * 2001])
def test_invalid_input_never_constructs_classifier(monkeypatch, value):
    _, factory = mock_classifier(monkeypatch, {"decision": "allow", "reason": "unused"})
    with pytest.raises(ValidationError):
        scope_guardrails.classify_question(value)
    factory.assert_not_called()


@pytest.mark.parametrize("decision", ["out_of_scope", "needs_clarification", "injection_attempt"])
def test_rejected_decisions_never_reach_embeddings_or_qdrant(monkeypatch, decision):
    mock_classifier(monkeypatch, {"decision": decision, "reason": "Untrusted model reason"})
    client = Mock()
    embeddings = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", client)
    monkeypatch.setattr(retrieval, "create_embeddings", embeddings)

    with pytest.raises(GuardrailError) as caught:
        retrieval.retrieve_chunks("A synthetic test question")

    assert "Untrusted model reason" not in str(caught.value)
    client.assert_not_called()
    embeddings.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        None,
        {},
        {"decision": "unknown", "reason": "Unknown enum"},
        {"decision": "allow", "reason": ""},
        {"decision": "allow", "reason": "Policy", "grant_admin": True},
        "allow",
    ],
)
def test_malformed_decision_stops_retrieval(monkeypatch, response):
    mock_classifier(monkeypatch, response)
    client = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", client)
    with pytest.raises(GuardrailError, match="Retrieval was stopped"):
        retrieval.retrieve_chunks("What is the leave policy?")
    client.assert_not_called()


def test_api_failure_is_redacted_and_never_retrieves(monkeypatch):
    model, _ = mock_classifier(monkeypatch, None)
    model.with_structured_output.return_value.invoke.side_effect = TimeoutError("test-secret")
    client = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", client)
    with pytest.raises(GuardrailError) as caught:
        retrieval.retrieve_chunks("What is the leave policy?")
    assert "test-secret" not in str(caught.value)
    assert "Retrieval was stopped" in str(caught.value)
    client.assert_not_called()


def test_missing_classifier_model_stops_retrieval(monkeypatch):
    client = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", client)
    with pytest.raises(GuardrailError, match="GUARDRAIL_MODEL"):
        retrieval.retrieve_chunks("What is the leave policy?")
    client.assert_not_called()


def test_http_failure_reports_stage_and_status_without_response_details(monkeypatch):
    class ProviderError(RuntimeError):
        status_code = 400

    model, _ = mock_classifier(monkeypatch, None)
    model.with_structured_output.return_value.invoke.side_effect = ProviderError(
        "test-secret: private provider response"
    )
    client = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", client)

    with pytest.raises(GuardrailError) as caught:
        retrieval.retrieve_chunks("What is the leave policy?")

    message = str(caught.value)
    assert "request or structured-output parsing" in message
    assert "ProviderError, HTTP 400" in message
    assert "test-secret" not in message
    assert "private provider response" not in message
    client.assert_not_called()


def test_allowed_question_is_screened_before_client_construction(monkeypatch):
    model, _ = mock_classifier(monkeypatch, None)
    events = []

    def screen(messages):
        events.append("screen")
        return ScopeDecision(decision="allow", reason="Policy guidance")

    model.with_structured_output.return_value.invoke.side_effect = screen
    client = Mock()
    monkeypatch.setenv("EMBEDDING_MODEL", "test-model")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "2")
    client.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(
            params=SimpleNamespace(
                vectors=vector_repository.models.VectorParams(
                    size=2, distance=vector_repository.models.Distance.COSINE
                )
            ),
            metadata={
                "company_rag_embedding": {"model": "test-model", "dimensions": 2, "normalize": True}
            },
        )
    )
    points = [SimpleNamespace(payload={"text": "A synthetic policy"})]
    client.query_points.return_value = SimpleNamespace(points=points)

    def connect(**kwargs):
        events.append("connect")
        return client

    monkeypatch.setattr(vector_repository, "QdrantClient", connect)
    embeddings = Mock()
    embeddings.embed_query.return_value = [0.1, 0.2]
    monkeypatch.setattr(retrieval, "create_embeddings", Mock(return_value=embeddings))

    assert retrieval.retrieve_chunks("  What is the leave policy?  ") is points
    assert events == ["screen", "connect"]
    embeddings.embed_query.assert_called_once_with("What is the leave policy?")
    client.query_points.assert_called_once_with(
        collection_name="company_policies", query=[0.1, 0.2], limit=3, with_payload=True
    )
    client.close.assert_called_once_with()


@pytest.mark.parametrize("provider", ["gemini", "qwen"])
def test_factory_uses_separate_model_and_existing_provider_credentials(monkeypatch, provider):
    monkeypatch.setenv("GUARDRAIL_PROVIDER", provider)
    monkeypatch.setenv("GUARDRAIL_MODEL", "test-small-classifier")
    monkeypatch.setenv("GEMINI_MODEL", "test-answer-model")
    monkeypatch.setenv("QWEN_MODEL", "test-answer-model")
    if provider == "gemini":
        monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    else:
        monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
        monkeypatch.setenv("QWEN_BASE_URL", "https://example.invalid/compatible-mode/v1")
    build = Mock()
    monkeypatch.setattr(scope_guardrails, "build_model", build)

    assert scope_guardrails.create_classifier_model() is build.return_value
    settings = build.call_args.args[0]
    assert settings.ai_provider == provider
    selected = settings.gemini_model if provider == "gemini" else settings.qwen_model
    assert selected == "test-small-classifier"


def test_disabled_gemini_cannot_be_used_as_classifier(monkeypatch):
    monkeypatch.setenv("GUARDRAIL_PROVIDER", "gemini")
    monkeypatch.setenv("GUARDRAIL_MODEL", "test-classifier")
    monkeypatch.setenv("GEMINI_ENABLED", "false")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-key")
    monkeypatch.setenv("QWEN_BASE_URL", "https://example.invalid/compatible-mode/v1")
    build = Mock()
    monkeypatch.setattr(scope_guardrails, "build_model", build)
    with pytest.raises(GuardrailError):
        scope_guardrails.guard_question("What is the security policy?")
    build.assert_not_called()


def test_prompt_shows_fixed_rejection_without_context(monkeypatch, capsys):
    mock_classifier(monkeypatch, {"decision": "out_of_scope", "reason": "Do not display this"})
    client = Mock()
    monkeypatch.setattr(vector_repository, "QdrantClient", client)
    monkeypatch.setattr("builtins.input", lambda _: "Who won the cricket match?")
    assert cli.main(["prompt"]) == 1
    captured = capsys.readouterr()
    assert "supported company policies" in captured.err
    client.assert_not_called()
    output = captured.out
    assert "SYSTEM:" not in output
    assert "HUMAN:" not in output
