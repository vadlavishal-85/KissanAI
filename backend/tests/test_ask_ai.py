"""Unit and API tests for general agricultural Ask AI endpoint (POST /api/v1/ask)."""

import asyncio
import json

from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import app
from backend.app.services import ask_ai_service as svc
from backend.app.services.llm_provider import (
    LLMAuthError,
    LLMProvider,
    LLMRawResult,
    LLMRateLimitError,
    LLMTimeoutError,
)

client = TestClient(app)


class _StubProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.last_system = ""
        self.last_user = ""

    async def generate_json(self, system_prompt: str, user_prompt: str) -> LLMRawResult:
        self.last_system = system_prompt
        self.last_user = user_prompt
        return LLMRawResult(
            raw_text=json.dumps(self.payload, ensure_ascii=False),
            provider="gemini",
            model="gemini-2.5-flash",
            latency_ms=42.0,
        )


def test_ask_returns_honest_provider_disabled_when_gemini_missing() -> None:
    cfg = Settings(LLM_PROVIDER="disabled", GEMINI_API_KEY="", LLM_API_KEY="")
    res = asyncio.run(
        svc.answer_general_question(
            query="How should I prepare soil before planting tomatoes?",
            language="en",
            cfg=cfg,
        )
    )
    assert res.status == "provider_disabled"
    assert res.direct_answer is None
    assert "GEMINI_API_KEY" in res.message


def test_ask_routes_government_schemes_live_without_gemini() -> None:
    res = client.post(
        "/api/v1/ask",
        json={"query": "Tell me about PM-KISAN scheme", "language": "en"},
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "answered"
    assert data["category"] == "Government Schemes"
    assert len(data["sources"]) >= 1
    assert data["sources"][0]["url"].startswith("https://")


def test_ask_general_questions_in_en_hi_te_with_mocked_gemini() -> None:
    cases = [
        ("en", "How should I prepare soil before planting tomatoes?", "Soil Preparation", "Loosen the topsoil and mix in compost."),
        ("hi", "टमाटर की खेती के लिए मिट्टी कैसे तैयार करें?", "मिट्टी की तैयारी", "खेत की गहरी जुताई करके गोबर की खाद मिलाएं।"),
        ("te", "టమోటా సాగుకు నేలను ఎలా సిద్ధం చేయాలి?", "నేల తయారీ", "నేలను లోతుగా దున్ని పశువుల ఎరువు కలపండి."),
    ]
    for lang, q, cat, ans in cases:
        stub = _StubProvider(
            {
                "in_domain": True,
                "category": cat,
                "direct_answer": ans,
                "key_points": ["Point 1", "Point 2"],
                "practical_recommendation": "Test soil pH first.",
            }
        )
        res = asyncio.run(svc.answer_general_question(query=q, language=lang, provider=stub))
        assert res.status == "answered"
        assert res.language == lang
        assert res.direct_answer == ans
        assert q in stub.last_user
        assert len(res.key_points) == 2


def test_ask_out_of_domain_and_safety_blocking_and_provider_errors() -> None:
    ood_stub = _StubProvider(
        {
            "in_domain": False,
            "category": "Other",
            "direct_answer": "N/A",
            "key_points": [],
            "practical_recommendation": "N/A",
        }
    )
    res_ood = asyncio.run(
        svc.answer_general_question(query="How do I center a div in CSS?", language="en", provider=ood_stub)
    )
    assert res_ood.status == "out_of_domain"

    unsafe_stub = _StubProvider(
        {
            "in_domain": True,
            "category": "Disease",
            "direct_answer": "Spray Streptocycline 5 g/L immediately.",
            "key_points": ["Use Phorate granules"],
            "practical_recommendation": "Repeat weekly.",
        }
    )
    res_unsafe = asyncio.run(
        svc.answer_general_question(query="Tomato leaf spot?", language="en", provider=unsafe_stub)
    )
    assert res_unsafe.status == "blocked_unsafe"

    class _ErrProvider(LLMProvider):
        def __init__(self, exc):
            self.exc = exc

        async def generate_json(self, _s: str, _u: str) -> LLMRawResult:
            raise self.exc

    assert asyncio.run(svc.answer_general_question(query="Crop rotation?", provider=_ErrProvider(LLMAuthError("bad")))).status == "invalid_api_key"
    assert asyncio.run(svc.answer_general_question(query="Crop rotation?", provider=_ErrProvider(LLMRateLimitError("429")))).status == "rate_limited"
    assert asyncio.run(svc.answer_general_question(query="Crop rotation?", provider=_ErrProvider(LLMTimeoutError("to")))).status == "provider_unavailable"


def test_ask_rejects_empty_query_and_invalid_language() -> None:
    assert client.post("/api/v1/ask", json={"query": "", "language": "en"}).status_code == 422
    assert client.post("/api/v1/ask", json={"query": "   ", "language": "en"}).status_code == 422
    assert client.post("/api/v1/ask", json={"query": "Crop rotation?", "language": "fr"}).status_code == 422
