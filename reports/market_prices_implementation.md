# KisanAI — Live Agricultural Market Prices Implementation Report

**Date:** 2026-12-28  
**Scope:** Real-time AGMARKNET daily mandi price integration via the official Government Open Data Platform (`data.gov.in`) inside the existing KisanAI FastAPI backend and React + Vite + TypeScript frontend.

## 1. Official Data Source

- **Source:** AGMARKNET / Open Government Data Platform (`data.gov.in`)
- **Resource ID:** `9ef84268-d588-465a-a308-a864a43d0070`
- **Endpoint:** `https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070`
- **Standard Unit:** `INR per Quintal` (100 kg)
- **Authentication:** Free personal server-side API key (`DATA_GOV_IN_API_KEY`) loaded strictly inside FastAPI from git-ignored `backend/.env` (never sent to or stored in the browser, never logged).

## 2. Files Created / Updated

- **Config:** [config.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/core/config.py), [.env.example](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/.env.example)
- **Backend Schemas:** [market_prices.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/schemas/market_prices.py)
- **Backend Service:** [market_prices_service.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/services/market_prices_service.py)
- **Backend Router:** [market_prices.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/api/market_prices.py):
  - `GET /api/v1/market-prices`
  - `GET /api/v1/market-prices/filters`
  - `GET /api/v1/market-prices/compare`
  - `GET /api/v1/market-prices/history`
- **Frontend Types & API:** [market.ts](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/types/market.ts), [apiClient.ts](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/services/apiClient.ts)
- **Frontend Page:** [MarketPricesPage.tsx](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/pages/MarketPricesPage.tsx) at route `/market-prices`
- **Tests:** [test_market_prices.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/tests/test_market_prices.py), [schemes_and_market.test.tsx](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/test/schemes_and_market.test.tsx)

## 3. Features & Reliability Safeguards

- Default filters: **Telangana + Tomato** (supports all major Indian states, commodities, district, market, and variety filters).
- 3 summary cards: **Minimum Price**, **Maximum Price**, and **Median Modal Price** (computed strictly from returned official records, `—` when unavailable).
- Sortable, paginated daily mandi table with compare checkboxes.
- Clean inline SVG **Multi-Market Modal Price Comparison** bar chart with transport/commission/hamali disclaimer.
- **Historical Price Trend (7 / 30 days):** Renders a real SVG line chart only when at least 2 distinct real `arrival_date` entries are returned; otherwise honestly displays `historical_unavailable` (zero synthetic curves).
- **Resilience:** Async `httpx` client with timeout, 2 retries on transient errors, and in-memory TTL cache (`MARKET_PRICES_CACHE_TTL_SECONDS`, default `900s`). Stale fallback responses are explicitly marked `status: "cached_fallback"` and `is_cached: true` with original `arrival_date`.
- **Voice Summary:** Reuses `useSpeechSynthesis` (EN / HI / TE) to read the current market summary aloud.

## 4. Current Live Environment Status

- `backend/.env` is not present locally yet, so `DATA_GOV_IN_API_KEY` is blank.
- The live endpoint honestly returns `status: "api_key_missing"` with `records: []` and displays clear setup instructions on `/market-prices`.
- **To activate live mandi prices:** register for a free personal key at `https://data.gov.in/`, add `DATA_GOV_IN_API_KEY=<your_key>` to `backend/.env`, and restart FastAPI.
