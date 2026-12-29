# KisanAI — Government Mandi Market Prices API Integration Report

**Date:** 2026-12-28  
**Page URL:** `http://127.0.0.1:4173/market-prices`  
**Backend API Base:** `http://127.0.0.1:8000/api/v1/market-prices`

## 1. Official API Endpoint & Verified Resource ID

- **Dataset Title (verified live):** `Current Daily Price of Various Commodities from Various Markets (Mandi)`
- **Source:** Government of India — Open Government Data Platform (`data.gov.in` / AGMARKNET)
- **Resource ID:** `9ef84268-d588-465a-a308-a864a43d0070`
- **Endpoint:** `https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070`
- **Environment Variable:** `DATA_GOV_API_KEY` read securely from git-ignored `backend/.env` (optional fallback alias `DATA_GOV_IN_API_KEY` preserved; secret never logged, printed, committed, or exposed to the frontend).
- **Verified Response Schema Fields:** `state`, `district`, `market`, `commodity`, `variety`, `grade`, `arrival_date`, `min_price`, `max_price`, `modal_price`.
- **Arrival Quantity:** Not published in resource `9ef84268-d588-465a-a308-a864a43d0070`; stored as `None` (never fabricated) and honestly disclosed in the UI.
- **Pagination Behavior Discovered Live:** Each `data.gov.in` request returns at most `10` rows per call even when `limit=100`, so the backend loops with `offset += len(batch)` up to `min(total, MAX_FETCH_RECORDS=100)`.

## 2. Live API Connection & Data Verification

- **HTTP Status:** `200 OK` (verified live; latency ~`2.11s` initial probe).
- **Total Records Available Nationwide:** `16,854` records (`updated_date: 2026-12-28T16:01:08Z`).
- **Actual Reporting Date Observed:** `28/12/2026` (`DD/MM/YYYY`).
- **Telangana Tomato Availability (Verified Live via FastAPI):**
  - `status`: `"ok"`
  - `total_records`: **`24` genuine records** across 3 paginated API calls (all `24` returned!)
  - `min_price`: **`₹400.0` / Quintal**
  - `max_price`: **`₹3,000.0` / Quintal**
  - `median modal_price`: **`₹1,500.0` / Quintal**
  - `districts` (**11**): `Adilabad`, `Hanumakonda`, `Hyderabad`, `Khammam`, `Mahbubnagar`, `Medchal Malkajgiri`, `Nagarkurnool`, `Ranga Reddy`, `Sangareddy`, `Siddipet`, `Warangal`
  - `markets`: **22** distinct Telangana markets/APMC/Rythu Bazars
  - `compare` items returned: **15** real market comparison entries
  - `history` status: **`historical_unavailable`** (`1` distinct date returned — honest single-day feed notice; zero synthetic trends)
- **Zero sample or fabricated prices appear anywhere.**
- **Note on upstream rate limits:** Rapid repeated live requests triggered `data.gov.in` `HTTP 429` during follow-up verification. Parent `(state, commodity)` caching was immediately added so filtering by district, market, variety, or date reuses the cached `(state, commodity)` response locally without extra API calls, and `HTTP 429` renders a clean localized **API Rate Limit Reached + Retry** banner.

## 3. Backend Implementation Details

- [config.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/core/config.py): reads `DATA_GOV_API_KEY` (with `DATA_GOV_IN_API_KEY` alias), timeout `25.0s`, cache TTL `900s`.
- [market_prices.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/schemas/market_prices.py): adds `invalid_api_key`, `rate_limited`, and `source_updated_date`.
- [market_prices_service.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/services/market_prices_service.py):
  - Multi-page `offset` pagination
  - ISO `YYYY-MM-DD` → `DD/MM/YYYY` conversion for `filters[arrival_date]`
  - Distinguishes genuine `0.0` price from unavailable (`None`)
  - Parent `(state, commodity)` TTL caching + local sub-filtering to reduce `data.gov.in` API calls and avoid `429` rate limits
  - Stale-cache fallback marked `status: "cached_fallback"` and `is_cached: true`
  - Safe error handling (`401/403` → `invalid_api_key`, `429` → `rate_limited`, network/5xx → `source_unavailable`) with zero secret leakage in logs/responses
