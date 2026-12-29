# KisanAI — Phase 5, Step 2: LLM-Powered Agricultural Advisory Implementation

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Default Provider State:** `LLM_PROVIDER=disabled` (no credentials configured, no live calls made)
- **Active Collection:** `kisanai_tomato_kb_safe_v2` (**8** chunks — **unchanged**)
- **Supported / Unsupported Classes:** `{0, 1, 4, 5, 7, 8}` / `{2, 3, 6, 9}` (**unchanged**)
- **Ready for Controlled Live Provider Testing?** **`YES`** *(once user configures their own API key in git-ignored `backend/.env`)*

> **Verification Scope Notice:** Real Google Gemini and Groq API behaviour has **NOT** been tested live in this step. All provider, fallback, error, safety, citation, and API checks were executed **100% offline** using `httpx.MockTransport` and fake providers.

---

## 1. Files Inspected
- `reports/phase5_step1_llm_architecture_plan.md`
- `backend/app/core/config.py`, `backend/.env.example`, `backend/requirements.txt`
- `backend/app/services/{advisory_service,retrieval_service,evidence_safety,evidence_promotion_gate,query_ood_service,prediction_uncertainty_service}.py`
- `backend/app/schemas/{advisory,retrieval,prediction,__init__}.py`
- `backend/app/api/__init__.py` & `backend/app/services/__init__.py`

## 2. Files Created (7)
- `backend/app/schemas/llm_advisory.py`
- `backend/app/services/llm_provider.py`
- `backend/app/services/llm_entry_guard.py`
- `backend/app/services/llm_prompts.py`
- `backend/app/services/llm_advisory_service.py`
- `backend/app/api/advise.py`
- `backend/tests/test_llm_advisory.py`
- *(plus this report: `reports/phase5_step2_llm_advisory_implementation.md`)*

## 3. Files Modified (4 — Minimal)
- `backend/app/core/config.py` — added `LLM_PROVIDER` (`"disabled"` default), `LLM_MODEL`, `LLM_API_KEY`, `LLM_TIMEOUT_SECONDS`, `LLM_FALLBACK_ENABLED` (`False`), `LLM_FALLBACK_PROVIDER` (`"groq"`), `GROQ_API_KEY`, `GROQ_MODEL`.
- `backend/.env.example` — added placeholder settings only (zero real secrets).
- `backend/app/api/__init__.py` — registered `advise_router` under `/v1`.
- `backend/app/schemas/__init__.py` — exported new LLM advisory schemas.

*(Zero changes to EfficientNet-B0, `evidence_safety.py`, `retrieval_service.py`, `advisory_service.py`, Step 2/3/4/5 services, ChromaDB collections, or existing tests/endpoints.)*

## 4. Provider Interface Implementation (`llm_provider.py`)
- Abstract async `LLMProvider` interface returning `LLMRawResult(raw_text, provider, model, latency_ms)`.
- Implementations: **`DisabledLLMProvider`** (default), **`GeminiLLMProvider`** (`httpx.AsyncClient`, API key passed strictly via `x-goog-api-key` header — never in query URLs!), **`GroqLLMProvider`** (OpenAI-compatible `/openai/v1/chat/completions`, Bearer header, JSON mode).
- Zero new SDK dependencies installed (reuses `httpx==0.29.0`).
- Configurable model names and timeouts (`LLM_TIMEOUT_SECONDS=20.0`).
- Explicit fallback only: `invoke_with_optional_fallback()` falls back **only** when `LLM_FALLBACK_ENABLED=True` and a distinct fallback provider is configured — zero silent switching.
- Zero credentials logged or included in exceptions.

