"""Offline API and service tests for Flow 3 chat memory (PostgreSQL STM + Mem0 LTM)."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from company_rag.controllers.dependencies import current_user
from company_rag.core.config import MemorySettings
from company_rag.core.database import get_db
from company_rag.main import create_app
from company_rag.repositories import message_repository
from company_rag.schemas.memory_schema import MemoryItem
from company_rag.schemas.retrieval import FusedChunk, FusedSearchResponse
from company_rag.services import policy_service
from company_rag.services.memory import context as memory_context_service
from company_rag.services.memory import ltm as memory_ltm_service
from company_rag.services.retrieval import chat_answer


def _fused_chunk(chunk_id: str, source: str, page: int, score: float = 0.78) -> FusedChunk:
    return FusedChunk(
        chunk_id=chunk_id,
        text=f"Policy evidence in {source} page {page}: max 5 unused leave days carry forward.",
        source=source,
        page=page,
        score=score,
        rrf_score=1 / 61,
        matched_strategies=["original"],
    )


def _setup_api_client(owner_id: str):
    app = create_app()
    user = SimpleNamespace(id=owner_id)
    db = Mock()
    app.dependency_overrides[current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    return app, db, TestClient(app)


def test_answer_api_with_memory_disabled_skips_stm_and_ltm(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    app, _db, client = _setup_api_client(owner_id)
    try:
        monkeypatch.setattr(
            chat_answer,
            "MemorySettings",
            lambda: MemorySettings(memory_enabled=False),
        )
        list_stm = Mock(side_effect=AssertionError("STM should not be called when disabled"))
        save_stm = Mock(side_effect=AssertionError("STM should not be saved when disabled"))
        search_ltm = Mock(side_effect=AssertionError("LTM should not be searched when disabled"))
        add_ltm = Mock(side_effect=AssertionError("LTM should not be written when disabled"))
        monkeypatch.setattr(memory_context_service, "list_recent_messages", list_stm)
        monkeypatch.setattr(memory_context_service, "save_message", save_stm)
        monkeypatch.setattr(memory_context_service, "search_memories", search_ltm)
        monkeypatch.setattr(memory_context_service, "add_memory", add_ltm)

        fused = FusedSearchResponse(
            chat_id=chat_id,
            rrf_k=60,
            chunks=[_fused_chunk("c1", "leave-policy.pdf", 2)],
        )
        monkeypatch.setattr(chat_answer, "retrieve_chat_documents_rrf", Mock(return_value=fused))

        model = Mock()
        model.with_structured_output.return_value = "structured-model"
        monkeypatch.setattr(policy_service, "Settings", Mock(return_value="settings"))
        monkeypatch.setattr(policy_service, "build_model", Mock(return_value=model))
        invoke = Mock(
            return_value={
                "answer": "Up to 5 unused leave days can carry forward.",
                "citations": [{"source": "leave-policy.pdf", "page": 2}],
            }
        )
        monkeypatch.setattr(policy_service, "invoke_model", invoke)

        response = client.post(
            f"/documents/{chat_id}/answer",
            json={"question": "Can unused leave carry forward?"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["answer"] == "Up to 5 unused leave days can carry forward."
        assert body["citations"] == [{"source": "leave-policy.pdf", "page": 2}]
        prompt_text = str(invoke.call_args.args[1])
        assert "Memory Context" not in prompt_text
        list_stm.assert_not_called()
        save_stm.assert_not_called()
        search_ltm.assert_not_called()
        add_ltm.assert_not_called()
    finally:
        app.dependency_overrides.clear()


def test_answer_api_multi_turn_with_memory_enabled(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    app, _db, client = _setup_api_client(owner_id)
    stored_stm: list[SimpleNamespace] = []
    stored_ltm_calls: list[dict] = []

    try:
        enabled_settings = MemorySettings(
            memory_enabled=True,
            memory_collection_name="user_memories",
            memory_history_window=10,
            memory_top_k=5,
        )
        monkeypatch.setattr(chat_answer, "MemorySettings", lambda: enabled_settings)

        def fake_save_message(_db, *, owner_id, chat_id, role, content):
            msg = SimpleNamespace(
                id=str(uuid4()),
                owner_id=owner_id,
                chat_id=chat_id,
                role=role,
                content=content,
                created_at=datetime.now(UTC) + timedelta(seconds=len(stored_stm)),
            )
            stored_stm.append(msg)
            return msg

        def fake_list_recent(_db, *, owner_id, chat_id, limit):
            matching = [m for m in stored_stm if m.owner_id == owner_id and m.chat_id == chat_id]
            return matching[-limit:]

        def fake_add_memory(messages, *, owner_id, chat_id=None, memory_settings=None, **_kwargs):
            stored_ltm_calls.append(
                {"messages": messages, "owner_id": owner_id, "chat_id": chat_id}
            )
            return [MemoryItem(id="mem-1", memory="User prefers concise bullet points.")]

        def fake_search_memories(query, *, owner_id, top_k=None, memory_settings=None, **_kwargs):
            if owner_id == owner_id and stored_ltm_calls:
                return [MemoryItem(id="mem-1", memory="User prefers concise bullet points.")]
            return []

        monkeypatch.setattr(memory_context_service, "save_message", fake_save_message)
        monkeypatch.setattr(memory_context_service, "list_recent_messages", fake_list_recent)
        monkeypatch.setattr(memory_context_service, "add_memory", fake_add_memory)
        monkeypatch.setattr(memory_context_service, "search_memories", fake_search_memories)

        fused = FusedSearchResponse(
            chat_id=chat_id,
            rrf_k=60,
            chunks=[_fused_chunk("c1", "leave-policy.pdf", 2)],
        )
        monkeypatch.setattr(chat_answer, "retrieve_chat_documents_rrf", Mock(return_value=fused))

        model = Mock()
        model.with_structured_output.return_value = "structured-model"
        monkeypatch.setattr(policy_service, "Settings", Mock(return_value="settings"))
        monkeypatch.setattr(policy_service, "build_model", Mock(return_value=model))
        invoke = Mock(
            side_effect=[
                {
                    "answer": "Up to 5 unused leave days can carry forward.",
                    "citations": [{"source": "leave-policy.pdf", "page": 2}],
                },
                {
                    "answer": "- Max carry-forward: 5 days.",
                    "citations": [{"source": "leave-policy.pdf", "page": 2}],
                },
            ]
        )
        monkeypatch.setattr(policy_service, "invoke_model", invoke)

        turn1 = client.post(
            f"/documents/{chat_id}/answer",
            json={"question": "Can unused leave carry forward?"},
        )
        assert turn1.status_code == 200
        assert len(stored_stm) == 2
        assert len(stored_ltm_calls) == 1
        assert stored_ltm_calls[0]["owner_id"] == owner_id
        assert stored_ltm_calls[0]["chat_id"] == chat_id

        turn2 = client.post(
            f"/documents/{chat_id}/answer",
            json={"question": "Summarize the maximum concisely."},
        )
        assert turn2.status_code == 200
        assert turn2.json()["citations"] == [{"source": "leave-policy.pdf", "page": 2}]
        assert len(stored_stm) == 4
        assert len(stored_ltm_calls) == 2

        turn2_prompt = str(invoke.call_args_list[1].args[1])
        assert "Memory Context (non-evidential):" in turn2_prompt
        assert "User prefers concise bullet points." in turn2_prompt
        assert "User: Can unused leave carry forward?" in turn2_prompt
        assert "Assistant: Up to 5 unused leave days can carry forward." in turn2_prompt
    finally:
        app.dependency_overrides.clear()


def test_answer_api_rejects_citation_from_memory(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    app, _db, client = _setup_api_client(owner_id)
    try:
        monkeypatch.setattr(
            chat_answer,
            "MemorySettings",
            lambda: MemorySettings(memory_enabled=True),
        )
        monkeypatch.setattr(
            memory_context_service,
            "list_recent_messages",
            Mock(return_value=[]),
        )
        monkeypatch.setattr(
            memory_context_service,
            "search_memories",
            Mock(return_value=[MemoryItem(id="mem-1", memory="User remembers 5 days.")]),
        )
        monkeypatch.setattr(memory_context_service, "save_message", Mock())
        monkeypatch.setattr(memory_context_service, "add_memory", Mock(return_value=[]))

        fused = FusedSearchResponse(
            chat_id=chat_id,
            rrf_k=60,
            chunks=[_fused_chunk("c1", "leave-policy.pdf", 2)],
        )
        monkeypatch.setattr(chat_answer, "retrieve_chat_documents_rrf", Mock(return_value=fused))

        model = Mock()
        model.with_structured_output.return_value = "structured-model"
        monkeypatch.setattr(policy_service, "Settings", Mock(return_value="settings"))
        monkeypatch.setattr(policy_service, "build_model", Mock(return_value=model))
        monkeypatch.setattr(
            policy_service,
            "invoke_model",
            Mock(
                return_value={
                    "answer": "Up to 5 days based on memory.",
                    "citations": [{"source": "user_memories", "page": 1}],
                }
            ),
        )

        response = client.post(
            f"/documents/{chat_id}/answer",
            json={"question": "How many days?"},
        )
        # validate_citations raises ValueError on unknown sources, mapped to HTTP 422.
        assert response.status_code == 422
        assert "user_memories" not in response.text
    finally:
        app.dependency_overrides.clear()


def test_answer_api_survives_stm_and_ltm_failures(monkeypatch):
    owner_id, chat_id = str(uuid4()), str(uuid4())
    app, db, client = _setup_api_client(owner_id)
    try:
        monkeypatch.setattr(
            chat_answer,
            "MemorySettings",
            lambda: MemorySettings(memory_enabled=True),
        )
        monkeypatch.setattr(
            memory_context_service,
            "list_recent_messages",
            Mock(side_effect=RuntimeError("db down")),
        )
        monkeypatch.setattr(
            memory_context_service,
            "search_memories",
            Mock(return_value=[]),
        )
        monkeypatch.setattr(
            memory_context_service,
            "save_message",
            Mock(side_effect=RuntimeError("db write down")),
        )
        monkeypatch.setattr(memory_context_service, "add_memory", Mock(return_value=[]))

        fused = FusedSearchResponse(
            chat_id=chat_id,
            rrf_k=60,
            chunks=[_fused_chunk("c1", "leave-policy.pdf", 2)],
        )
        monkeypatch.setattr(chat_answer, "retrieve_chat_documents_rrf", Mock(return_value=fused))

        model = Mock()
        model.with_structured_output.return_value = "structured-model"
        monkeypatch.setattr(policy_service, "Settings", Mock(return_value="settings"))
        monkeypatch.setattr(policy_service, "build_model", Mock(return_value=model))
        monkeypatch.setattr(
            policy_service,
            "invoke_model",
            Mock(
                return_value={
                    "answer": "Up to 5 days.",
                    "citations": [{"source": "leave-policy.pdf", "page": 2}],
                }
            ),
        )

        response = client.post(
            f"/documents/{chat_id}/answer",
            json={"question": "How many days?"},
        )
        assert response.status_code == 200
        assert response.json()["answer"] == "Up to 5 days."
        assert db.rollback.call_count >= 1
    finally:
        app.dependency_overrides.clear()


def test_ltm_search_uses_owner_filter_and_rejects_blank_owner():
    fake_client = Mock()
    fake_client.search.return_value = {
        "results": [{"id": "m1", "memory": "Prefers bullets.", "score": 0.8}]
    }

    items = memory_ltm_service.search_memories(
        "format preference",
        owner_id="user-1",
        top_k=3,
        memory_client=fake_client,
    )
    assert len(items) == 1
    assert items[0].memory == "Prefers bullets."
    fake_client.search.assert_called_once_with(
        query="format preference",
        top_k=3,
        filters={"user_id": "user-1"},
    )

    with pytest.raises(ValueError, match="owner_id"):
        memory_ltm_service.search_memories("q", owner_id="   ", memory_client=fake_client)


def test_save_message_rejects_unowned_chat(monkeypatch):
    monkeypatch.setattr(message_repository, "find_owned_chat", Mock(return_value=None))
    with pytest.raises(ValueError, match="Chat not found"):
        message_repository.save_message(
            Mock(),
            owner_id="user-2",
            chat_id="chat-of-user-1",
            role="user",
            content="hello",
        )
