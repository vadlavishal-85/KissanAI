"""Sarvam AI Speech-to-Text (saaras:v4) and Text-to-Speech (bulbul:v3) service.

Security & reliability guarantees:
- Reuses SARVAM_API_KEY strictly from backend Settings (backend/.env).
- NEVER logs, prints, returns, or embeds the API key in URLs or error messages.
- Supports English (en-IN), Telugu (te-IN), and Hindi (hi-IN).
- Strips URLs, technical IDs, and markdown noise before TTS so audio stays natural
  and never reads JSON/metadata aloud.
- Caches synthesized TTS audio in memory (bounded LRU + TTL) to avoid duplicate API calls.
"""

import base64
import hashlib
import logging
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Optional, Tuple

import httpx

from ..core.config import Settings, settings as default_settings
from ..schemas.voice import STTResponseData, TTSResponseData, VoiceStatus
from .sarvam_translation_service import (
    SUPPORTED_LANGUAGE_CODES,
    _get_api_key,
    normalize_sarvam_lang,
)

logger = logging.getLogger(__name__)

_MAX_TTS_CHARS = 2200
_TTS_CACHE_MAX_ITEMS = 120
_TTS_CACHE_TTL_SECONDS = 3600

# Clean URLs, markdown chars, and internal IDs before reading text aloud.
_URL_RE = re.compile(r"https?://\S+")
_TECH_ID_RE = re.compile(r"\b(Tomato___[A-Za-z0-9_]+|chk_[a-f0-9]+|src_[a-z0-9_]+)\b")
_MD_NOISE_RE = re.compile(r"[`*_#>]+")
_MULTI_SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class _AudioCacheEntry:
    audio_base64: str
    expires_at: float


class _TTSCache:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: OrderedDict[str, _AudioCacheEntry] = OrderedDict()

    def get(self, key: str) -> Optional[str]:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            if entry.expires_at <= now:
                self._store.pop(key, None)
                return None
            self._store.move_to_end(key)
            return entry.audio_base64

    def set(self, key: str, audio_base64: str) -> None:
        expires_at = time.monotonic() + _TTS_CACHE_TTL_SECONDS
        with self._lock:
            self._store[key] = _AudioCacheEntry(audio_base64=audio_base64, expires_at=expires_at)
            self._store.move_to_end(key)
            while len(self._store) > _TTS_CACHE_MAX_ITEMS:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


_AUDIO_CACHE = _TTSCache()


def clear_tts_cache() -> None:
    """Clear in-memory TTS audio cache (used in tests)."""
    _AUDIO_CACHE.clear()


def sanitize_text_for_speech(text: str) -> str:
    """Remove URLs, markdown symbols, and technical IDs so TTS speaks cleanly."""
    cleaned = _URL_RE.sub("", text or "")
    cleaned = _TECH_ID_RE.sub("", cleaned)
    cleaned = _MD_NOISE_RE.sub(" ", cleaned)
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip()
    if len(cleaned) > _MAX_TTS_CHARS:
        # Cut cleanly at last sentence boundary within cap.
        truncated = cleaned[:_MAX_TTS_CHARS]
        last_stop = max(truncated.rfind("."), truncated.rfind("।"), truncated.rfind("?"), truncated.rfind("!"))
        cleaned = truncated[: last_stop + 1].strip() if last_stop > 80 else truncated.strip()
    return cleaned


def _voice_error_msg(status: VoiceStatus, detail: str = "") -> str:
    if status == "provider_disabled":
        return "Sarvam AI voice service is not configured (SARVAM_API_KEY missing in backend/.env)."
    if status == "invalid_api_key":
        return "Sarvam AI rejected the API key. Please verify SARVAM_API_KEY in backend/.env."
    if status == "rate_limited":
        return "Sarvam AI voice rate limit reached (HTTP 429). Please retry in a moment."
    if status == "quota_exhausted":
        return "Sarvam AI voice credits/quota appear exhausted. Please check your Sarvam account."
    if status == "unsupported_language":
        return f"Unsupported voice language '{detail}'. Supported: en-IN, te-IN, hi-IN."
    if status == "audio_too_large":
        return "Recorded audio exceeds the 10 MB upload limit. Please keep questions under 30 seconds."
    if status == "invalid_audio":
        return "No valid audio data was received. Please try recording again."
    if status == "no_speech":
        return "No clear speech was detected. Please speak closer to the microphone and retry."
    return "Sarvam AI voice service is temporarily unavailable. Please try again shortly."


