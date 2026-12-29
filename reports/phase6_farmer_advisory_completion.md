# KisanAI — Phase 6: Farmer-Facing Disease Detection, Evidence-Based Advisory & Local Demo Account Report

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Status:** **COMPLETE — BACKEND (`164 passed`), FRONTEND (`31 passed`), `pip check` CLEAN, LIVE `evidence_advisory` VERIFIED, DEMO ACCOUNT WORKING**

---

## 1. Problems Discovered
1. **Website looked broken when Gemini was disabled:** Farmers saw raw `"LLM Advisory Disabled"` and empty advisory panels even when `kisanai_tomato_kb_safe_v2` returned verified agricultural chunks.
2. **Confusing raw engineering terms:** UI exposed internal states (`unsupported_class`, `llm_disabled`, `entry_guard_passed`, `normalized_entropy`) prominently to farmers.
3. **Healthy class (`9`) mispresented:** Previously treated identically to unsupported disease classes (`unsupported_class`).
4. **No direct demo entry on `/login`:** Evaluators could not click directly into `/dashboard` without backend auth routes.
5. **Multi-disease PDF pages needed scoping:** Raw NIPHM chunks contain sibling diseases on the same PDF page (e.g., Bacterial wilt on p.51, Mosaic on p.52, TSWV on p.53).

## 2. Root Causes
- `llm_advisory_service.py` returned `advisory=None` and `citations=[]` whenever `LLM_PROVIDER=disabled` or provider failed — with no deterministic evidence-only fallback.
- `ResultsPage.tsx`, `DetectPage.tsx`, and `AskPage.tsx` rendered technical `SafetyValidationSummary` and raw `analysis_status` codes directly instead of farmer-friendly sections.
- Class `9` (`Healthy`) shared the same unsupported-class branch as disease classes `{2, 3, 6}`.
- No isolated local demo session context existed on the frontend.

## 3. Files Created and Modified
### Created
- `backend/app/services/evidence_advisory_builder.py` — Deterministic, safe, multi-disease-scoped structured advisory builder reading strictly from approved `safe_v2` chunks.
- `backend/tests/test_evidence_advisory_builder.py` — 5 backend tests covering scoping, unsafe-line stripping, Healthy/unsupported handling, Gemini-disabled & timeout fallbacks, and tainted-evidence rejection.
- `frontend/src/context/DemoAuthContext.tsx` — Isolated local-dev demo session (`KisanAI Demo User`, `demo@kisanai.local`, `Account type: Demo`, `Role: Farmer`).
- `frontend/src/components/FarmerAdvisoryView.tsx` — 8-section farmer-friendly results & advisory component with collapsible technical details.
- `frontend/src/test/demo_and_advisory.test.tsx` — 5 frontend tests for demo login/redirect/refresh/logout, Healthy class wording, evidence fallback, and unsupported diseases.
- `reports/phase6_farmer_advisory_completion.md` — This report.

### Modified (minimal & surgical)
- `backend/app/schemas/llm_advisory.py` — Added optional `evidence_advisory: Optional[DeterministicEvidenceAdvisory] = None` (backward compatible).
- `backend/app/services/llm_advisory_service.py` — Attached deterministic `evidence_advisory` fallback on `llm_disabled`, `provider_unavailable`, and safe `advisory_generated` paths; explicitly blocks fallback generation on tainted/quarantined/candidate/non-production/OOD reasons.
- `frontend/src/types/api.ts` — Added `DeterministicEvidenceAdvisory` TypeScript mirror.
- `frontend/src/i18n/translations.ts` — Added EN, HI, and TE translations for all 8 section headings, Healthy wording, unsupported-disease wording, Logout, and honest English-excerpt labels.
- `frontend/src/pages/LoginPage.tsx` — Preserved approved split design and added green-and-white **"Demo Account"** section (`"Explore KisanAI using our demo account."`, **`"Login as Demo"`** button). Normal email/password login remains honest.
- `frontend/src/App.tsx` — Wrapped app in `DemoAuthProvider` and redirected unauthenticated visitors on `/dashboard`, `/detect`, `/results`, `/ask`, `/about` to `/login`.
- `frontend/src/components/Navbar.tsx` — Added working **`Logout`** button returning to `/login` (language selector preserved).
- `frontend/src/pages/ResultsPage.tsx`, `DetectPage.tsx`, `AskPage.tsx` — Wired `FarmerAdvisoryView` for farmer-friendly 8-section rendering.
- `frontend/src/test/app.test.tsx`, `login.test.tsx`, `integration.test.tsx` — Wrapped renders in `DemoAuthProvider` and aligned wording assertions.

## 4. Disease-Wise Evidence Coverage (`kisanai_tomato_kb_safe_v2`, 8 Approved Chunks)
| Class | Official Class | Symptoms | Causes / Vector | Survival & Spread | Favourable Conditions | Non-Chemical Precautions / Mgmt | KB Status |
|---:|---|---|---|---|---|---|---|
| 0 | Bacterial Spot | Yes (p.51) | Bacteria | Yes (p.51) | Yes (p.51) | Missing in `safe_v2` (NIPHM ref p.15) | Supported |
| 1 | Early Blight | Yes (p.50, source typo noted) | Fungus | Yes (p.50) | Yes (p.50) | Missing in `safe_v2` (NIPHM ref p.15) | Supported |
| 2 | Late Blight | No | No | No | No | No | Unsupported (abstains) |
| 3 | Leaf Mold | No | No | No | No | No | Unsupported (abstains) |
| 4 | Septoria Leaf Spot | Yes (p.49) | Fungus | Yes (p.49) | Yes (p.49) | Missing in `safe_v2` (NIPHM ref p.17) | Supported |
| 5 | Spider Mites | Yes (p.44) | Red spider mites | Partial (biology p.43) | Yes (p.44) | Natural enemies (p.44) | Supported |
| 6 | Target Spot | No | No | No | No | No | Unsupported (abstains) |
| 7 | TYLCV (Leaf Curl) | Yes (p.52) | Leaf curl virus / whitefly | Vector (p.43/52) | Yes (p.43/52) | Yellow sticky traps (p.22), natural enemies (p.43) | Supported |
| 8 | Tomato Mosaic Virus | Yes (p.52) | Virus | Yes (p.53) | Missing | Missing in `safe_v2` (NIPHM ref p.19) | Supported |
| 9 | Healthy | N/A | N/A | N/A | N/A | Visual-only; not verified in KB | Special visual-only handling |

