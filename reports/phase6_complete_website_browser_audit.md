# KisanAI — Phase 6: Complete Website Audit, Gemini API Status & Edge Browser Verification

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Overall Website Readiness:** **PARTIALLY WORKING** *(Frontend, FastAPI backend, CORS, RAG retrieval, OOD/safety gates, and negative uploads are **WORKING**; interactive Edge DevTools session, genuine tomato-leaf image testing, and live Gemini API generation are **BLOCKED** by missing remote debugging port, test photos, and `backend/.env` API key.)*

---

## 1. Edge Browser Connection Status
- **Interactive open Microsoft Edge session:** **BLOCKED**
  - Microsoft Edge processes detected running (`12` processes), **but** `%LOCALAPPDATA%\Microsoft\Edge\User Data\DevToolsActivePort` does **not** exist (`False`).
  - Chrome `DevToolsActivePort` also absent (`False`).
  - Interactive DOM/network/console capture inside your already-open Edge window could not be attached.
- **Headless Microsoft Edge screenshot capture:** **WORKING**
  - All 6 pages captured cleanly at `1440×860` (`exit=0`) against the live Vite preview server (`http://127.0.0.1:4173`) connected to the live FastAPI backend (`http://127.0.0.1:8000`).

## 2. Six-Page Screenshots
Saved under `reports/phase6_complete_website_browser_audit/screenshots/`:
- `login.png` (`1,159,574` bytes) — `/login`
- `dashboard.png` (`591,299` bytes) — `/dashboard`
- `detect.png` (`94,976` bytes) — `/detect`
- `results.png` (`64,801` bytes) — `/results`
- `ask.png` (`77,177` bytes) — `/ask`
- `about.png` (`148,360` bytes) — `/about` (live green `Backend reachable (http://127.0.0.1:8000)`)

## 3. DOM Inspection Results
- Live SPA shell verification (`id="root"` present, HTTP `200`) across all 6 routes verified.
- Interactive DOM rendering, form inputs, buttons, error alerts, empty states, and route transitions verified via **26 passing Vitest tests** (`jsdom`).
- Interactive live DOM inspection inside your open Edge window: **BLOCKED** (missing `DevToolsActivePort`).

## 4. Console Errors
- **Vitest (`login.test.tsx`):** `0` `console.error` calls.
- **Headless Edge screenshot captures:** All 6 exited cleanly (`exit=0`) with zero frontend JS exceptions reported.
- **Interactive Edge DevTools console tab:** **BLOCKED** (missing `DevToolsActivePort`).

## 5. Network Requests
- **Live HTTP checks verified directly:**
  - `GET http://127.0.0.1:8000/api/health` → `200` (`{"status":"healthy","application":"KisanAI","version":"1.0.0"}`)
  - `GET http://127.0.0.1:4173/login` → `200`
  - `GET http://127.0.0.1:8000/docs` → `200`
  - `POST http://127.0.0.1:8000/api/v1/advise` (EN, HI, TE, OOD) → `200` with exact chunk metadata and safety payloads.
  - CORS header verified for `http://127.0.0.1:4173`.

## 6. Exact Reason Image Upload Was Not Showing RAG / LLM Results
Traced line-by-line across `advisory_service.py`, `retrieval_service.py`, `llm_entry_guard.py`, `DetectPage.tsx`, and `ResultsPage.tsx`:

