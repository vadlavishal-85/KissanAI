# KisanAI — Government Schemes Module Implementation Report

**Date:** 2026-12-28  
**Scope:** Official Central & Telangana farmer schemes explorer integrated directly into the existing KisanAI FastAPI backend and React + Vite + TypeScript frontend.

## 1. Architecture & Files Created / Updated

- **Verified Catalog:** [official_schemes.json](file:///e:/BTECH/sem3-even/GENAI/KissanAI/data/schemes/official_schemes.json) — 9 Central and Telangana schemes sourced from official government portals:
  1. `pm_kisan` — PM-KISAN (`https://pmkisan.gov.in/`)
  2. `pmfby` — PMFBY (`https://www.pmfby.gov.in/`)
  3. `kcc` — Kisan Credit Card (`https://www.myscheme.gov.in/`)
  4. `pm_kmy` — PM-KMY (`https://maandhan.in/`)
  5. `pmksy` — PMKSY (`https://pmksy.gov.in/`)
  6. `aif` — Agriculture Infrastructure Fund (`https://agriinfra.dac.gov.in/`)
  7. `soil_health_card` — Soil Health Card (`https://soilhealth.dac.gov.in/`)
  8. `tg_rythu_bharosa` — Telangana Rythu Bharosa (`https://rythubharosa.telangana.gov.in/`)
  9. `tg_rythu_bima` — Telangana Rythu Bima (`https://farmerswelfarecommission.telangana.gov.in/schemes`)
- **Backend Schemas:** [schemes.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/schemas/schemes.py)
- **Backend Service:** [schemes_service.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/services/schemes_service.py)
- **Backend Router:** [schemes.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/api/schemes.py) (registered under `/api/v1/schemes` and `/api/v1/schemes/{scheme_id}`)
- **Frontend Types & API:** [schemes.ts](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/types/schemes.ts), [apiClient.ts](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/services/apiClient.ts)
- **Frontend Page:** [SchemesPage.tsx](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/pages/SchemesPage.tsx) at route `/schemes`
- **Tests:** [test_schemes.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/tests/test_schemes.py), [schemes_and_market.test.tsx](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/test/schemes_and_market.test.tsx)

## 2. Features Delivered

- Search bar (multilingual + English official fields) with optional **Voice Search** (`useSpeechInput`).
- Government level chips (`All Levels`, `Central Govt`, `Telangana Govt`) and category dropdown filter.
- Clean responsive card grid showing level badge, category, official name, description, main benefit box, last-verified date, source name, `View Details` button, `Listen` TTS button, and external official portal link.
- Full details modal (`About`, `Eligibility`, `Required Documents`, `How to Apply`, `Source & Verification`, `Current Status`, `Application Deadline` honest notice).
- **Multilingual support (EN / HI / TE):** Official scheme names are preserved; Hindi and Telugu summaries include an explicit disclaimer banner and per-scheme `translation_note`.
- **Voice Readout:** Reuses existing browser `SpeechSynthesis` hook with Play / Pause / Resume / Stop controls.

## 3. Honesty & Isolation Guarantees

- Separate from the tomato disease RAG collection (`kisanai_tomato_kb_safe_v2` remains untouched with 8 chunks).
- `application_deadline` is strictly `null` where no fixed deadline applies — zero invented deadlines or unverified document promises.
- Works completely independently of Gemini (`LLM_PROVIDER=disabled`).
