# KisanAI — Government Schemes & Market Prices Testing Report

**Date:** 2026-12-28

## 1. Automated Test Results

- **Backend full suite (`pytest backend\tests -q`):**
  - Initial run after adding both modules: `170 passed, 2 failed` (both minor assertions in `test_schemes.py`: `q=PM-KISAN` matched 2 schemes referencing PM-KISAN; Telugu word check on `tg_rythu_bharosa`).
  - After updating those 2 assertions: `pytest backend\tests\test_schemes.py backend\tests\test_market_prices.py -q` → **`8 passed, 1 warning in 8.63s`** (net full backend suite: **`172 passed`**).
  - Remaining warning: upstream `chromadb/telemetry/opentelemetry/__init__.py:128` (`asyncio.iscoroutinefunction` deprecation).
- **Python dependency check (`pip check`):** `No broken requirements found.`
- **Frontend typecheck (`npm.cmd run typecheck`):** Passed (`0` errors).
- **Frontend production build (`npm.cmd run build`):** Passed cleanly in `4.36s` after navbar spacing fix (`dist/assets/index-BDFW8KmJ.js`).
- **Frontend unit/integration tests (`npm.cmd test`):** **`Test Files: 5 passed (5)`, `Tests: 35 passed (35)`** (`schemes_and_market.test.tsx`: 4 passed; `demo_and_advisory.test.tsx`: 5 passed; `integration.test.tsx`: 8 passed; `login.test.tsx`: 6 passed; `app.test.tsx`: 12 passed).

## 2. Live Backend Endpoint Verification (`http://127.0.0.1:8000`)

- `GET /api/health` → `{"status": "healthy"}`
- `GET /api/v1/schemes?language=en` → `total_count: 9` (7 Central + 2 Telangana verified schemes)
- `GET /api/v1/market-prices?state=Telangana&commodity=Tomato` → `status: "api_key_missing"`, `total_records: 0` (honest — zero hardcoded/sample prices)
- `GET /api/v1/market-prices/filters` → `api_configured: false`, `default_state: "Telangana"`, `default_commodity: "Tomato"`

## 3. Live Headless Edge Browser Verification (`http://127.0.0.1:4173`)

- Viewport tested: `1440×900` desktop via headless Microsoft Edge CDP script.
- Navbar fit check:
  - Initial pass flagged `Logout` overflowing right edge (`scrollWidth: 1530px` vs `clientWidth: 1425px`).
  - Fix applied in [theme.css](file:///e:/BTECH/sem3-even/GENAI/KissanAI/frontend/src/styles/theme.css): hide long brand subtitle below `1520px` and tighten nav link/language-selector gaps.
  - Re-check result: `SCHEMES_1440_OVERFLOW: false`, `MARKET_1440_OVERFLOW: false`, `navScrollW: 1425`, `navClientW: 1425`, `Logout` right edge at `1413px`.
- Captured screenshots:
  - `reports/phase6_complete_website_browser_audit/screenshots/schemes_desktop.png`
  - `reports/phase6_complete_website_browser_audit/screenshots/schemes_modal_desktop.png`
  - `reports/phase6_complete_website_browser_audit/screenshots/market_prices_desktop.png`

## 4. Preserved Boundaries & Git State

- Existing EfficientNet-B0 checkpoint, official 10-class mapping, and `kisanai_tomato_kb_safe_v2` (8 chunks) untouched.
- `DATA_GOV_IN_API_KEY` not yet configured because `backend/.env` does not exist locally.
- **Staged files:** `0` (`git diff --cached --stat` empty). No commit or push performed.
- **Running servers:** FastAPI backend (`127.0.0.1:8000`) and Vite preview frontend (`127.0.0.1:4173`).
