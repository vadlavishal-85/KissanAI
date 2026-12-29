"""Offline unit and API tests for Sarvam AI Voice Assistant (/api/v1/voice/*)."""

import asyncio
import base64
import json

import httpx
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import app
from backend.app.services import sarvam_voice_service as svc

client = TestClient(app)

_FAKE_WAV = b"RIFF" + b"\x00" * 200
_FAKE_WAV_B64 = base64.b64encode(_FAKE_WAV).decode("ascii")


def _cfg(**overrides) -> Settings:
    base = {
        "SARVAM_API_KEY": "test-dummy-key-never-real",
        "SARVAM_STT_URL": "https://api.sarvam.ai/speech-to-text",
        "SARVAM_STT_MODEL": "saaras:v4",
        "SARVAM_TTS_URL": "https://api.sarvam.ai/text-to-speech",
        "SARVAM_TTS_MODEL": "bulbul:v3",
        "SARVAM_TTS_SPEAKER": "shubh",
    }
    base.update(overrides)
    return Settings(**base)


def test_voice_status_never_exposes_api_key() -> None:
    res = client.get("/api/v1/voice/status")
    assert res.status_code == 200
    data = res.json()["data"]
    assert "api_key" not in json.dumps(data).lower()
    assert data["supported_languages"] == ["en-IN", "hi-IN", "te-IN"]
    assert data["stt_model"] == "saaras:v4"
    assert data["tts_model"] == "bulbul:v3"


def test_stt_en_te_hi_and_error_cases() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers.get("api-subscription-key") == "test-dummy-key-never-real"
        body_text = req.content.decode("utf-8", errors="ignore")
        if "te-IN" in body_text:
            return httpx.Response(200, json={"transcript": "టమాటా ఆకులకు తెగులు వచ్చింది.", "language_code": "te-IN"})
        if "hi-IN" in body_text:
            return httpx.Response(200, json={"transcript": "टमाटर के पत्तों में बीमारी है।", "language_code": "hi-IN"})
        return httpx.Response(200, json={"transcript": "What is early blight?", "language_code": "en-IN"})

    tr = httpx.MockTransport(handler)
    cfg = _cfg()

    r_en = asyncio.run(svc.transcribe_audio(audio_bytes=_FAKE_WAV, language="en-IN", cfg=cfg, transport=tr))
    r_te = asyncio.run(svc.transcribe_audio(audio_bytes=_FAKE_WAV, language="te-IN", cfg=cfg, transport=tr))
    r_hi = asyncio.run(svc.transcribe_audio(audio_bytes=_FAKE_WAV, language="hi-IN", cfg=cfg, transport=tr))
    assert r_en.status == "ok" and "early blight" in (r_en.transcript or "")
    assert r_te.status == "ok" and "టమాటా" in (r_te.transcript or "")
    assert r_hi.status == "ok" and "टमाटर" in (r_hi.transcript or "")

    # Error handling: empty transcript, disabled, invalid key, rate limit, unsupported language, too short
    empty = asyncio.run(
        svc.transcribe_audio(
            audio_bytes=_FAKE_WAV,
            language="en-IN",
            cfg=cfg,
            transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"transcript": "   "})),
        )
    )
    assert empty.status == "no_speech"

    bad_key = asyncio.run(
        svc.transcribe_audio(
            audio_bytes=_FAKE_WAV,
            language="te-IN",
            cfg=cfg,
            transport=httpx.MockTransport(lambda _r: httpx.Response(401, json={"error": "invalid"})),
        )
    )
    assert bad_key.status == "invalid_api_key"

    rl = asyncio.run(
        svc.transcribe_audio(
            audio_bytes=_FAKE_WAV,
            language="hi-IN",
            cfg=cfg,
            transport=httpx.MockTransport(lambda _r: httpx.Response(429, json={"error": "rate limit"})),
        )
    )
    assert rl.status == "rate_limited"

    assert asyncio.run(svc.transcribe_audio(audio_bytes=b"123", language="en-IN", cfg=cfg)).status == "invalid_audio"
    assert asyncio.run(svc.transcribe_audio(audio_bytes=_FAKE_WAV, language="fr-FR", cfg=cfg)).status == "unsupported_language"
    assert asyncio.run(svc.transcribe_audio(audio_bytes=_FAKE_WAV, language="en-IN", cfg=_cfg(SARVAM_API_KEY=""))).status == "provider_disabled"


def test_tts_en_te_hi_sanitization_cache_and_validation() -> None:
    svc.clear_tts_cache()
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers.get("api-subscription-key") == "test-dummy-key-never-real"
        payload = json.loads(req.content.decode("utf-8"))
        calls.append(payload)
        assert "https://" not in payload["text"]
        assert "Tomato___Early_blight" not in payload["text"]
        return httpx.Response(200, json={"request_id": "req_1", "audios": [_FAKE_WAV_B64]})

    tr = httpx.MockTransport(handler)
    cfg = _cfg()

    r1 = asyncio.run(
        svc.synthesize_speech(
            text="Check Tomato___Early_blight at https://pmkisan.gov.in/ and water regularly.",
            language="en-IN",
            cfg=cfg,
            transport=tr,
        )
    )
    # Repeat hits cache!
    r2 = asyncio.run(
        svc.synthesize_speech(
            text="Check Tomato___Early_blight at https://pmkisan.gov.in/ and water regularly.",
            language="en-IN",
            cfg=cfg,
            transport=tr,
        )
    )
    r_te = asyncio.run(svc.synthesize_speech(text="టమాటా సాగుకు మంచి నీరు పారే నేల అవసరం.", language="te-IN", cfg=cfg, transport=tr))
    r_hi = asyncio.run(svc.synthesize_speech(text="टमाटर की खेती के लिए अच्छी मिट्टी आवश्यक है।", language="hi-IN", cfg=cfg, transport=tr))

    assert r1.status == "ok" and r1.audio_base64 == _FAKE_WAV_B64 and not r1.cached
    assert r2.status == "ok" and r2.cached is True
    assert r_te.status == "ok" and r_te.language_code == "te-IN"
    assert r_hi.status == "ok" and r_hi.language_code == "hi-IN"
    assert len(calls) == 3

    assert client.post("/api/v1/voice/tts", json={"text": "   ", "language": "en-IN"}).status_code == 422