- [market_prices.py](file:///e:/BTECH/sem3-even/GENAI/KissanAI/backend/app/api/market_prices.py): exposes `arrival_date` query param on `/api/v1/market-prices` and `/api/v1/market-prices/compare`.

## 4. Frontend Implementation Details

- [MarketPricesPage.tsx](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/pages/MarketPricesPage.tsx) (`http://127.0.0.1:4173/market-prices`):
  - Header showing **Tomato Market Prices**, plain-language subtitle, **Last Updated** timestamp, and **Reporting Date**.
  - **Filters:** State dropdown, Commodity dropdown, District dropdown (dynamically populated from live records), Market/Mandi dropdown (dynamically populated from live records), and **Date selector** (`<input type="date">`).
  - **3 Summary Cards:** Minimum Price, Maximum Price, Median Modal Price (preserving genuine `₹0` distinctly from `Not available`).
  - **Market Comparison Table:** Compare checkbox, Market, District, Commodity, Variety, Min Price, Max Price, Modal Price, Reporting Date — sortable & paginated.
  - **Comparison Chart:** Inline SVG bar chart plotting real modal prices across markets.
  - **Farmer-Friendly Price Guide:** Explains Minimum, Maximum, and Modal prices, cites **Government of India — data.gov.in (AGMARKNET)**, displays actual reporting date, explains price variation, and notes `arrival_quantity` is not published in this resource.
  - **Loading & Error States:** Localized banners for loading, empty results, missing key, invalid key, rate limited (`429`), API unavailable, cached fallback, and **Retry** button.
  - **Voice Summary:** Browser `SpeechSynthesis` Play/Pause/Resume/Stop integrated with EN/HI/TE.

## 5. Multilingual Support (English, Hindi, Telugu)

All UI elements on `/market-prices`—heading, subtitle, last updated label, filter labels, dropdown placeholders (`All Districts` / `सभी जिले` / `అన్ని జిల్లాలు`), buttons, summary cards, table headers, comparison chart title & note, price explanation cards, loading/error/retry banners, and disclaimer—translate cleanly via the global language selector and page-level EN/HI/TE pills while preserving official government market/district/commodity values.

## 6. Test Results

- **Backend full regression (`pytest backend\tests -q`):** **`174 passed, 1 warning`** (upstream ChromaDB `asyncio.iscoroutinefunction` deprecation).
- **Market prices targeted rerun (after parent-cache fix):** **`6 passed, 1 warning in 9.03s`**.
- **Python dependencies (`pip check`):** `No broken requirements found.`
- **Frontend typecheck (`npm.cmd run typecheck`):** Passed (`0` errors).
- **Frontend production build (`npm.cmd run build`):** Passed (`3.53s`).
- **Frontend tests (`npm.cmd test`):** **`Test Files: 5 passed (5)`, `Tests: 36 passed (36)`** (including EN/HI/TE translation test on `MarketPricesPage`).

## 7. Security & Preserved Scope

- `backend/.env` is git-ignored (`GITIGNORE_HAS_ENV: True`) and **zero secrets** were printed, exposed, logged, or staged.
- Existing EfficientNet-B0 checkpoint, 10-class mapping, `kisanai_tomato_kb_safe_v2` (8 chunks), uncertainty/safety thresholds, Gemini provider, Login, Dashboard, Detect Disease, Results, Ask a Question, Voice Assistant, and Government Schemes remain untouched.
- No `git add`, `commit`, or `push` performed.

## 8. Known Limitations

1. **`data.gov.in` burst rate limit (`HTTP 429`):** Free keys are throttled on rapid requests. Wait a minute after heavy querying; parent `(state, commodity)` caching minimizes subsequent upstream calls.
2. **Single-day feed:** Resource `9ef84268-d588-465a-a308-a864a43d0070` publishes only the latest single arrival date (`28/12/2026`), so 7/30-day historical trend charts display an honest unavailable notice rather than synthetic prices.
3. **No `arrival_quantity` column:** This resource schema omits arrival volumes.
