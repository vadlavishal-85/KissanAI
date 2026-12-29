"""Reusable Sarvam AI translation service for KisanAI.

Security & reliability guarantees:
- Reads SARVAM_API_KEY strictly from backend Settings (backend/.env).
- NEVER logs, prints, returns, or embeds the API key in URLs or exception messages.
- Supports English (en-IN), Hindi (hi-IN), and Telugu (te-IN) in all pairs.
- Protects URLs, technical class IDs (Tomato___...), chunk IDs (chk_...), and source IDs
  from translation using reversible placeholders.
- Uses an in-memory bounded LRU + TTL cache to prevent repeated API calls.
- Splits long text (>900 chars for mayura:v1, >1800 chars for sarvam-translate:v1) cleanly
  along newline/sentence boundaries before calling Sarvam.
- Never silently labels untranslated English text as Hindi or Telugu: returns None with an
  explicit error status when translation fails.
"""

import asyncio
import hashlib
import logging
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import httpx

from ..core.config import Settings, settings as default_settings
from ..schemas.translation import (
    BatchTranslationStatus,
    TranslateBatchResponseData,
    TranslateResponseData,
    TranslationStatus,
)

logger = logging.getLogger(__name__)

LANG_CODE_MAP: Dict[str, str] = {
    "en": "en-IN",
    "en-in": "en-IN",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
    "te": "te-IN",
    "te-in": "te-IN",
}

SUPPORTED_LANGUAGE_CODES: Tuple[str, ...] = ("en-IN", "hi-IN", "te-IN")

# Tokens that must NEVER be translated (URLs, technical class IDs, chunk/source/scheme IDs).
_PROTECTED_TOKEN_RE = re.compile(
    r"(https?://\S+|Tomato___[A-Za-z0-9_]+|\bchk_[a-f0-9]+\b|\bsrc_[a-z0-9_]+\b|\bs_[a-z0-9_]+\b)"
)

# Strings containing only numbers, currency symbols, punctuation, or dates need no API call.
_NON_TRANSLATABLE_RE = re.compile(r"^[\s0-9.,:/\-+%₹$()\[\]|°x×*#@!?]+$")

# Bounded concurrency so batch translations never overwhelm Sarvam rate limits.
_MAX_BATCH_CONCURRENCY = 4


@dataclass(frozen=True)
class _CacheEntry:
    value: str
    expires_at: float


class _TranslationCache:
    """Thread-safe bounded LRU cache with TTL."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: OrderedDict[str, _CacheEntry] = OrderedDict()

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
            return entry.value

    def set(self, key: str, value: str, *, ttl_seconds: int, max_items: int) -> None:
        if ttl_seconds <= 0 or max_items <= 0:
            return
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            self._store[key] = _CacheEntry(value=value, expires_at=expires_at)
            self._store.move_to_end(key)
            while len(self._store) > max_items:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


_CACHE = _TranslationCache()


def clear_translation_cache() -> None:
    """Clear in-memory Sarvam translation cache (used in tests or maintenance)."""
    _CACHE.clear()


def normalize_sarvam_lang(code: str) -> Optional[str]:
    """Normalize 'en'/'hi'/'te' or BCP-47 variants to Sarvam language codes."""
    if not code:
        return None
    return LANG_CODE_MAP.get(code.strip().lower())


def _get_api_key(cfg: Settings) -> str:
    return (cfg.SARVAM_API_KEY or "").strip().strip('"').strip("'")


def is_sarvam_configured(cfg: Optional[Settings] = None) -> bool:
    """Return True iff SARVAM_API_KEY is present and non-empty (never returns key value)."""
    active = cfg or default_settings
    return bool(_get_api_key(active))


def _cache_key(model: str, src_code: str, tgt_code: str, text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return f"{model}|{src_code}|{tgt_code}|{digest}"


def _mask_protected_tokens(text: str) -> Tuple[str, Dict[str, str]]:
    tokens: Dict[str, str] = {}

    def _replace(match: re.Match[str]) -> str:
        placeholder = f"__KISAN_ID_{len(tokens)}__"
        tokens[placeholder] = match.group(0)
        return placeholder

    return _PROTECTED_TOKEN_RE.sub(_replace, text), tokens


def _restore_protected_tokens(text: str, tokens: Dict[str, str]) -> str:
    restored = text
    for placeholder, original in tokens.items():
        restored = restored.replace(placeholder, original)
        # Handle occasional spacing injected around underscores by MT models.
        spaced = placeholder.replace("_", " _ ")
        restored = restored.replace(spaced, original)
    return restored


def _split_into_chunks(text: str, max_chars: int) -> List[str]:
    """Split text along newlines/sentences so no single request exceeds Sarvam's cap."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return [cleaned]

    parts: List[str] = []
    current = ""
    # Split on paragraph/newline first, then sentence boundaries if a paragraph is too long.
    segments = re.split(r"(\n+|(?<=[.!?।])\s+)", cleaned)
    for seg in segments:
        if not seg:
            continue
        if len(current) + len(seg) <= max_chars:
            current += seg
            continue
        if current.strip():
            parts.append(current.strip())
            current = ""
        if len(seg) <= max_chars:
            current = seg
        else:
            # Hard-split oversized single segment at whitespace boundaries.
            words = seg.split(" ")
            buf = ""
            for w in words:
                candidate = f"{buf} {w}".strip() if buf else w
                if len(candidate) <= max_chars:
                    buf = candidate
                else:
                    if buf:
                        parts.append(buf)
                    buf = w[:max_chars]
            if buf:
                current = buf
    if current.strip():
        parts.append(current.strip())
    return parts