1. **Why LLM advisory is NEVER shown:** `backend/.env` does **NOT** exist (`ENV_EXISTS=False`). Therefore `LLM_PROVIDER` defaults to `"disabled"`, so `llm_entry_guard.py` stops **before** calling Gemini (`llm_called=False`, `status="llm_disabled"`, `advisory=None`, `citations=[]`) even when RAG finds valid evidence chunks.
2. **Why RAG results can be empty after an image upload:**
   - **Wrong action button clicked:** `Predict Only` calls `POST /api/v1/predict` (intentionally skips RAG and LLM). Only `Analyze + Evidence` (`/api/v1/analyze`) and `Analyze & Get Advisory` (`/api/v1/analyze-and-advise`) run RAG.
   - **Pre-inference image quality gate (`HTTP 422`):** Blank/flat/solid, dark, overexposed, or blurry photos stop before EfficientNet, RAG, and LLM.
   - **Uncertainty gate (`advisory_service.py:106`):** If `uncertainty.status` is `"uncertain"` (`top1 < 0.45`, `margin < 0.12`, or `norm_entropy > 0.70`) or `"abstained"`, RAG is intentionally skipped (`results=[]`).
   - **Unsupported-class gate (`advisory_service.py:137`):** If the model predicts class `2` (Late Blight), `3` (Leaf Mold), `6` (Target Spot), or `9` (Healthy), RAG is intentionally skipped (`results=[]`).
   - **Optional query OOD gate:** If an optional off-topic query is typed, E5 OOD gating returns `0` chunks.
   - *(Note: When RAG DOES return chunks while LLM is disabled, `EvidenceCitations.tsx` displays `retrieval.results` directly — `citations` stays `[]` because no LLM output was generated.)*

## 7. Image Upload & Prediction Result
- **Upload validation & negative paths (`415`, `400`, `413`, `422`):** **WORKING** (verified live in Phase 5 Step 6).
- **EfficientNet-B0 checkpoint (`models/kisanai_efficientnet_b0_experiment_c.pth`):** **WORKING** (CUDA load verified, `SHA-256` unchanged).
- **Genuine tomato-leaf field-photo upload test in Edge:** **BLOCKED** (`0` genuine tomato-leaf test photos exist locally; AI-generated hero images were intentionally excluded).

## 8. RAG Retrieval Result (Verified Live — `kisanai_tomato_kb_safe_v2`, 8 Chunks)
| Query | Language | Intent | Evidence | Returned Chunks (ID, Page, Cosine Sim) | `llm_called` | Status |
|---|---|---|---|---|---|---|
| `early blight symptoms on tomato leaves` | `en` | `in_domain` | `sufficient` | `chk_092298e4b192222e` (p.50, `0.908`), `chk_41cc807cdc55f49f` (p.52, `0.891`), `chk_c4f6150ff08a1801` (p.49, `0.889`) | `False` | **WORKING** |
| `टमाटर की पत्तियों पर अर्ली ब्लाइट के लक्षण क्या हैं?` | `hi` | `in_domain` | `sufficient` | `chk_092298e4b192222e` (p.50, `0.804`), `chk_c4f6150ff08a1801` (p.49, `0.795`), `chk_41cc807cdc55f49f` (p.52, `0.788`) | `False` | **WORKING** |
| `టమాటా ఆకులపై ఎర్లీ బ్లైట్ లక్షణాలు ఏమిటి?` | `te` | `in_domain` | `sufficient` | `chk_092298e4b192222e` (p.50, `0.793`), `chk_da0ce08d9c438885` (p.44, `0.785`), `chk_c4f6150ff08a1801` (p.49, `0.784`) | `False` | **WORKING** |
| `How do I configure Kubernetes ingress?` | `en` | `out_of_domain` | `insufficient` | `[]` | `False` | **WORKING** |

## 9. Gemini API Configuration Status
- **`backend/.env` exists:** **`False`** (not created with fake credentials; per instructions, configuration paused so you can enter your key privately).
- **Exact contract verified from `backend/app/core/config.py`, `llm_provider.py`, and `backend/.env.example`:**
  ```env
  LLM_PROVIDER=gemini
  GEMINI_API_KEY=<paste_your_private_key_here>
  LLM_MODEL=gemini-2.5-flash
  LLM_TIMEOUT_SECONDS=20
  LLM_FALLBACK_ENABLED=false
  ```
- **Security note:** `GeminiLLMProvider` passes the key strictly in the `x-goog-api-key` HTTP header, never logs keys, and never sends keys to the frontend. After saving `backend/.env` privately, **restart the FastAPI backend on port `8000`** to load it.

## 10. Actual Gemini Response Test
- **Status:** **BLOCKED** — No API key configured in `backend/.env`. Zero live calls made to Google Gemini or Groq. Do **not** claim Gemini generation works until a real API key is entered privately and tested.

