"""Offline tests for persistent SQLite conversation history, isolation, and context memory."""

import asyncio
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import app
from backend.app.schemas.ask_ai import AskAIResponseData, AskSource
from backend.app.services import conversation_memory_service as mem
from backend.app.services import conversation_store as store
from backend.app.services.ask_ai_service import _build_general_agri_prompts

client = TestClient(app)


def _temp_cfg(tmp_dir: str) -> Settings:
    return Settings(
        CONVERSATION_DB_PATH=Path(tmp_dir) / "test_conv.sqlite3",
        CONVERSATION_RECENT_WINDOW=4,
    )


def _fake_answer(query: str, language: str = "en", text: str = "Check soil moisture and inspect leaves.") -> AskAIResponseData:
    return AskAIResponseData(
        status="answered",
        language=language,
        question=query,
        category="Plant Care",
        direct_answer=text,
        key_points=["Keep leaves dry.", "Ensure spacing."],
        practical_recommendation="Consult local AEO if spots spread.",
        sources=[AskSource(title="AI General Guidance (gemini)", source_type="ai_general")],
        safety_note="General guidance only.",
        provider_used="gemini",
        model_used="gemini-3.5-flash-lite",
        message="Answer generated successfully.",
    )


def test_crud_persistence_search_and_isolation_across_sessions() -> None:
    with tempfile.TemporaryDirectory() as td:
        cfg = _temp_cfg(td)
        alice = "guest_alice_session_0001"
        bob = "guest_bob_session_0002"

        c1 = store.create_conversation(owner_id=alice, language="en", cfg=cfg)
        c2 = store.create_conversation(owner_id=bob, language="te", cfg=cfg)

        # Save exchange in Alice's conversation -> auto-generates title from first question!
        saved = store.save_exchange(
            conversation_id=c1.conversation_id,
            owner_id=alice,
            user_query="My tomato leaves are turning yellow.",
            language="en",
            response=_fake_answer("My tomato leaves are turning yellow.", "en"),
            cfg=cfg,
        )
        assert saved is not None
        summary, u_msg, a_msg = saved
        assert summary.message_count == 2
        assert "tomato leaves" in summary.conversation_title.lower()
        assert u_msg.role == "user" and a_msg.role == "assistant"

        # Separate second conversation for Alice does not mix messages!
        c3 = store.create_conversation(owner_id=alice, language="hi", cfg=cfg)
        store.save_exchange(
            conversation_id=c3.conversation_id,
            owner_id=alice,
            user_query="टमाटर के मंडी भाव कैसे देखें?",
            language="hi",
            response=_fake_answer("टमाटर के मंडी भाव कैसे देखें?", "hi", "मंडी भाव पेज खोलें।"),
            cfg=cfg,
        )

        # Isolation: Bob CANNOT read, append to, or delete Alice's conversation!
        assert store.get_conversation_detail(conversation_id=c1.conversation_id, owner_id=bob, cfg=cfg) is None
        assert store.delete_conversation(conversation_id=c1.conversation_id, owner_id=bob, cfg=cfg) is False
        assert store.save_exchange(
            conversation_id=c1.conversation_id,
            owner_id=bob,
            user_query="intrusion",
            language="en",
            response=_fake_answer("intrusion"),
            cfg=cfg,
        ) is None

        # Search filter works
        found = store.list_conversations(owner_id=alice, search="yellow", cfg=cfg)
        assert len(found) == 1 and found[0].conversation_id == c1.conversation_id

        # Simulate backend restart: clear initialized cache, re-open SQLite file -> data persists!
        store._INITIALIZED_PATHS.clear()
        detail = store.get_conversation_detail(conversation_id=c1.conversation_id, owner_id=alice, cfg=cfg)
        assert detail is not None and len(detail.messages) == 2
        assert detail.messages[0].message_content == "My tomato leaves are turning yellow."

        # Clearing Alice deletes only Alice's conversations, keeping Bob's untouched!
        cleared = store.clear_owner_conversations(owner_id=alice, cfg=cfg)
        assert cleared == 2
        assert len(store.list_conversations(owner_id=alice, cfg=cfg)) == 0
        assert len(store.list_conversations(owner_id=bob, cfg=cfg)) == 1
        assert store.delete_conversation(conversation_id=c2.conversation_id, owner_id=bob, cfg=cfg) is True