*(Zero candidate or quarantined chunks were promoted into `safe_v2`.)*

## 5. Features Implemented
- **8-section farmer-friendly Results & Advisory view** (`1. Disease Identification`, `2. What are the Symptoms?`, `3. Why Does This Disease Occur?`, `4. How Does It Spread?`, `5. What Precautions Should I Take?`, `6. Recommended Safe Management`, `7. Supporting Agricultural Evidence`, `8. Important Safety Information`).
- Technical details (`entry_guard_passed`, `llm_called`, `status`, `dropped_invalid_citations`, etc.) tucked cleanly inside a collapsible `<details>` reviewer block.
- **Deterministic evidence fallback** verified live without Gemini API key.
- **Special Healthy class (`9`) handling:** Displays `"The model prediction indicates a healthy-looking tomato leaf."` with honest disclaimer that it does not prove the plant is disease-free and is not verified by the KB.
- **Unsupported disease classes (`{2, 3, 6}`):** Honest explanation + expert escalation, zero invented treatments.
- **Working Local Demo Account:** `KisanAI Demo User` (`demo@kisanai.local`, `Demo`, `Farmer`), persists across refresh via `localStorage`, local/dev-restricted, working `Logout`, protected routes redirect to `/login`.

## 6. Live API Verification (`evidence_advisory` — Gemini Disabled)
| Test | `status` | `evidence_advisory.mode` | `sym` | `causes` | `spread` | `cond` | `prec` | `cites` |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `BS_0` (Bacterial Spot) | `llm_disabled` | `evidence_fallback` | 8 | 1 | 2 | 2 | 0 | 1 |
| `EB_1` (Early Blight) | `llm_disabled` | `evidence_fallback` | 8 | 1 | 2 | 1 | 0 | 1 |
| `TYLCV_7` (Leaf Curl) | `llm_disabled` | `evidence_fallback` | 7 | 1 | 0 | 2 | 1 | 3 |
| `LB_2` (Late Blight) | `llm_disabled` | `unsupported_disease` | 0 | 0 | 0 | 0 | 0 | 0 |
| `HEALTHY_9` (Healthy) | `llm_disabled` | `healthy_visual_only` | 0 | 0 | 0 | 0 | 0 | 0 |

## 7. Multilingual Verification
- All 8 section headings, Healthy wording, unsupported-disease wording, Logout button, and excerpt labels translated cleanly across **English (`en`)**, **Hindi (`hi`)**, and **Telugu (`te`)**.
- Original English source excerpts remain honestly labeled (`Original English source excerpt` / `मूल अंग्रेज़ी स्रोत अंश` / `అసలు ఇంగ్లీష్ మూల భాగం`) — zero fabricated translations.

## 8. Test Results
- **Backend `pytest backend\tests -q`:** **PASS — `164 passed, 1 warning in 28.41s`** (upstream `chromadb` deprecation warning).
- **`pip check`:** **PASS — `No broken requirements found.`**
- **Frontend `npm.cmd run typecheck`:** **PASS (`0` errors)**
- **Frontend `npm.cmd run build`:** **PASS (`3.18s`)**
- **Frontend `npm.cmd test`:** **PASS — `Test Files 4 passed (4), Tests 31 passed (31)`** (`demo_and_advisory.test.tsx`: `5`, `integration.test.tsx`: `8`, `login.test.tsx`: `6`, `app.test.tsx`: `12`).

## 9. Screenshots
- Updated login page with Demo Account section: `reports/phase6_complete_website_browser_audit/screenshots/login_with_demo.png` (`1,178,882` bytes, headless Microsoft Edge, `exit=0`).
- Prior 6-page screenshots remain in `reports/phase6_complete_website_browser_audit/screenshots/`.

## 10. Remaining Limitations
1. Real Gemini/Groq API generation remains **blocked** until you add credentials privately to git-ignored `backend/.env`.
2. Genuine labeled tomato-leaf photographs remain absent locally (`0` test images under `data/`), so real field-photo E2E testing remains **blocked**.
3. Interactive control of your already-open Edge window remains **blocked** (`DevToolsActivePort` absent).
4. Demo account is **strictly local-development only** — real production authentication/registration remains pending.
5. `safe_v2` currently holds 8 approved English-only chunks; management pages referenced inside NIPHM (p.15/17/19) and classes `{2, 3, 6, 9}` await governance-approved evidence.

## 11. Preservation & Git Status
- Zero changes to `models/kisanai_efficientnet_b0_experiment_c.pth`, official 10-class mapping, or `kisanai_tomato_kb_safe_v2`.
- Branch `main`, HEAD `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`, **zero staged files**. Nothing committed, pushed, reset, cleaned, or stashed.
- Both servers remain running: Frontend `http://127.0.0.1:4173/login` · Backend `http://127.0.0.1:8000` (`http://127.0.0.1:8000/docs`).
