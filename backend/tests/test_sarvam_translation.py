"""Offline unit and API tests for Sarvam AI translation service and endpoints."""

import asyncio
import json

import httpx
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import app
from backend.app.services import sarvam_translation_service as svc

client = TestClient(app)


def _mock_transport(handler):
    return httpx.MockTransport(handler)


def _test_cfg(**overrides) -> Settings:
    base = {
        "SARVAM_API_KEY": "test-dummy-key-not-real",
        "SARVAM_TRANSLATE_URL": "https://api.sarvam.ai/translate",
        "SARVAM_TRANSLATE_MODEL": "mayura:v1",
        "SARVAM_CACHE_MAX_ITEMS": 100,
        "SARVAM_CACHE_TTL_SECONDS": 3600,
    }
    base.update(overrides)
    return Settings(**base)


def test_translate_status_never_exposes_api_key() -> None:
    res = client.get("/api/v1/translate/status")
    assert res.status_code == 200
    body = res.json()["data"]
    assert "api_key" not in json.dumps(body).lower()
    assert body["supported_languages"] == ["en-IN", "hi-IN", "te-IN"]
    assert body["provider"] == "sarvam"


def test_translate_all_four_directions_and_cache() -> None:
    svc.clear_translation_cache()
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        calls.append((payload["source_language_code"], payload["target_language_code"], payload["input"]))
        assert request.headers.get("api-subscription-key") == "test-dummy-key-not-real"
        fake_map = {
            ("en-IN", "te-IN"): "టమాటా సాగుకు మంచి నేల అవసరం.",
            ("en-IN", "hi-IN"): "टमाटर की खेती के लिए अच्छी मिट्टी चाहिए।",
            ("hi-IN", "en-IN"): "Good soil is needed for tomato farming.",
            ("te-IN", "en-IN"): "Good soil is needed for tomato farming.",
        }
        return httpx.Response(200, json={"translated_text": fake_map[(payload["source_language_code"], payload["target_language_code"])]})

    cfg = _test_cfg()
    tr = _mock_transport(handler)

    r1 = asyncio.run(svc.translate_text(text="Good soil needed.", source_language="en", target_language="te", cfg=cfg, transport=tr))
    r2 = asyncio.run(svc.translate_text(text="Good soil needed.", source_language="en", target_language="hi", cfg=cfg, transport=tr))
    r3 = asyncio.run(svc.translate_text(text="अच्छी मिट्टी चाहिए।", source_language="hi-IN", target_language="en-IN", cfg=cfg, transport=tr))
    r4 = asyncio.run(svc.translate_text(text="మంచి నేల అవసరం.", source_language="te-IN", target_language="en-IN", cfg=cfg, transport=tr))
    # Repeated call hits cache!
    r5 = asyncio.run(svc.translate_text(text="Good soil needed.", source_language="en", target_language="te", cfg=cfg, transport=tr))

    assert r1.status == "translated" and "టమాటా" in (r1.translated_text or "") and not r1.cached
    assert r2.status == "translated" and "टमाटर" in (r2.translated_text or "")
    assert r3.status == "translated" and "Good soil" in (r3.translated_text or "")
    assert r4.status == "translated" and "Good soil" in (r4.translated_text or "")
    assert r5.status == "translated" and r5.cached is True
    assert len(calls) == 4


def test_preserves_urls_technical_ids_and_numeric_values() -> None:
    svc.clear_translation_cache()

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        # Echo placeholder intact so we verify restoration
        return httpx.Response(200, json={"translated_text": f"వివరాలు {payload['input']}"})

    cfg = _test_cfg()
    tr = _mock_transport(handler)

    # Pure URL / class ID / price skipped without calling Sarvam!
    pure_url = asyncio.run(svc.translate_text(text="https://pmkisan.gov.in/", source_language="en", target_language="te", cfg=cfg, transport=tr))
    pure_price = asyncio.run(svc.translate_text(text="₹1,500", source_language="en", target_language="te", cfg=cfg, transport=tr))
    pure_cls = asyncio.run(svc.translate_text(text="Tomato___Early_blight", source_language="en", target_language="hi", cfg=cfg, transport=tr))
    assert pure_url.status == "unchanged" and pure_url.translated_text == "https://pmkisan.gov.in/"
    assert pure_price.status == "unchanged" and pure_price.translated_text == "₹1,500"
    assert pure_cls.status == "unchanged" and pure_cls.translated_text == "Tomato___Early_blight"

    mixed = asyncio.run(
        svc.translate_text(
            text="Check https://pmkisan.gov.in/ for Tomato___Early_blight and chk_12ab34cd",
            source_language="en",
            target_language="te",
            cfg=cfg,
            transport=tr,
        )
    )
    assert mixed.status == "translated"
    assert "https://pmkisan.gov.in/" in (mixed.translated_text or "")
    assert "Tomato___Early_blight" in (mixed.translated_text or "")
    assert "chk_12ab34cd" in (mixed.translated_text or "")


def test_error_handling_never_relabels_english_as_target_language() -> None:
    svc.clear_translation_cache()
    cfg = _test_cfg()

    for code, expected in ((401, "invalid_api_key"), (402, "quota_exhausted"), (429, "rate_limited"), (503, "provider_unavailable")):
        def make_handler(c=code):
            return lambda _req: httpx.Response(c, json={"error": "failed"})

        res = asyncio.run(
            svc.translate_text(
                text=f"Unique text for HTTP {code}",
                source_language="en",
                target_language="te",
                cfg=cfg,
                transport=_mock_transport(make_handler()),
            )
        )
        assert res.status == expected
        assert res.translated_text is None

    bad_lang = asyncio.run(
        svc.translate_text(text="Hello", source_language="en", target_language="fr", cfg=cfg)
    )
    assert bad_lang.status == "unsupported_language"
    assert bad_lang.translated_text is None

    disabled = asyncio.run(
        svc.translate_text(
            text="Hello farmer",
            source_language="en",
            target_language="hi",
            cfg=_test_cfg(SARVAM_API_KEY=""),
        )
    )
    assert disabled.status == "provider_disabled"
    assert disabled.translated_text is None


def test_batch_deduplication_and_validation() -> None:
    svc.clear_translation_cache()
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content.decode("utf-8"))
        seen.append(payload["input"])
        return httpx.Response(200, json={"translated_text": f"[TE]{payload['input']}"})

    res = asyncio.run(
        svc.translate_batch(
            texts=["Tomato", "Bowenpally", "Tomato", "₹1,500"],
            source_language="en",
            target_language="te",
            cfg=_test_cfg(),
            transport=_mock_transport(handler),
        )
    )
    assert res.status == "translated"
    assert res.translations == ["[TE]Tomato", "[TE]Bowenpally", "[TE]Tomato", "₹1,500"]
    assert len(seen) == 2

    assert client.post("/api/v1/translate", json={"text": "   ", "target_language": "te"}).status_code == 422