## 5. Central LLM Entry Guard (`llm_entry_guard.py`)
Pure fail-closed boundary (`evaluate_llm_entry_guard()`):
1. Provider must be enabled (`LLM_PROVIDER != "disabled"`).
2. `retrieval.collection_name` must equal **`kisanai_tomato_kb_safe_v2`**.
3. `retrieval.evidence_status == "sufficient"` and `len(retrieval.results) > 0`.
4. `retrieval.query_intent_status == "in_domain"`.
5. Zero quarantined unsafe chunk IDs (loaded from `quarantine_manifest_v2.json`).
6. Zero unapproved candidate IDs (loaded from `data/documents/candidates/*.json`).
7. Non-empty `source_id` and `section_or_page` provenance on every chunk.
8. Any disease-specific `class_index` must belong to `{0, 1, 4, 5, 7, 8}`.
9. For image-based flow: `prediction.uncertainty.status == "accepted"` AND `supported_class is True`.

Failed checks return `abstained_entry_guard` (or `llm_disabled`) with `llm_called=False`, preserving existing `prediction` and `retrieval` objects.

## 6. Evidence-Only Prompt Implementation (`llm_prompts.py`)
- Immutable system prompt + JSON-fenced untrusted user payload (`farmer_question`, `preliminary_model_prediction`, `approved_evidence`, `factual_source_notes`).
- Strict field allowlist: passes only `chunk_id`, `source_id`, `source_title`, `section_or_page`, and `text` — reviewer-only metadata cannot enter prompts.
- Prohibits outside knowledge, chemical/dosage/spray-schedule invention, antibiotics, banned/restricted substances, lab-confirmation claims, calibrated-probability claims, and fabricated citations.
- Preserves the Early Blight p. 50 (`chk_092298e4b192222e`) source typo clarification without altering the chunk.

## 7. Structured Response Schema (`schemas/llm_advisory.py`)
Strict `ConfigDict(extra="forbid")` models separating:
- `disease_prediction: Optional[PredictionData]` (image flow only)
- `retrieval: RetrievalData` (approved chunks, intent, relevance, sufficiency)
- `advisory: Optional[LLMGeneratedAdvisory]` (strict LLM JSON output)
- `citations: List[AdvisoryCitation]` (verified server-side allowlist entries)
- `safety_validation: SafetyValidationSummary` (entry guard, `llm_called`, `provider_used`, `output_safety_passed`, `output_safety_indicators`, `citations_verified`, `dropped_invalid_citations`)
- `safety_notice: str`

## 8. Multilingual Handling (`en`, `hi`, `te`)
- Explicit `language` override (`"en" | "hi" | "te"`) or `"auto"` Unicode script-range detection (Telugu `\u0C00-\u0C7F`, Devanagari `\u0900-\u097F`, fallback `"en"`).
- Code-mixed queries containing Telugu/Devanagari default cleanly to that Indic script.
- Standard English disease names remain recognizable alongside localized explanations; active evidence is explicitly noted as English-only.

## 9. API Routes (`backend/app/api/advise.py`)
- **`POST /api/v1/advise`** — text-only `AdviseRequest` → reuses `retrieve_evidence()` (`run_in_threadpool`) → `generate_grounded_advisory(is_image_flow=False)`.
- **`POST /api/v1/analyze-and-advise`** — multipart image + optional `query`/`top_k`/`language` → reuses `analyze_leaf_image()` (`run_in_threadpool`, zero client `class_index` override) → `generate_grounded_advisory(is_image_flow=True)`.
- Existing routes (`/api/v1/predict`, `/api/v1/retrieve`, `/api/v1/analyze`) untouched.

## 10. Citation Validation
- Every `chunk_id` in `advisory.cited_chunk_ids` must match an exact supplied approved chunk ID.
- Grounded responses with missing (`[]`) or fabricated/unknown citation IDs are rejected safely (`status="abstained_llm_insufficient"`, `advisory=None`, `dropped_invalid_citations` recorded).