def test_long_conversation_memory_summary_and_multilingual_context_prompt() -> None:
    with tempfile.TemporaryDirectory() as td:
        cfg = _temp_cfg(td)  # recent_window=4
        owner = "guest_mem_session_0001"
        c = store.create_conversation(owner_id=owner, language="en", cfg=cfg)

        turns = [
            ("My tomato leaves are turning yellow.", "en", "Yellow leaves may indicate nitrogen or water stress."),
            ("There are brown spots on lower leaves too.", "en", "Monitor for blight and keep leaves dry."),
            ("ఇప్పుడు వర్షం పడుతోంది, ఏమి చేయాలి?", "te", "నీటి నిల్వ లేకుండా చూసుకోండి।"),
        ]
        for q, lang, a in turns:
            store.save_exchange(
                conversation_id=c.conversation_id,
                owner_id=owner,
                user_query=q,
                language=lang,
                response=_fake_answer(q, lang, a),
                cfg=cfg,
            )

        bundle = mem.build_conversation_context(
            conversation_id=c.conversation_id,
            owner_id=owner,
            latest_query="Any precaution now?",
            cfg=cfg,
        )
        assert bundle is not None
        assert bundle.memory_summary is not None
        assert "tomato" in bundle.memory_summary.lower() or "yellow" in bundle.memory_summary.lower()
        assert len(bundle.recent_turns) == 4
        assert "Context:" in bundle.retrieval_query

        sys_p, usr_p = _build_general_agri_prompts("Any precaution now?", "en", conversation_context=bundle)
        parsed = json.loads(usr_p)
        assert "NOT VERIFIED" in sys_p.upper()
        assert "conversation_memory_summary_not_evidence" in parsed
        assert "recent_conversation_messages" in parsed
        assert any("brown spots" in m["content"] for m in parsed["recent_conversation_messages"])


def test_conversations_api_endpoints_and_session_header_validation() -> None:
    # Missing/invalid session header rejected cleanly with HTTP 400
    assert client.get("/api/v1/conversations").status_code == 400
    assert client.get("/api/v1/conversations", headers={"X-Guest-Session-Id": "short"}).status_code == 400

    with tempfile.TemporaryDirectory() as td:
        cfg = _temp_cfg(td)
        h_a = {"X-Guest-Session-Id": "guest_api_alice_12345"}
        h_b = {"X-Guest-Session-Id": "guest_api_bob_67890"}
        with patch("backend.app.api.conversations.settings", cfg), \
             patch("backend.app.api.conversations.retrieve_safe_evidence_for_chat", return_value=([], [])), \
             patch("backend.app.api.conversations.answer_general_question", return_value=_fake_answer("Tomato care", "te", "నీరు సరిగా పోయండి.")):
            cr = client.post("/api/v1/conversations", json={"language": "en"}, headers=h_a)
            assert cr.status_code == 200
            cid = cr.json()["data"]["conversation_id"]

            mr = client.post(
                f"/api/v1/conversations/{cid}/messages",
                json={"query": "టమాటా ఆకులు పసుపు రంగులోకి మారుతున్నాయి", "language": "te"},
                headers=h_a,
            )
            assert mr.status_code == 200
            data = mr.json()["data"]
            assert data["conversation"]["message_count"] == 2
            assert data["assistant_message"]["response_status"] == "answered"

            # Cross-session access denied with 404
            assert client.get(f"/api/v1/conversations/{cid}", headers=h_b).status_code == 404
            assert client.delete(f"/api/v1/conversations/{cid}", headers=h_b).status_code == 404
            assert client.delete(f"/api/v1/conversations/{cid}", headers=h_a).status_code == 200
