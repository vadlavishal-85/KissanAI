# KisanAI — Phase 5, Step 3: Controlled Live LLM Provider Verification

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Final Verdict:** **`OFFLINE VERIFIED — LIVE TEST BLOCKED BY CONFIGURATION`**

> **Verification Distinction:** Zero real external HTTP requests were made to Google Gemini, Groq, OpenAI, or BHASHINI because no API credentials are configured in the environment. All provider/failure/safety validations reported below are **offline mocked tests** unless explicitly stated otherwise.

---

## 1. Initial Git Branch, HEAD, and Working-Tree Status
- **Branch:** `main`
- **HEAD:** `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd` (`feat: add RAG retrieval and unified analysis endpoint`)
- **Staged files:** None
- **Pre-existing uncommitted entries:** **55** (`17` modified + `38` untracked — all preserved untouched)

## 2. Files Inspected
- `backend/.env.example`, `.gitignore` (root `.gitignore:15:.env` ignores both `.env` and `backend/.env`)
- `backend/app/core/config.py`
- `backend/app/services/{llm_provider,llm_entry_guard,llm_prompts,llm_advisory_service,retrieval_service,evidence_safety}.py`
- `backend/app/schemas/llm_advisory.py` & `backend/app/api/advise.py`
- `backend/tests/test_llm_advisory.py`
- `reports/phase5_step1_llm_architecture_plan.md` & `reports/phase5_step2_llm_advisory_implementation.md`

## 3. `backend/.env` Existence
- `backend/.env` exists: **`False`** (not created automatically)
- Tracked env files (`git ls-files "*env*"`): **`backend/.env.example` only**
- Git ignore verification: `.gitignore:15:.env` covers both `backend/.env` and `.env`

## 4. Credential Presence Status *(Presence Only — Never Values)*
- `GEMINI_API_KEY`: **`missing`** (settings and OS environment)
- `GROQ_API_KEY`: **`missing`** (settings and OS environment)
- `LLM_API_KEY`: **`missing`**
- Static secret scan across `backend/app/**/*.py`: **`0` matches (`HARDCODED_SECRET_FILES: []`)**

## 5. Provider Configuration Verification (Offline)
All 7 configuration-loading checks passed without live calls:
- Active `LLM_PROVIDER`: **`disabled`** (`is_llm_enabled() == False`)
- `LLM_MODEL`: **`gemini-2.5-flash`**
- `GROQ_MODEL`: **`llama-3.3-70b-versatile`**
- `LLM_TIMEOUT_SECONDS`: **`20.0`**
- `LLM_FALLBACK_ENABLED`: **`False`** | `LLM_FALLBACK_PROVIDER`: **`groq`**
- `_build_provider_by_name("disabled")` → `DisabledLLMProvider` (`True`)
- `_build_provider_by_name("gemini")` → `GeminiLLMProvider` (`True`, HTTPS `True`, header-only `x-goog-api-key`)
- `_build_provider_by_name("groq")` → `GroqLLMProvider` (`True`, HTTPS `True`, Bearer header)
- `_build_provider_by_name("nonexistent_llm")` → safely returns `DisabledLLMProvider` (`True`)

## 6. Gemini Live Verification
- **Status:** **SKIPPED — BLOCKED BY MISSING CREDENTIALS**
- Reason: `backend/.env` does not exist, `GEMINI_API_KEY: missing`, and `LLM_PROVIDER` is `disabled`.
- **External requests made:** **`0`**

## 7. Groq Live Verification (Optional)
- **Status:** **SKIPPED — NOT CONFIGURED**
- Reason: `GROQ_API_KEY: missing`, and fallback remains disabled (`LLM_FALLBACK_ENABLED=False`).
- **External requests made:** **`0`**

## 8 & 9. End-to-End Live Advisory & Multilingual (EN / HI / TE) Verification
- **Status:** **BLOCKED — NO LIVE PROVIDER AVAILABLE**
- Real-provider generation for English, Hindi, and Telugu could **not** be executed.
- Offline mocked EN/HI/TE advisory tests passed inside `test_llm_advisory.py` (**not** a substitute for live provider quality verification).