## 11. Output Safety Validation (`llm_advisory_service.py`)
Runs deterministic checks across **every farmer-visible generated text field** (`prediction_explanation`, `uncertainty_notice`, `advisory_summary`, `observed_symptoms`, `evidence_based_recommendations`, `precautions`, `unsupported_topics`):
- Reuses existing **`assess_text_safety()`** (chemicals, dosages, spray schedules, antibiotics, off-crop contamination).
- Additional multilingual risk patterns for Hindi/Telugu antibiotic & banned-chemical terms (without altering Phase 4's `evidence_safety.py`).
- Internal/reviewer-metadata leakage patterns (`quarantine_manifest`, `known_uncertainty`, `.pth`, `chroma_db`, `GEMINI_API_KEY`, etc.).
- Any failure returns `status="blocked_unsafe_output"`, `advisory=None`, `output_safety_passed=False` — unsafe text is never returned.

## 12. Provider Error Handling
Sanitized handling for: `LLM_PROVIDER=disabled`, missing/invalid credentials (`401`/`403`), rate limit (`429`), timeout, network/HTTP outages (`5xx`), malformed payloads, invalid JSON, and Pydantic schema violations (`extra="forbid"`). Never leaks keys, env vars, internal paths, stack traces, or raw provider text.

## 13. Automated Test Results *(100% Offline Mocked)*
Added **`backend/tests/test_llm_advisory.py`** (**9** test functions — **9/9 PASSED**):
- Disabled provider, mocked Gemini (verifying header-only auth, key absent from URL), mocked Groq (`200`, `429`, `401`, `500`, `ReadTimeout`, malformed JSON), explicit fallback enabled vs disabled.
- Entry guard blocking all 10 unsafe conditions (`insufficient`, `empty_index`, `out_of_domain`, `ambiguous`, unsupported text class `2`, `uncertain` & `abstained` image predictions, quarantined chunk, candidate chunk, wrong collection) + `llm_disabled`, proving `fake_p.calls == 0`.
- Output safety blocking banned chemicals, dosages, antibiotics, reviewer-metadata leaks, Hindi unsafe terms, and Telugu unsafe terms.
- Fabricated/missing citations, invalid JSON, extra schema key rejection, and Early Blight p. 50 prompt typo note without metadata leaks.
- EN/HI/TE detection, explicit override, code-mixed queries, and offline API tests for both `/api/v1/advise` and `/api/v1/analyze-and-advise`.

## 14. Complete Backend Regression Results
- **`pytest backend/tests -v`:** **`159 passed, 1 warning in 43.22s`** (`150` prior + `9` new).
- Pre-existing upstream warning only: `chromadb/telemetry/opentelemetry/__init__.py:128: DeprecationWarning: 'asyncio.iscoroutinefunction'`.

## 15. `pip check` Result
- **`No broken requirements found.`** (Zero packages installed.)

## 16. Confirmation: No External API Calls
- Zero live HTTP requests sent to Google Gemini, Groq, OpenAI, or BHASHINI; all HTTP tests used `httpx.MockTransport`.

## 17. Confirmation: No Secrets Created or Exposed
- `backend/.env` does **not** exist; only placeholder templates exist in `backend/.env.example`. Zero real keys present in code, tests, or reports.

## 18. Git Status
*(Live `git status` recorded after writing this report: branch `main`, HEAD `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`, zero staged files; all prior Phase 4 & 4.5 work preserved uncommitted.)*

## 19. Remaining Limitations
1. **Live Gemini / Groq integration NOT yet tested** (requires user-configured API key in git-ignored `backend/.env`).
2. Multilingual safety regexes are lightweight deterministic supplements — **not** complete semantic/regulatory verification across all Hindi/Telugu phrasings.
3. Active corpus remains **8** English-only chunks (`{2, 3, 6, 9}` unsupported; `0/29` candidates cleared).
4. Step 3 domain gate remains disabled and Step 4 uncertainty thresholds remain uncalibrated.

## 20. Ready for Controlled Provider Testing?
**`YES`** — the offline architecture, fail-closed central guard, schema/citation enforcement, multilingual routing, output safety checks, and `159/159` regression tests are complete. Proceed to controlled live Gemini/Groq smoke testing only after configuring `backend/.env` locally in a separate approved step.
