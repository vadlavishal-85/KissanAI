"""Provider-independent async LLM adapters for KisanAI (Phase 5, Step 2).

Uses the already-installed `httpx` dependency (zero extra SDKs).
Security guarantees:
- Defaults to `LLM_PROVIDER='disabled'`.
- Never logs or includes API keys in URLs, headers dump, or exception messages.
- No silent provider switching: falls back to Groq ONLY when `LLM_FALLBACK_ENABLED=True`
  and explicitly configured.
"""

import logging
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import httpx

from ..core.config import settings

logger = logging.getLogger(__name__)


class LLMProviderError(RuntimeError):
    """Base sanitized error for LLM provider failures (never contains secrets)."""


class LLMDisabledError(LLMProviderError):
    """Raised when LLM advisory generation is disabled or unconfigured."""


class LLMAuthError(LLMProviderError):
    """Raised when a provider rejects missing or invalid credentials."""


class LLMRateLimitError(LLMProviderError):
    """Raised when a provider returns HTTP 429 rate limiting."""


class LLMTimeoutError(LLMProviderError):
    """Raised when a provider HTTP call times out."""


class LLMInvalidOutputError(LLMProviderError):
    """Raised when a provider returns empty or malformed JSON output."""


@dataclass(frozen=True)
class LLMRawResult:
    """Raw structured text output returned by a provider adapter."""

    raw_text: str
    provider: str
    model: str
    latency_ms: float


class LLMProvider(ABC):
    """Abstract async provider interface for evidence-grounded JSON generation."""

    provider_name: str = "abstract"

    @abstractmethod
    async def generate_json(self, system_prompt: str, user_prompt: str) -> LLMRawResult:
        """Generate a JSON string response for the supplied system and user prompts."""


class DisabledLLMProvider(LLMProvider):
    """Safe default provider when LLM integration is disabled."""

    provider_name = "disabled"

    async def generate_json(self, system_prompt: str, user_prompt: str) -> LLMRawResult:
        raise LLMDisabledError("LLM advisory generation is currently disabled.")


class GeminiLLMProvider(LLMProvider):
    """Async REST adapter for Google Gemini using `httpx` (key passed strictly via header)."""

    provider_name = "gemini"
    _BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        timeout_seconds: float = 20.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self.model = (model or "gemini-3.5-flash-lite").strip()
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    async def generate_json(self, system_prompt: str, user_prompt: str) -> LLMRawResult:
        if not self._api_key:
            raise LLMAuthError("Gemini API key is not configured.")

        url = f"{self._BASE_URL}/{self.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            logger.warning("Gemini provider request timed out after %.1fs.", self.timeout_seconds)
            raise LLMTimeoutError("Primary LLM provider timed out.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Gemini provider transport failure: %s", type(exc).__name__)
            raise LLMProviderError("Primary LLM provider is unreachable.") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code in (401, 403):
            logger.warning("Gemini provider rejected credentials (HTTP %d).", resp.status_code)
            raise LLMAuthError("Primary LLM provider rejected credentials.")
        if resp.status_code == 429:
            logger.warning("Gemini provider rate limited (HTTP 429).")
            raise LLMRateLimitError("Primary LLM provider rate limit reached.")
        if resp.status_code >= 400:
            logger.warning("Gemini provider returned HTTP %d.", resp.status_code)
            raise LLMProviderError(f"Primary LLM provider returned HTTP {resp.status_code}.")

        try:
            body = resp.json()
            candidates = body.get("candidates") or []
            parts = (candidates[0].get("content") or {}).get("parts") or []
            raw_text = str(parts[0].get("text", "")).strip()
        except Exception as exc:
            raise LLMInvalidOutputError("Primary LLM provider returned malformed payload.") from exc

        if not raw_text:
            raise LLMInvalidOutputError("Primary LLM provider returned empty output.")

        return LLMRawResult(
            raw_text=raw_text,
            provider=self.provider_name,
            model=self.model,
            latency_ms=latency_ms,
        )