## 11. Safety Validation
- Fail-closed `llm_entry_guard.py`: **WORKING**
- `assess_text_safety()` + multilingual unsafe pattern filter + metadata leak filter: **WORKING** (verified via backend tests + frontend `SafetyValidationPanel`).
- Zero quarantined/candidate evidence overlap in `safe_v2`: **WORKING**
- Unsupported classes `{2, 3, 6, 9}` remain blocked: **WORKING**

## 12. Results Page Verification
- Verified `/results` displays separated sections:
  1. **Uploaded image thumbnail** *(added & fixed in this audit!)*
  2. Disease prediction & uncertainty status (`PredictionCard`)
  3. Top predictions (`top_predictions`)
  4. **Prediction limitations** *(added & fixed in this audit!)*
  5. Retrieved evidence & citations (`EvidenceCitations`)
  6. Conditional advisory (`AdvisorySections`)
  7. Safety validation (`SafetyValidationPanel`)
  8. Overall safety notice (`SafetyNotice`)

## 13. Bugs Discovered
1. **`ResultsPage.tsx` did not render the uploaded image thumbnail or the `Prediction Limitations` box** when navigating from `/detect` → `/results` (only passed `fileName`).
2. Previously fixed in Phase 5 Step 6: `AdvisorySections.tsx` masked `Out of Domain Question` badge under `LLM Advisory Disabled`.

## 14. Bugs Fixed
- Updated `frontend/src/pages/ResultsPage.tsx` to accept optional `file?: File`, safely create/revoke an object URL preview thumbnail, and render the `Prediction Limitations` card.
- Updated `frontend/src/pages/DetectPage.tsx` to pass `file: targetFile` into `ResultsRouteState` for all 3 workflows (`predict`, `analyze`, `analyze-and-advise`).
- Extended `frontend/src/test/integration.test.tsx` to assert both the uploaded image preview and `Prediction Limitations` render on `/results`.

## 15. Test Results
- **Frontend `npm.cmd run typecheck`:** **PASS (`0` errors)**
- **Frontend `npm.cmd run build`:** **PASS (`3.32s`)**
- **Frontend `npm.cmd test`:** **PASS — `Test Files 3 passed (3), Tests 26 passed (26)`**
- **Backend `pytest backend\tests -q`:** **PASS — `159 passed, 1 warning in 25.85s`** (upstream `chromadb` deprecation warning)
- **`pip check`:** **PASS (`No broken requirements found.`)**

## 16. Remaining Blockers
1. **Gemini API key not configured** (`backend/.env` absent → **BLOCKED** live Gemini generation and Free Tier eligibility check).
2. **Interactive Microsoft Edge remote debugging disabled** (`DevToolsActivePort` absent → **BLOCKED** attaching to your already-open Edge window).
3. **No genuine labeled tomato-leaf photographs in repo** (**BLOCKED** real-photo E2E image upload validation).
4. **No backend authentication routes** (**NOT TESTED** — login page honestly displays pending notices).

## 17. Localhost URLs (Both Servers Kept Running)
- Login: `http://127.0.0.1:4173/login`
- Dashboard: `http://127.0.0.1:4173/dashboard`
- Disease Detection: `http://127.0.0.1:4173/detect`
- Results: `http://127.0.0.1:4173/results`
- Ask a Question: `http://127.0.0.1:4173/ask`
- About: `http://127.0.0.1:4173/about`
- Backend API: `http://127.0.0.1:8000`
- Swagger Docs: `http://127.0.0.1:8000/docs`

## 18. Feature Status Summary
| Feature | Status |
|---|---|
| Frontend build, routing, EN/HI/TE UI | **WORKING** |
| Backend `/api/health`, CORS, Swagger | **WORKING** |
| EfficientNet-B0 checkpoint & load | **WORKING** |
| Live RAG retrieval (`safe_v2`, EN/HI/TE) & OOD gate | **WORKING** |
| Safety validation & fail-closed LLM guard | **WORKING** |
| Real tomato-leaf upload test | **BLOCKED** (no genuine test photo locally) |
| Live Gemini API advisory generation | **BLOCKED** (`backend/.env` missing) |
| Interactive open Edge DevTools control | **BLOCKED** (`DevToolsActivePort` missing) |
| Farmer authentication / registration | **NOT TESTED** (not implemented in backend) |
