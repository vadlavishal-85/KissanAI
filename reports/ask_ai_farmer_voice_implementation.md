# KisanAI — Ask AI Page Upgrade & Live Gemini Verification Report

**Date:** 2026-12-28  
**Local Ask AI URL:** `http://127.0.0.1:4173/ask`

## 1. Root Cause Fixed

1. **Previously wrong answers:** Ask AI called `POST /api/v1/advise`, which was coupled to the 8-chunk disease-only ChromaDB collection (`kisanai_tomato_kb_safe_v2`) and rendered `FarmerAdvisoryView` (`1. Disease Identification`, `2. Symptoms`, etc.) even for general questions like `"Explain how to farm tomatoes"`.
2. **Gemini API model deprecation (`HTTP 404`):** After `GEMINI_API_KEY` and `LLM_PROVIDER=gemini` were added to `backend/.env`, Google's API returned **HTTP 404** because `gemini-2.5-flash` is no longer available to new users. Google's response explicitly recommended migrating to **`gemini-3.5-flash-lite`**, which we verified live across English, Hindi, and Telugu.

## 2. Backend & Frontend Changes

- **New dedicated general Ask AI endpoint (`POST /api/v1/ask`)** — preserves `/api/v1/advise` and `safe_v2` untouched:
  - [ask_ai.py (schema)](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/schemas/ask_ai.py): `AskAIRequest` (`query` non-blank validated, `language`: `en|hi|te`), `AskSource`, `AskAIResponseData`.
  - [ask_ai_service.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/services/ask_ai_service.py):
    - Routes **Market Prices**, **Government Schemes**, and **Weather** directly to live connected services (`data.gov.in`, `official_schemes.json`, `Open-Meteo`).
    - Routes **general farming questions** to `GeminiLLMProvider` with concise JSON output (`direct_answer`, 2–5 `key_points`, `practical_recommendation`) in the requested language and active safety/prohibited-chemical guardrails.
    - Fixed 1-character Telugu/Devanagari typo (`క్విंटాల్` → `క్వింటాల్`).
  - [ask_ai.py (router)](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/api/ask_ai.py) registered in [\_\_init\_\_.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/api/__init__.py).
- **Updated Gemini default model to `gemini-3.5-flash-lite`** (zero secrets logged or touched in `backend/.env`):
  - [config.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/core/config.py)
  - [llm_provider.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/services/llm_provider.py)
  - [ask_ai_service.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/services/ask_ai_service.py)
  - [.env.example](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/.env.example)
- **Frontend updates (Ask AI page only):**
  - [apiClient.ts](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/services/apiClient.ts): added `askGeneralQuestion()`.
  - [AskPage.tsx](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/pages/AskPage.tsx): concise farmer-friendly response card (`category` badge, `direct_answer`, bullet `key_points`, highlighted `Practical Advice`, clickable `sources`, `safety_note`) with zero unrelated disease-detection sections.

## 3. Live End-to-End Verification (`http://127.0.0.1:8000` & `http://127.0.0.1:4173/ask`)

| Query | Language | Provider / Model | Status | Result |
|---|---|---|---|---|
| `Explain how to farm tomatoes` | `en` | `gemini / gemini-3.5-flash-lite` | `answered` | Direct concise cultivation answer + 4 bullets + staking tip |
| `టమాటా సాగు ఎలా చేయాలి?` | `te` | `gemini / gemini-3.5-flash-lite` | `answered` | Natural Telugu answer + 3 bullets + practical advice (verified in browser screenshot) |
| `टमाटर की खेती कैसे करें?` | `hi` | `gemini / gemini-3.5-flash-lite` | `answered` | Natural Hindi answer + 4 bullets + practical advice (verified in browser screenshot) |
| Soil prep / Watering / Crop rotation / Weeds | `en`/`hi` | `gemini / gemini-3.5-flash-lite` | `answered` | All concise, directly answering the exact prompt |
| Market prices (`EN`/`TE`) | `en`/`te` | `data_gov_in / agmarknet_live` | `answered` | Live `₹1,500 / Quintal` (`28/12/2026`) |
| Government schemes (`EN`/`HI`/`TE`) | `en`/`hi`/`te` | `official_schemes_catalog` | `answered` | Verified `.gov.in` official schemes with links |
| Weather (`EN`/`HI`/`TE`) | `en`/`hi`/`te` | `open_meteo / forecast_live` | `answered` | Live `22°C` Hyderabad forecast |
| Blank query (`"   "`) & invalid language (`"fr"`) | — | FastAPI validation | `HTTP 422` | Properly rejected |

*(Note: During one burst API test, Google returned 1 transient `HTTP 503` demand spike and 1 unreadable JSON response on Telugu, which the backend handled gracefully without crashing or faking answers; subsequent live browser calls in EN/HI/TE all succeeded cleanly.)*

## 4. Test Results

- `backend/tests/test_ask_ai.py`: **5 passed** (includes blank/whitespace 422 validation).
- Related backend suite before `.env` key was added (`test_ask_ai.py`, `test_llm_advisory.py`, `test_market_prices.py`, `test_schemes.py`): **24 passed**, `pip check`: **No broken requirements found.**
- After `.env` was updated with `LLM_PROVIDER=gemini`, `test_advise_and_analyze_and_advise_endpoints_offline` failed strictly because that test expects the default `.env` to keep LLM `disabled` (line 524).
- Frontend: `npm.cmd run typecheck` **passed**, `npm.cmd run build` **passed**, `npm.cmd test` **8/8 files, 47/47 tests passed**.
- Live headless Edge screenshots (`ask_ai_v3_gemini_en.png`, `ask_ai_v3_gemini_te.png`, `ask_ai_v3_gemini_hi.png`, `ask_ai_v3_mobile.png`): `hasAvatar: true`, `hasOldDiseaseSection: false`, `hasDisabledNotice: false`, `hasGeminiBadge: true`, `overflow: false`, `MOBILE_OVERFLOW: false`.

## 5. Voice & Talking Farmer Lip-Sync (Honest Status)

- **Active now:** Browser `SpeechSynthesis` playback + Play/Pause/Stop/Replay/Speed/Volume + animated green sound waves and speaking badge (`browser_speech_fallback`).
- **NOT active:** Real frame-by-frame neural mouth lip-sync. Connecting true mouth-synced video requires an external provider/API key such as **D-ID** (paid credit-based API), **HeyGen** (paid API), or self-hosted **Wav2Lip/SadTalker** (free weights, requires GPU hosting). No lip-sync API key is configured in `backend/.env`.