def _model_char_limit(model: str) -> int:
    # Leave safe margin for placeholder expansion and Unicode boundaries.
    if model == "sarvam-translate:v1":
        return 1750
    return 880


def _error_message(status: TranslationStatus, lang_code: str = "") -> str:
    if status == "provider_disabled":
        return "Sarvam AI translation is not configured on the backend (SARVAM_API_KEY missing)."
    if status == "invalid_api_key":
        return "Sarvam AI rejected the configured API key. Please verify SARVAM_API_KEY in backend/.env."
    if status == "rate_limited":
        return "Sarvam AI translation rate limit reached (HTTP 429). Please retry shortly."
    if status == "quota_exhausted":
        return "Sarvam AI translation quota appears exhausted. Please check your Sarvam billing/credits."
    if status == "unsupported_language":
        return f"Unsupported language code '{lang_code}'. Supported: en-IN, hi-IN, te-IN."
    return "Sarvam AI translation service is temporarily unavailable. Original text was NOT relabeled."


async def _call_sarvam_single_chunk(
    *,
    client: httpx.AsyncClient,
    url: str,
    api_key: str,
    model: str,
    chunk: str,
    src_code: str,
    tgt_code: str,
) -> Tuple[Optional[str], Optional[TranslationStatus]]:
    payload = {
        "input": chunk,
        "source_language_code": src_code,
        "target_language_code": tgt_code,
        "model": model,
        "mode": "formal",
    }
    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    try:
        resp = await client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException:
        logger.warning("Sarvam translation timed out for %s -> %s.", src_code, tgt_code)
        return None, "provider_unavailable"
    except httpx.HTTPError as exc:
        logger.warning("Sarvam translation transport error: %s", type(exc).__name__)
        return None, "provider_unavailable"

    if resp.status_code in (401, 403):
        logger.warning("Sarvam translation rejected credentials (HTTP %d).", resp.status_code)
        return None, "invalid_api_key"
    if resp.status_code == 402:
        logger.warning("Sarvam translation quota exhausted (HTTP 402).")
        return None, "quota_exhausted"
    if resp.status_code == 429:
        logger.warning("Sarvam translation rate limited (HTTP 429).")
        return None, "rate_limited"
    if resp.status_code == 400:
        logger.warning("Sarvam translation rejected request (HTTP 400).")
        return None, "provider_unavailable"
    if resp.status_code >= 500:
        logger.warning("Sarvam translation server error (HTTP %d).", resp.status_code)
        return None, "provider_unavailable"

    try:
        data = resp.json()
        translated = str(data.get("translated_text") or "").strip()
    except Exception:
        return None, "provider_unavailable"

    if not translated:
        return None, "provider_unavailable"
    return translated, None