def _map_http_status(code: int) -> VoiceStatus:
    if code in (401, 403):
        return "invalid_api_key"
    if code == 402:
        return "quota_exhausted"
    if code == 429:
        return "rate_limited"
    return "provider_unavailable"


def _normalize_audio_mime(filename: str, content_type: Optional[str]) -> str:
    ct = (content_type or "").split(";", 1)[0].strip().lower()
    if ct.startswith("audio/"):
        return ct
    low = (filename or "").lower()
    if low.endswith(".wav"):
        return "audio/wav"
    if low.endswith(".mp3"):
        return "audio/mpeg"
    if low.endswith(".ogg"):
        return "audio/ogg"
    if low.endswith(".m4a") or low.endswith(".mp4"):
        return "audio/mp4"
    if low.endswith(".flac"):
        return "audio/flac"
    return "audio/webm"


def _cache_key(model: str, speaker: str, lang_code: str, pace: float, text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"{model}|{speaker}|{lang_code}|{pace:.2f}|{digest}"


async def transcribe_audio(
    *,
    audio_bytes: bytes,
    filename: str = "recording.webm",
    content_type: Optional[str] = None,
    language: str = "en-IN",
    cfg: Optional[Settings] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> STTResponseData:
    """Transcribe spoken audio in en-IN, te-IN, or hi-IN using Sarvam AI saaras:v4."""
    active_cfg = cfg or default_settings
    model = (active_cfg.SARVAM_STT_MODEL or "saaras:v4").strip()

    lang_raw = (language or "").strip().lower()
    if lang_raw == "auto":
        lang_code = "unknown"
    else:
        normalized = normalize_sarvam_lang(lang_raw)
        if normalized is None:
            return STTResponseData(
                status="unsupported_language",
                language_code=language,
                model_used=model,
                message=_voice_error_msg("unsupported_language", language),
            )
        lang_code = normalized

    if not audio_bytes or len(audio_bytes) < 100:
        return STTResponseData(
            status="invalid_audio",
            language_code=lang_code,
            model_used=model,
            message=_voice_error_msg("invalid_audio"),
        )
    if len(audio_bytes) > active_cfg.SARVAM_MAX_AUDIO_BYTES:
        return STTResponseData(
            status="audio_too_large",
            language_code=lang_code,
            model_used=model,
            message=_voice_error_msg("audio_too_large"),
        )

    api_key = _get_api_key(active_cfg)
    if not api_key:
        return STTResponseData(
            status="provider_disabled",
            language_code=lang_code,
            model_used=model,
            message=_voice_error_msg("provider_disabled"),
        )

    mime = _normalize_audio_mime(filename, content_type)
    form_data = {"model": model, "mode": "transcribe"}
    if lang_code != "unknown":
        form_data["language_code"] = lang_code

    try:
        async with httpx.AsyncClient(
            timeout=active_cfg.SARVAM_VOICE_TIMEOUT_SECONDS,
            transport=transport,
        ) as client:
            resp = await client.post(
                active_cfg.SARVAM_STT_URL,
                headers={"api-subscription-key": api_key},
                files={"file": (filename or "recording.webm", audio_bytes, mime)},
                data=form_data,
            )
    except httpx.TimeoutException:
        logger.warning("Sarvam STT timed out for %s.", lang_code)
        return STTResponseData(
            status="provider_unavailable",
            language_code=lang_code,
            model_used=model,
            message=_voice_error_msg("provider_unavailable"),
        )
    except httpx.HTTPError as exc:
        logger.warning("Sarvam STT transport error: %s", type(exc).__name__)
        return STTResponseData(
            status="provider_unavailable",
            language_code=lang_code,
            model_used=model,
            message=_voice_error_msg("provider_unavailable"),
        )

    if resp.status_code >= 400:
        err_status = _map_http_status(resp.status_code)
        logger.warning("Sarvam STT returned HTTP %d.", resp.status_code)
        return STTResponseData(
            status=err_status,
            language_code=lang_code,
            model_used=model,
            message=_voice_error_msg(err_status),
        )

    try:
        body = resp.json()
        transcript = str(body.get("transcript") or "").strip()
        detected = str(body.get("language_code") or lang_code) if body.get("language_code") else None
    except Exception:
        return STTResponseData(
            status="provider_unavailable",
            language_code=lang_code,
            model_used=model,
            message=_voice_error_msg("provider_unavailable"),
        )

    if not transcript:
        return STTResponseData(
            status="no_speech",
            transcript=None,
            language_code=lang_code,
            detected_language=detected,
            model_used=model,
            message=_voice_error_msg("no_speech"),
        )

    return STTResponseData(
        status="ok",
        transcript=transcript,
        language_code=lang_code,
        detected_language=detected,
        model_used=model,
        message="Speech recognized successfully.",
    )


async def synthesize_speech(
    *,
    text: str,
    language: str = "en-IN",
    pace: float = 1.0,
    speaker: Optional[str] = None,
    cfg: Optional[Settings] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> TTSResponseData:
    """Synthesize natural en-IN, te-IN, or hi-IN speech using Sarvam AI bulbul:v3."""
    active_cfg = cfg or default_settings
    model = (active_cfg.SARVAM_TTS_MODEL or "bulbul:v3").strip()
    active_speaker = (speaker or active_cfg.SARVAM_TTS_SPEAKER or "shubh").strip()
    lang_code = normalize_sarvam_lang(language)

    if lang_code is None:
        return TTSResponseData(
            status="unsupported_language",
            language_code=language,
            model_used=model,
            speaker_used=active_speaker,
            message=_voice_error_msg("unsupported_language", language),
        )

    clean_text = sanitize_text_for_speech(text)
    if not clean_text:
        return TTSResponseData(
            status="no_speech",
            language_code=lang_code,
            model_used=model,
            speaker_used=active_speaker,
            message="No readable text remained after removing links and technical metadata.",
        )

    clamped_pace = max(0.5, min(2.0, float(pace)))
    ckey = _cache_key(model, active_speaker, lang_code, clamped_pace, clean_text)
    cached_b64 = _AUDIO_CACHE.get(ckey)
    if cached_b64 is not None:
        return TTSResponseData(
            status="ok",
            audio_base64=cached_b64,
            audio_mime="audio/wav",
            language_code=lang_code,
            model_used=model,
            speaker_used=active_speaker,
            cached=True,
            message="Returned synthesized audio from cache.",
        )

    api_key = _get_api_key(active_cfg)
    if not api_key:
        return TTSResponseData(
            status="provider_disabled",
            language_code=lang_code,
            model_used=model,
            speaker_used=active_speaker,
            message=_voice_error_msg("provider_disabled"),
        )

    payload = {
        "text": clean_text,
        "language_code": lang_code,
        "model": model,
        "speaker": active_speaker,
        "pace": clamped_pace,
        "speech_sample_rate": 22050,
    }
    try:
        async with httpx.AsyncClient(
            timeout=active_cfg.SARVAM_VOICE_TIMEOUT_SECONDS,
            transport=transport,
        ) as client:
            resp = await client.post(
                active_cfg.SARVAM_TTS_URL,
                headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                json=payload,
            )
    except httpx.TimeoutException:
        logger.warning("Sarvam TTS timed out for %s.", lang_code)
        return TTSResponseData(
            status="provider_unavailable",
            language_code=lang_code,
            model_used=model,
            speaker_used=active_speaker,
            message=_voice_error_msg("provider_unavailable"),
        )
    except httpx.HTTPError as exc:
        logger.warning("Sarvam TTS transport error: %s", type(exc).__name__)
        return TTSResponseData(
            status="provider_unavailable",
            language_code=lang_code,
            model_used=model,
            speaker_used=active_speaker,
            message=_voice_error_msg("provider_unavailable"),
        )

    if resp.status_code >= 400:
        err_status = _map_http_status(resp.status_code)
        logger.warning("Sarvam TTS returned HTTP %d.", resp.status_code)
        return TTSResponseData(
            status=err_status,
            language_code=lang_code,
            model_used=model,
            speaker_used=active_speaker,
            message=_voice_error_msg(err_status),
        )

    try:
        body = resp.json()
        audios = body.get("audios") or []
        audio_b64 = str(audios[0] or "").strip()
        # Sanity-check base64 payload decodes cleanly without logging contents.
        if not audio_b64 or len(base64.b64decode(audio_b64, validate=False)) < 100:
            raise ValueError("Empty audio buffer")
    except Exception:
        return TTSResponseData(
            status="provider_unavailable",
            language_code=lang_code,
            model_used=model,
            speaker_used=active_speaker,
            message=_voice_error_msg("provider_unavailable"),
        )

    _AUDIO_CACHE.set(ckey, audio_b64)
    return TTSResponseData(
        status="ok",
        audio_base64=audio_b64,
        audio_mime="audio/wav",
        language_code=lang_code,
        model_used=model,
        speaker_used=active_speaker,
        cached=False,
        message="Audio synthesized successfully using Sarvam AI.",
    )


def get_voice_supported_languages() -> Tuple[str, ...]:
    return SUPPORTED_LANGUAGE_CODES