class GroqLLMProvider(LLMProvider):
    """Async OpenAI-compatible REST adapter for Groq using `httpx`."""

    provider_name = "groq"
    _ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        timeout_seconds: float = 20.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self.model = (model or "llama-3.3-70b-versatile").strip()
        self.timeout_seconds = timeout_seconds
        self._transport = transport

    async def generate_json(self, system_prompt: str, user_prompt: str) -> LLMRawResult:
        if not self._api_key:
            raise LLMAuthError("Groq API key is not configured.")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.post(self._ENDPOINT, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            logger.warning("Groq provider request timed out after %.1fs.", self.timeout_seconds)
            raise LLMTimeoutError("Fallback LLM provider timed out.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Groq provider transport failure: %s", type(exc).__name__)
            raise LLMProviderError("Fallback LLM provider is unreachable.") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if resp.status_code in (401, 403):
            logger.warning("Groq provider rejected credentials (HTTP %d).", resp.status_code)
            raise LLMAuthError("Fallback LLM provider rejected credentials.")
        if resp.status_code == 429:
            logger.warning("Groq provider rate limited (HTTP 429).")
            raise LLMRateLimitError("Fallback LLM provider rate limit reached.")
        if resp.status_code >= 400:
            logger.warning("Groq provider returned HTTP %d.", resp.status_code)
            raise LLMProviderError(f"Fallback LLM provider returned HTTP {resp.status_code}.")

        try:
            body = resp.json()
            choices = body.get("choices") or []
            raw_text = str((choices[0].get("message") or {}).get("content", "")).strip()
        except Exception as exc:
            raise LLMInvalidOutputError("Fallback LLM provider returned malformed payload.") from exc

        if not raw_text:
            raise LLMInvalidOutputError("Fallback LLM provider returned empty output.")

        return LLMRawResult(
            raw_text=raw_text,
            provider=self.provider_name,
            model=self.model,
            latency_ms=latency_ms,
        )


def _build_provider_by_name(name: str, is_fallback: bool = False) -> LLMProvider:
    norm = (name or "disabled").strip().lower()
    if norm == "disabled":
        return DisabledLLMProvider()
    if norm == "gemini":
        key = settings.GEMINI_API_KEY if is_fallback else (settings.LLM_API_KEY or settings.GEMINI_API_KEY)
        return GeminiLLMProvider(
            api_key=key,
            model=settings.LLM_MODEL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    if norm == "groq":
        key = settings.GROQ_API_KEY if is_fallback else (settings.LLM_API_KEY or settings.GROQ_API_KEY)
        return GroqLLMProvider(
            api_key=key,
            model=settings.GROQ_MODEL,
            timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
        )
    logger.warning("Unknown LLM provider '%s'; returning DisabledLLMProvider.", norm)
    return DisabledLLMProvider()


_provider_lock = threading.Lock()
_override_provider: Optional[LLMProvider] = None
_override_fallback: Optional[LLMProvider] = None


def get_llm_provider() -> LLMProvider:
    """Return configured primary LLMProvider (or injected test override)."""
    with _provider_lock:
        if _override_provider is not None:
            return _override_provider
    return _build_provider_by_name(settings.LLM_PROVIDER, is_fallback=False)


def get_fallback_llm_provider() -> Optional[LLMProvider]:
    """Return fallback provider ONLY when explicitly enabled in configuration."""
    with _provider_lock:
        if _override_fallback is not None:
            return _override_fallback
    if not settings.LLM_FALLBACK_ENABLED:
        return None
    fb_name = (settings.LLM_FALLBACK_PROVIDER or "").strip().lower()
    primary_name = (settings.LLM_PROVIDER or "").strip().lower()
    if not fb_name or fb_name == "disabled" or fb_name == primary_name:
        return None
    return _build_provider_by_name(fb_name, is_fallback=True)


def set_llm_provider(
    provider: Optional[LLMProvider],
    fallback: Optional[LLMProvider] = None,
) -> None:
    """Override primary and optional fallback providers (intended for offline testing)."""
    global _override_provider, _override_fallback
    with _provider_lock:
        _override_provider = provider
        _override_fallback = fallback


def reset_llm_provider() -> None:
    """Clear injected provider overrides."""
    set_llm_provider(None, None)


def is_llm_enabled(provider: Optional[LLMProvider] = None) -> bool:
    """Return True when an active non-disabled provider is selected."""
    if provider is not None:
        return not isinstance(provider, DisabledLLMProvider) and provider.provider_name != "disabled"
    with _provider_lock:
        if _override_provider is not None:
            return (
                not isinstance(_override_provider, DisabledLLMProvider)
                and _override_provider.provider_name != "disabled"
            )
    return (settings.LLM_PROVIDER or "disabled").strip().lower() != "disabled"


async def invoke_with_optional_fallback(
    system_prompt: str,
    user_prompt: str,
    primary: Optional[LLMProvider] = None,
    fallback: Optional[LLMProvider] = None,
) -> LLMRawResult:
    """Call primary provider; fall back to secondary ONLY when explicitly enabled."""
    active_primary = primary if primary is not None else get_llm_provider()
    try:
        return await active_primary.generate_json(system_prompt=system_prompt, user_prompt=user_prompt)
    except LLMDisabledError:
        raise
    except LLMProviderError as primary_exc:
        active_fallback = fallback if fallback is not None else get_fallback_llm_provider()
        if active_fallback is None or not settings.LLM_FALLBACK_ENABLED:
            raise
        logger.warning(
            "Primary LLM provider '%s' failed (%s); trying explicitly enabled fallback '%s'.",
            active_primary.provider_name,
            type(primary_exc).__name__,
            active_fallback.provider_name,
        )
        return await active_fallback.generate_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