async def translate_text(
    *,
    text: str,
    source_language: str = "en-IN",
    target_language: str,
    cfg: Optional[Settings] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> TranslateResponseData:
    """Translate a single text safely between en-IN, hi-IN, and te-IN with caching."""
    active_cfg = cfg or default_settings
    src_code = normalize_sarvam_lang(source_language)
    tgt_code = normalize_sarvam_lang(target_language)

    if src_code is None:
        return TranslateResponseData(
            status="unsupported_language",
            translated_text=None,
            source_language_code=source_language,
            target_language_code=target_language,
            model_used=active_cfg.SARVAM_TRANSLATE_MODEL,
            message=_error_message("unsupported_language", source_language),
        )
    if tgt_code is None:
        return TranslateResponseData(
            status="unsupported_language",
            translated_text=None,
            source_language_code=src_code,
            target_language_code=target_language,
            model_used=active_cfg.SARVAM_TRANSLATE_MODEL,
            message=_error_message("unsupported_language", target_language),
        )

    raw = text or ""
    stripped = raw.strip()
    if not stripped or src_code == tgt_code or _NON_TRANSLATABLE_RE.match(stripped):
        return TranslateResponseData(
            status="unchanged",
            translated_text=raw,
            source_language_code=src_code,
            target_language_code=tgt_code,
            model_used=active_cfg.SARVAM_TRANSLATE_MODEL,
            cached=False,
            message="No translation needed.",
        )

    # Pure protected identifier or URL passes through unchanged without calling Sarvam.
    masked, tokens = _mask_protected_tokens(stripped)
    if tokens and re.fullmatch(r"(__KISAN_ID_\d+__|\s|[.,;:()\[\]])+", masked):
        return TranslateResponseData(
            status="unchanged",
            translated_text=raw,
            source_language_code=src_code,
            target_language_code=tgt_code,
            model_used=active_cfg.SARVAM_TRANSLATE_MODEL,
            cached=False,
            message="Technical identifier or URL preserved unchanged.",
        )

    model = (active_cfg.SARVAM_TRANSLATE_MODEL or "mayura:v1").strip()
    key = _cache_key(model, src_code, tgt_code, stripped)
    cached_val = _CACHE.get(key)
    if cached_val is not None:
        return TranslateResponseData(
            status="translated",
            translated_text=cached_val,
            source_language_code=src_code,
            target_language_code=tgt_code,
            model_used=model,
            cached=True,
            message="Returned from translation cache.",
        )

    api_key = _get_api_key(active_cfg)
    if not api_key:
        return TranslateResponseData(
            status="provider_disabled",
            translated_text=None,
            source_language_code=src_code,
            target_language_code=tgt_code,
            model_used=model,
            message=_error_message("provider_disabled"),
        )

    chunks = _split_into_chunks(masked, _model_char_limit(model))
    translated_chunks: List[str] = []

    async def _run(active_client: httpx.AsyncClient) -> Optional[TranslationStatus]:
        for ch in chunks:
            out, err = await _call_sarvam_single_chunk(
                client=active_client,
                url=active_cfg.SARVAM_TRANSLATE_URL,
                api_key=api_key,
                model=model,
                chunk=ch,
                src_code=src_code,
                tgt_code=tgt_code,
            )
            if err is not None or out is None:
                return err or "provider_unavailable"
            translated_chunks.append(out)
        return None

    if client is not None:
        err_status = await _run(client)
    else:
        async with httpx.AsyncClient(
            timeout=active_cfg.SARVAM_TRANSLATE_TIMEOUT_SECONDS,
            transport=transport,
        ) as owned_client:
            err_status = await _run(owned_client)

    if err_status is not None:
        return TranslateResponseData(
            status=err_status,
            translated_text=None,
            source_language_code=src_code,
            target_language_code=tgt_code,
            model_used=model,
            message=_error_message(err_status),
        )

    joined = _restore_protected_tokens(" ".join(translated_chunks).strip(), tokens)
    _CACHE.set(
        key,
        joined,
        ttl_seconds=active_cfg.SARVAM_CACHE_TTL_SECONDS,
        max_items=active_cfg.SARVAM_CACHE_MAX_ITEMS,
    )
    return TranslateResponseData(
        status="translated",
        translated_text=joined,
        source_language_code=src_code,
        target_language_code=tgt_code,
        model_used=model,
        cached=False,
        message="Translated successfully using Sarvam AI.",
    )


async def translate_batch(
    *,
    texts: List[str],
    source_language: str = "en-IN",
    target_language: str,
    cfg: Optional[Settings] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> TranslateBatchResponseData:
    """Translate a list of strings with deduplication, caching, and bounded concurrency."""
    active_cfg = cfg or default_settings
    src_code = normalize_sarvam_lang(source_language)
    tgt_code = normalize_sarvam_lang(target_language)
    model = (active_cfg.SARVAM_TRANSLATE_MODEL or "mayura:v1").strip()

    if src_code is None or tgt_code is None:
        bad = source_language if src_code is None else target_language
        return TranslateBatchResponseData(
            status="unsupported_language",
            translations=[None] * len(texts),
            source_language_code=src_code or source_language,
            target_language_code=tgt_code or target_language,
            model_used=model,
            failed_count=len(texts),
            message=_error_message("unsupported_language", bad),
        )

    if src_code == tgt_code:
        return TranslateBatchResponseData(
            status="unchanged",
            translations=list(texts),
            source_language_code=src_code,
            target_language_code=tgt_code,
            model_used=model,
            cached_count=0,
            translated_count=0,
            failed_count=0,
            message="Source and target language match; text returned unchanged.",
        )

    if not _get_api_key(active_cfg):
        return TranslateBatchResponseData(
            status="provider_disabled",
            translations=[None] * len(texts),
            source_language_code=src_code,
            target_language_code=tgt_code,
            model_used=model,
            failed_count=len(texts),
            message=_error_message("provider_disabled"),
        )

    # Deduplicate identical inputs within the batch to save API calls.
    unique_map: Dict[str, List[int]] = {}
    for idx, item in enumerate(texts):
        unique_map.setdefault(item, []).append(idx)

    results: List[Optional[str]] = [None] * len(texts)
    cached_count = 0
    translated_count = 0
    failed_count = 0
    first_error: Optional[TranslationStatus] = None
    sem = asyncio.Semaphore(_MAX_BATCH_CONCURRENCY)

    async with httpx.AsyncClient(
        timeout=active_cfg.SARVAM_TRANSLATE_TIMEOUT_SECONDS,
        transport=transport,
    ) as client:
        async def _worker(raw_text: str, indices: List[int]) -> None:
            nonlocal cached_count, translated_count, failed_count, first_error
            async with sem:
                res = await translate_text(
                    text=raw_text,
                    source_language=src_code,
                    target_language=tgt_code,
                    cfg=active_cfg,
                    client=client,
                )
            if res.status in ("translated", "unchanged") and res.translated_text is not None:
                for i in indices:
                    results[i] = res.translated_text
                if res.cached:
                    cached_count += len(indices)
                elif res.status == "translated":
                    translated_count += len(indices)
            else:
                failed_count += len(indices)
                if first_error is None:
                    first_error = res.status

        await asyncio.gather(*(_worker(t, idxs) for t, idxs in unique_map.items()))

    status: BatchTranslationStatus
    if failed_count == 0:
        status = "translated" if (translated_count + cached_count) > 0 else "unchanged"
        msg = f"Translated {translated_count} item(s), {cached_count} served from cache."
    elif (translated_count + cached_count) > 0:
        status = "partial"
        msg = f"Translated {translated_count + cached_count} item(s), {failed_count} failed."
    else:
        status = first_error or "provider_unavailable"
        msg = _error_message(status)

    return TranslateBatchResponseData(
        status=status,
        translations=results,
        source_language_code=src_code,
        target_language_code=tgt_code,
        model_used=model,
        cached_count=cached_count,
        translated_count=translated_count,
        failed_count=failed_count,
        message=msg,
    )