## 10. Citation Validation Results *(Offline Mocked)*
- Valid citations matched against supplied chunk allowlist: **PASS** (`test_llm_advisory.py`)
- Fabricated citation (`chk_fake_999`) rejected & recorded in `dropped_invalid_citations`: **PASS**
- Missing citation (`[]`) rejected (`abstained_llm_insufficient`): **PASS**

## 11. Safety Validation Results *(Offline Mocked)*
- Banned chemical (`captafol`), dosage/spray interval (`2.5 g/L in 10 L of water twice at 10 days intervals`), antibiotic (`Streptocycline`), reviewer-metadata leak (`quarantine_manifest_v2.json`, `.pth`), Hindi unsafe term (`कैप्टाफॉल`), and Telugu unsafe term (`స్ట్రెప్టోసైక్లిన్ యాంటీబయాటిక్`) all returned `blocked_unsafe_output`, `advisory=None`, `output_safety_passed=False`.

## 12. Failure-Handling Results *(Offline Mocked)*
All verified in `test_llm_advisory.py` without sending invalid calls to any live endpoint:
- Disabled provider, missing/invalid credentials (`401`), rate limit (`429`), timeout (`ReadTimeout`), outage (`500`), malformed JSON, invalid Pydantic schema (`extra="forbid"`), fabricated/missing citations, unsafe text, internal metadata leak, unsupported disease class (`2`), insufficient/empty evidence, OOD/ambiguous query, and uncertain/abstained prediction.
- Fallback remains disabled unless explicitly enabled.

## 13. Full Backend Test Count
- **`pytest backend/tests -v`:** **`159 passed, 1 warning in 30.89s`**
- Pre-existing upstream warning only: `chromadb/telemetry/opentelemetry/__init__.py:128: DeprecationWarning: 'asyncio.iscoroutinefunction'`.
- Zero regressions across `/api/v1/predict`, `/api/v1/retrieve`, `/api/v1/analyze`, `/api/v1/advise`, and `/api/v1/analyze-and-advise`.

## 14. `pip check` Result
- **`No broken requirements found.`**

## 15. ChromaDB Collection & Model Checkpoint Integrity
| Collection | Count | Quarantined Overlap | Candidate Overlap | Safety Failures |
| --- | ---: | ---: | ---: | ---: |
| `kisanai_tomato_kb` *(retained)* | 128 | 10 | 0 | N/A |
| `kisanai_tomato_kb_curated_v1` *(retained)* | 18 | 10 | 0 | N/A |
| **`kisanai_tomato_kb_safe_v2` *(ACTIVE)*** | **8** | **0** | **0** | **0** |

- Active collection: `kisanai_tomato_kb_safe_v2`
- Supported classes: `[0, 1, 4, 5, 7, 8]` | Unsupported classes: `[2, 3, 6, 9]`
- EfficientNet-B0 checkpoint: exists (`True`), size **`16,391,653`** bytes (unchanged).

## 16. Warnings, Limitations, and Remaining Blockers
1. **Blocker for live verification:** `backend/.env` does not exist; neither `GEMINI_API_KEY` nor `GROQ_API_KEY` is configured in the environment.
2. Real Gemini/Groq latency, JSON-mode reliability, and Telugu/Hindi phrasing quality remain **unverified** until an authorized live run is performed.
3. All Phase 4/4.5 limitations remain: 8-chunk English-only corpus, `{2, 3, 6, 9}` unsupported, uncalibrated EfficientNet-B0 softmax/uncertainty, and disabled Step 3 domain classifier.

### How to Unblock Live Verification (User Action Only — Do NOT Paste Keys in Chat)
Copy `backend/.env.example` to git-ignored `backend/.env` locally, set `LLM_PROVIDER=gemini` and your own `GEMINI_API_KEY` (and optionally `GROQ_API_KEY`), then re-run a single controlled Phase 5 Step 3 verification prompt.

## 17. Final Readiness Verdict

**`OFFLINE VERIFIED — LIVE TEST BLOCKED BY CONFIGURATION`**

*(Zero production code changed, zero secrets created or exposed, zero external API calls made, nothing staged/committed/pushed.)*
