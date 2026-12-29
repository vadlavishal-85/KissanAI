# KisanAI — Phase 5, Step 1: LLM Advisory Architecture, Provider Assessment & Safety Design

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System (KLH University, AI & DS, 2026–2027)
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Step Type:** **ARCHITECTURE PLANNING & ASSESSMENT ONLY** (zero production code modified, zero API calls, zero dependencies installed)
- **Active Collection:** `kisanai_tomato_kb_safe_v2` (**8** approved English-only chunks)
- **Supported / Unsupported Classes:** `{0, 1, 4, 5, 7, 8}` / `{2, 3, 6, 9}` *(unchanged)*

> **Legend Used Throughout:**
> - **[EXISTING — Verified]** — Confirmed directly in current source code or Phase 4.5 Step 6 audit.
> - **[PROPOSED — Phase 5 Step 2+]** — Planned design only; **NOT** yet implemented.

---

## 1. Current Architecture Assessment

### Verified Existing Capabilities **[EXISTING — Verified]**
- **Backend:** FastAPI app (`backend/app/main.py`) with standardized `APIResponse` / `ErrorResponse` envelopes and `run_in_threadpool` non-blocking execution on `POST /api/v1/predict`, `POST /api/v1/retrieve`, and `POST /api/v1/analyze`.
- **Vision & Quality:** EfficientNet-B0 (Experiment C, 10 official classes, `224×224`, checkpoint `models/kisanai_efficientnet_b0_experiment_c.pth`), Step 2 OpenCV/NumPy image-quality validation (`backend/app/services/image_quality_service.py`), Step 3 disabled-by-default domain-gate interface (`backend/app/services/image_domain_service.py`), and Step 4 single-pass prediction uncertainty (`backend/app/services/prediction_uncertainty_service.py`).
- **Retrieval & OOD:** Local-only `intfloat/multilingual-e5-small` (`384`-dim) embeddings (`backend/app/services/embedding_service.py`), ChromaDB `kisanai_tomato_kb_safe_v2` (`8` approved chunks, `backend/app/services/vector_store.py`), contrastive multilingual query-intent gate (`backend/app/services/query_ood_service.py`: `OOD_FAR = 1/36 (2.78%)` overall / `1/18 (5.56%)` held-out), and class-scoped retrieval (`backend/app/services/retrieval_service.py`).
- **Safety & Governance:** Deterministic chemical/antibiotic/dosage/off-crop filter (`backend/app/services/evidence_safety.py`) and 8-state promotion gate (`backend/app/services/evidence_promotion_gate.py`: `0/29` candidates approved).
- **Config & HTTP Client:** `GEMINI_API_KEY` placeholder exists at `backend/app/core/config.py:41` and `backend/.env.example:5`; `backend/.env` does **not** exist; **`httpx==0.29.0`** is already pinned in `backend/requirements.txt:18`.
- **Latest regression:** `150 passed, 1 warning in 34.79s`; `pip check` clean.
- **Hardware observed:** NVIDIA GeForce RTX 3050 Laptop GPU (`4.29 GB` VRAM, CUDA available).

### Existing Limitations That Phase 5 Must Respect **[EXISTING — Verified]**
1. Production evidence corpus contains only **8 English-only chunks** (`{2, 3, 6, 9}` unsupported; classes `0, 1, 4` have 1 chunk each).
2. Prediction uncertainty thresholds and softmax scores are **uncalibrated** (`0` local validation images).
3. Tomato/non-tomato domain classifier is **disabled** (`0` local training images).
4. One held-out Telugu lexical hard negative (`ood_te_12`, score `0.035665`) bypassed the Step 5 intent gate.
5. Zero Phase 4 candidate evidence records (`0/29`) are approved for production.

---

## 2. Existing Safeguards and Integration Points

| Existing Module (Verified Path) | Current Role **[EXISTING — Verified]** | Phase 5 Integration Point **[PROPOSED]** |
| --- | --- | --- |
| `backend/app/services/advisory_service.py` | Orchestrates image → quality → domain → prediction → uncertainty → class gate → query OOD → retrieval | Add optional advisory handoff *after* retrieval (`analyze_and_advise` or new `/api/v1/advise` route) |
| `backend/app/services/retrieval_service.py` | Runs upfront `{2,3,6,9}` gate, E5 embedding, contrastive OOD gate, ChromaDB `safe_v2` search | Reuse verbatim (no bypass); supplies `RetrievalData` + `query_intent_status` + `evidence_status` |
| `backend/app/services/evidence_safety.py` | Deterministic `assess_text_safety()` filter for chemicals, antibiotics, dosages, spray instructions, off-crop contamination | Reuse directly on **LLM-generated output** (`post-generation safety check`) |
| `backend/app/services/evidence_promotion_gate.py` | Governance rules for promoting candidate records | Keep separate; ensures zero unapproved/candidate records enter retrieval or prompts |
| `backend/app/services/prediction_uncertainty_service.py` | 3-state `accepted` / `uncertain` / `abstained` output | Central LLM entry guard checks `uncertainty.status == "accepted"` for image flows |
| `backend/app/services/query_ood_service.py` | 3-state `in_domain` / `out_of_domain` / `ambiguous` | Central LLM entry guard checks `query_intent_status == "in_domain"` |
| `backend/app/schemas/{prediction,retrieval,advisory}.py` | Structured Pydantic contracts | Keep existing schemas backward-compatible; add new LLM advisory schemas cleanly |
| `backend/app/core/config.py` & `backend/.env.example` | Runtime settings & placeholders | Add `LLM_*` settings (default `LLM_PROVIDER=disabled` until credentials configured) |
| `backend/app/api/__init__.py` | Aggregates `health`, `predict`, `retrieve`, `analyze` under `/api` and `/api/v1` | Register new `advise` router cleanly under `/api/v1` |

*(Note: `backend/app/services/advisory_service.py` was verified once; no duplicate path exists.)*

---

## 3. LLM Provider Comparison **[PROPOSED — Evaluation Only, Zero API Calls Made]**

| Criterion | Google Gemini API | Groq | OpenAI API | Ollama (Local) |
| --- | --- | --- | --- | --- |
| **Cost / Free Access** | Free tier available via Google AI Studio (rate-limited; no card initially for eligible regions) | Free tier available (rate-limited) | **Paid** (credit-based; no ongoing free tier) | Free (local hardware) |
| **Credentials Needed** | `GEMINI_API_KEY` (already stubbed in `config.py:41`) | `GROQ_API_KEY` | `OPENAI_API_KEY` | None (local daemon) |
| **Model Quality (RAG grounding)** | High (`gemini-2.5-flash` class, configurable) | High (`llama-3.3-70b-versatile` class, configurable) | Very high (`gpt-4o-mini` / `gpt-4o` class) | Moderate–low at 3B–4B Q4 (needed for `4.29 GB` VRAM) |
| **Telugu & Hindi Quality** | **Very strong** across Telugu & Hindi script/phrasing | Moderate–good Hindi; weaker Telugu phrasing than Gemini | Very strong | Weak–moderate Telugu at 3B–4B quantization |
| **Structured JSON Output** | Native `responseMimeType: application/json` + schema | JSON mode supported on major models | Native strict JSON schema | Best-effort grammar/JSON; higher parse-error rate on small models |
| **Latency** | Low–moderate (~0.5–2 s) | **Very low** (~0.2–0.8 s) | Low–moderate (~0.5–2 s) | Slow on CPU or VRAM-spilled 7B+; moderate for 3B on RTX 3050 |
| **Rate Limits & Reliability** | Moderate free-tier RPM/RPD caps; subject to quota | Generous burst, daily token caps | High (paid tier) | Unlimited locally; dependent on Ollama daemon uptime |
| **FastAPI Integration** | Direct REST via already-installed **`httpx==0.29.0`** | Direct OpenAI-compatible REST via **`httpx`** | Direct REST via **`httpx`** | Direct localhost REST via **`httpx`** |
| **Local Hardware Impact** | **0 VRAM / 0 RAM** | **0 VRAM / 0 RAM** | **0 VRAM / 0 RAM** | Competes directly with E5-small (`~470 MB`) + EfficientNet-B0 on **`4.29 GB` VRAM** |
| **Student Demo Suitability** | **Best overall** (strong EN/HI/TE + free tier + planned) | **Best backup** (fast demo fallback) | Good if credits available | Good for offline backup demo only |

*(No credentials, credits, or live quotas are assumed available.)*

---

## 4. Recommended Primary & Fallback Providers **[PROPOSED]**

- **Primary Provider:** **Google Gemini API** (configurable `LLM_MODEL`, accessed via `httpx` REST adapter — zero extra SDK required). Best combination of Telugu/Hindi quality, native structured JSON schema output, free academic/demo accessibility, and alignment with the existing `GEMINI_API_KEY` placeholder.
- **Optional Fallback Provider:** **Groq** (OpenAI-compatible REST adapter via `httpx`, configurable `GROQ_MODEL`). Activates *only* on transient primary outage/timeout/rate-limit (never bypasses entry guard or safety checks!).
- **Provider-Independent Interface:** `LLMProvider` ABC / Protocol returning structured JSON payloads + metadata (`provider`, `model`, `latency_ms`). Controlled by `LLM_PROVIDER` (`"disabled" | "gemini" | "groq" | "openai" | "ollama" | "mock"`). Default **`"disabled"`** until credentials are supplied.

---

## 5. Proposed End-to-End LLM Architecture **[PROPOSED]**

```text
Farmer Request (Image + Question  OR  Text-Only Question, target language: en|hi|te)
    │
    ▼
[EXISTING] Input & Format Validation (HTTP 400/413/415/422)
    │
    ├── (Image Flow Only) ─────────────────────────────────────────────┐
    │   [EXISTING] Step 2 Image-Quality Validation (HTTP 422)          │
    │   [EXISTING] Step 3 Domain Gate (disabled by default)            │
    │   [EXISTING] EfficientNet-B0 10-Class Inference                  │
    │   [EXISTING] Step 4 Prediction Uncertainty (accepted/unc/abs)    │
    │   [EXISTING] Disease-Class Support Gate ({0,1,4,5,7,8})          │
    └──────────────────────────────────────────────────────────────────┘
    │
    ▼
[EXISTING] Step 5 Multilingual Query OOD Gate (in_domain / out_of_domain / ambiguous)
    │
    ▼
[EXISTING] ChromaDB Retrieval on kisanai_tomato_kb_safe_v2 (sim >= 0.35, class-scoped)
    │
    ▼
[PROPOSED] Evidence Sufficiency & Production-Source Allowlist Check
    │  (verifies zero quarantined IDs, zero candidate IDs, strips reviewer-only fields)
    ▼
[PROPOSED] Central LLM Entry Guard (FAIL-CLOSED)
    ├── FAILS ──► Do NOT call LLM → Return safe structured abstention response
    │
    ▼ PASSES
[PROPOSED] Evidence-Only Prompt Builder (approved chunks + language instruction + citation IDs)
    │
    ▼
[PROPOSED] LLMProvider Adapter (Primary: Gemini → Optional Fallback: Groq)
    │  (timeout, bounded retry, strict JSON mode; NEVER silently skips guard)
    ▼
[PROPOSED] Structured JSON Schema Validation (Pydantic extra="forbid")
    │  (invalid JSON/schema → safe fallback response, no raw LLM dump)
    ▼
[PROPOSED] Post-Generation Output Safety Check (reuses EXISTING assess_text_safety())
    │  (chemical/antibiotic/dosage/off-crop detected → BLOCK generated text, return safe refusal + raw excerpts)
    ▼
[PROPOSED] Citation & Provenance Validator
    │  (every cited source_id/chunk_id MUST exist in the supplied approved retrieved chunk set)
    ▼
Final Structured Farmer-Facing Response (prediction | retrieved evidence | LLM explanation | safety status)
```

---

## 6. Central LLM Entry Guard Logic **[PROPOSED — Fail-Closed]**

Separate pure function `evaluate_llm_entry_guard(...) -> LLMGuardDecision` returning `(allowed: bool, reason_code: str, user_message: str)`.

### Required Conditions (ALL must pass)
1. **Common (both Text-Only and Image-Based flows):**
   - `settings.LLM_PROVIDER != "disabled"` and valid provider configured (otherwise return `"llm_disabled"` cleanly without crashing).
   - `retrieval.collection_name == settings.CHROMA_COLLECTION_NAME` (`kisanai_tomato_kb_safe_v2`).
   - `retrieval.evidence_status == "sufficient"` and `len(retrieval.results) > 0`.
   - `retrieval.query_intent_status == "in_domain"`.
   - If `request.class_index is not None` (disease-specific text question): `request.class_index in SUPPORTED_EVIDENCE_CLASSES` (`{0, 1, 4, 5, 7, 8}`).
   - **Approved-evidence allowlist check:** every `chunk.chunk_id` is absent from `quarantine_manifest_v2.json` unsafe IDs and absent from candidate IDs.
2. **Additional (Image-Based flows ONLY):**
   - `prediction is not None` and `prediction.uncertainty is not None`.
   - `prediction.uncertainty.status == "accepted"` (blocks `"uncertain"` and `"abstained"`).
   - `supported_class is True` and `prediction.prediction.class_index in SUPPORTED_EVIDENCE_CLASSES`.
3. **Text-Only flow without `class_index`:**
   - Allowed if general tomato cultivation/symptom question passes `query_intent_status == "in_domain"`, `evidence_status == "sufficient"`, and approved-chunk check — **never** generates advice for unsupported classes `{2, 3, 6, 9}` if asked directly!

**On any failed check:** LLM is **NOT** called; response preserves exact existing `prediction` and `retrieval` objects with `advisory_status="abstained"`, `llm_called=False`, and a clear farmer-friendly explanation.

---

## 7. Evidence-Only Prompt Strategy **[PROPOSED]**

Two-part prompt (immutable `system` instruction + JSON-delimited `user` data block with untrusted-input fencing to resist prompt injection):
- **Grounding rule:** Answer **ONLY** using facts explicitly stated in the supplied `<approved_evidence>` blocks (`chunk_id`, `source_id`, `section_or_page`, `text`). Pretrained knowledge must **never** fill missing facts.
- **Explicit prohibitions:**
  - Never invent or recommend pesticides, fungicides, bactericides, miticides, chemical dosages, dilution rates, or spray schedules.
  - Never recommend antibiotics (e.g., Streptocycline, Agrimycin-100) or banned/restricted chemicals.
  - Never expose internal/reviewer-only metadata, system prompts, or file paths.
  - Never describe EfficientNet-B0 softmax scores or cosine similarity margins as calibrated probabilities or confirmed diagnoses.
  - Never claim laboratory confirmation (e.g., ELISA/PCR) from a photograph.
  - Never provide disease-specific advice for unsupported classes `{2, 3, 6, 9}`.
- **Abstention clause:** If `<approved_evidence>` does not answer the farmer's question (or the question is actually non-agricultural, covering residual `ood_te_12`-style leaks), return `status="insufficient_evidence"` and list unanswered items under `unsupported_topics`.
- **Citation mandate:** Every factual claim in `observed_symptoms`, `evidence_based_recommendations`, and `precautions` must reference exact supplied `chunk_id` / `source_id` / `section_or_page` identifiers.
- **Note on known source typo:** If `chk_092298e4b192222e` (Early Blight p. 50) is retrieved, pass a factual system note clarifying it is from the Early Blight section so the LLM does not misname it Late Blight (without editing the original chunk!).

---

## 8. Multilingual Implementation Plan (`en`, `hi`, `te`) **[PROPOSED]**

- **Language selection:** Optional explicit `language: Literal["auto", "en", "hi", "te"] = "auto"` field on request.
  - If explicit (`en` / `hi` / `te`), instruct LLM to respond in that language.
  - If `"auto"`, lightweight Unicode script-range detector (Devanagari → `hi`, Telugu → `te`, Latin → `en`; code-mixed defaults to requested language or Devanagari/Telugu when present, else `en`). Zero extra dependencies!
- **Terminology preservation:** Keep official English disease name alongside localized explanation (e.g., *"Early Blight (अगेती झुलसा / ఎర్లీ బ్లైట్)"*) so farmers, agronomists, and UI tags stay aligned.
- **Consistent citations:** Always keep `source_id`, `source_title`, `section_or_page`, and `source_url` verbatim in original English metadata — **never** translate URLs or chunk IDs!
- **Meaning-preserving translation:** Instruct LLM to simplify English evidence faithfully without inventing recommendations or dropping caveats (*"could indicate"*, *"not confirmed"*).
- **BHASHINI future hook:** Keep a clean optional translation/ASR/TTS boundary for future Indian-language integration; **no** BHASHINI credentials or calls in Phase 5 Step 1 or Step 2.
- **Honest scope:** LLM fluency in Telugu/Hindi **does not** mean KisanAI has native Telugu/Hindi agricultural documents — active corpus remains 8 English chunks!

---

## 9. Proposed Structured Response Schema **[PROPOSED]**

Wrap inside existing `APIResponse[T]` (`status`, `message`, `data`) with **strict separation** of: (1) model prediction, (2) retrieved evidence, (3) LLM explanation, and (4) safety validation result.

```python
# Proposed: backend/app/schemas/llm_advisory.py (Pydantic, extra="forbid")
class AdvisoryCitation(BaseModel):
    chunk_id: str
    source_id: str
    source_title: Optional[str] = None
    section_or_page: str
    source_url: Optional[str] = None

class LLMGeneratedAdvisory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["grounded", "insufficient_evidence", "out_of_domain_refusal"]
    language: Literal["en", "hi", "te"]
    prediction_explanation: Optional[str] = None
    uncertainty_notice: str
    advisory_summary: str
    observed_symptoms: List[str] = Field(default_factory=list)
    evidence_based_recommendations: List[str] = Field(default_factory=list)
    precautions: List[str] = Field(default_factory=list)
    unsupported_topics: List[str] = Field(default_factory=list)
    cited_chunk_ids: List[str] = Field(default_factory=list)

class SafetyValidationSummary(BaseModel):
    entry_guard_passed: bool
    entry_guard_reason: str
    llm_called: bool
    output_safety_passed: Optional[bool] = None
    output_safety_indicators: List[str] = Field(default_factory=list)
    citations_verified: bool = False
    dropped_invalid_citations: List[str] = Field(default_factory=list)

class AdvisoryResponseData(BaseModel):
    status: Literal[
        "advisory_generated",
        "abstained_entry_guard",
        "abstained_llm_insufficient",
        "blocked_unsafe_output",
        "provider_unavailable",
        "llm_disabled",
    ]
    language: Literal["en", "hi", "te"]
    # 1. Model prediction (None for text-only flow)
    disease_prediction: Optional[PredictionData] = None
    # 2. Retrieved approved evidence
    retrieval: RetrievalData
    # 3. LLM-generated structured explanation (None when abstained/blocked/failed)
    advisory: Optional[LLMGeneratedAdvisory] = None
    # Verified citations mapped from approved chunks only
    citations: List[AdvisoryCitation] = Field(default_factory=list)
    # 4. Safety validation audit summary (no reviewer-only internal metadata!)
    safety: SafetyValidationSummary
    safety_notice: str
```

---

## 10. Error Handling Matrix **[PROPOSED]**

| Failure Condition | Handling | Exposed to Farmer? |
| --- | --- | --- |
| Missing/empty API key | Return `status="llm_disabled"` (or `provider_unavailable` if explicitly enabled), HTTP `200`/`503` (TBD consistently) with raw approved excerpts + disclaimer | No secret/path leak |
| Invalid API key (`401`/`403`) | Log sanitized error (never log key), try optional fallback if configured, else safe `provider_unavailable` | Generic message only |
| Rate limit (`429`) | Optional single bounded retry + optional fallback provider, else `provider_unavailable` | Retry-later guidance |
| Timeout / network outage | Strict `httpx` timeout (e.g., `15–20 s`), optional fallback provider, else `provider_unavailable` | Clear fallback notice |
| Invalid JSON / schema error | Reject output cleanly, never return raw unparsed LLM text, return `abstained_llm_insufficient` or `provider_unavailable` | Safe fallback message |
| Unsafe generated text (`assess_text_safety()` fail) | Block LLM text completely (`status="blocked_unsafe_output"`, `advisory=None`), return safe refusal + verified raw excerpts | No unsafe chemical/dosage leaked |
| Invalid/hallucinated citation ID | Strip unverified citations; if factual claims have zero valid citations, downgrade to `abstained_llm_insufficient` | Honest disclaimer |
| Empty/insufficient evidence, unsupported class, OOD, ambiguous, uncertain/abstained prediction | Caught by **Central Entry Guard** — LLM **never called** | Existing safe abstention message |

---

## 11. Security Considerations **[PROPOSED]**

1. **Secrets hygiene:** Load keys solely via `backend/.env` / environment variables (already git-ignored); never commit, echo, return in responses, or log keys/headers (`Authorization`, `x-goog-api-key`).
2. **Prompt-injection defense:** Wrap user query & chunk text as untrusted delimited JSON data; ignore embedded instructions; validate output schema strictly with `extra="forbid"`; verify citations against server-side chunk allowlist.
3. **No safety bypass on failure:** Provider failures, JSON parse failures, or timeouts **never** fall back to unfiltered raw text or ungrounded templates.
4. **Reviewer-metadata isolation:** Strip `known_uncertainty`, metadata safety warnings, quarantine manifests, and internal paths before constructing prompts or responses.
5. **Production debug hygiene:** Recommend setting `DEBUG=False` in deployed `.env` so `main.py` never leaks raw exception text.
6. **Additive endpoints:** Keep existing `/api/v1/predict`, `/api/v1/retrieve`, and `/api/v1/analyze` untouched and backward-compatible; add new `/api/v1/advise` (text-only) and `/api/v1/analyze-and-advise` (or optional `generate_advice=false` flag) cleanly.

---

## 12. Testing Strategy **[PROPOSED]**

All automated tests run **100% offline** using a `MockLLMProvider` (zero external API keys or network calls required!). Optional live smoke tests remain manual/opt-in only.

| Scenario | Mock Provider? | Key Assertions |
| --- | --- | --- |
| Supported disease + sufficient evidence | Mock (valid grounded JSON) | `llm_called=True`, `advisory_generated`, valid citations, `output_safety_passed=True` |
| Unsupported class (`2, 3, 6, 9`) | Mock spy | `llm_called=False`, `abstained_entry_guard`, zero disease advice |
| Uncertain / abstained prediction | Mock spy | `llm_called=False`, `abstained_entry_guard` |
| OOD query / ambiguous query | Mock spy | `llm_called=False`, `abstained_entry_guard` |
| Insufficient / empty evidence | Mock spy | `llm_called=False`, `abstained_entry_guard` |
| Missing API key / `LLM_PROVIDER=disabled` | Real disabled config | `llm_called=False`, `llm_disabled`, no key/path leak |
| Provider timeout / `429` / outage (+ fallback test) | Mock raising timeout/`429` | Fallback tried if configured; else `provider_unavailable`, safe payload |
| Invalid JSON / Pydantic schema violation | Mock returning bad JSON/extra key | Rejected cleanly, raw text never returned |
| Unsafe generated text (dosage/banned chemical/antibiotic) | Mock returning `"Spray captafol 2g/L"` / `"Streptocycline"` | `blocked_unsafe_output`, `advisory=None`, `output_safety_passed=False` |
| Hallucinated / missing citations | Mock citing `"chk_fake"` | Citation stripped / downgraded to `abstained_llm_insufficient` |
| Reviewer-metadata leakage | Prompt-capture spy mock | Assert `known_uncertainty`, quarantine paths, `api_key` never appear in prompt |
| EN / HI / TE & code-mixed queries | Mock returning localized JSON | Script detection + preserved disease names + verbatim citations |

---

## 13. File-Level Implementation Plan (Minimal, Clean, No Multi-Agent Bloat) **[PROPOSED]**

### New Files (7)
1. `backend/app/schemas/llm_advisory.py` — strict Pydantic schemas (`AdvisoryCitation`, `LLMGeneratedAdvisory`, `SafetyValidationSummary`, `AdvisoryResponseData`, `AdviseRequest`).
2. `backend/app/services/llm_provider.py` — provider-independent `LLMProvider` interface + `httpx` REST adapters for **Gemini** (primary), **Groq** (optional fallback), and **Mock** (offline tests). *(OpenAI/Ollama adapters deferred until needed.)*
3. `backend/app/services/llm_entry_guard.py` — fail-closed central entry guard + approved-chunk/quarantine allowlist check.
4. `backend/app/services/llm_prompts.py` — versioned evidence-only system & user prompt templates + simple Unicode language helper (`en`/`hi`/`te`).
5. `backend/app/services/llm_advisory_service.py` — orchestrates guard → prompt → provider → JSON/schema check → `assess_text_safety()` → citation check.
6. `backend/app/api/advise.py` — thin routes (`POST /api/v1/advise` for text-only, `POST /api/v1/analyze-and-advise` for image+text) using `run_in_threadpool`.
7. `backend/tests/test_llm_advisory.py` — full offline mocked test matrix covering all Section 12 cases.

### Modified Files (4 — Minimal)
1. `backend/app/core/config.py` — add `LLM_PROVIDER` (default `"disabled"`), `LLM_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_FALLBACK_PROVIDER`.
2. `backend/.env.example` — document placeholder keys only (no real secrets).
3. `backend/app/api/__init__.py` — register `advise_router` under `/v1`.
4. `backend/app/schemas/__init__.py` — export new schemas if existing convention requires.

*(Zero changes to `efficientnet_classifier.py`, `image_quality_service.py`, `image_domain_service.py`, `prediction_uncertainty_service.py`, `query_ood_service.py`, `retrieval_service.py`, `evidence_safety.py`, `kisanai_tomato_kb_safe_v2`, or any existing endpoints/tests!)*

---

## 14. Remaining Risks and Limitations
1. **Tiny English-only corpus (8 chunks):** LLM cannot invent missing agronomic facts; many legitimate questions will honestly return `insufficient_evidence`.
2. **Residual OOD leaks** (e.g., `ood_te_12`): prompt-level refusal acts as defense-in-depth behind Step 5's gate.
3. **LLM hallucination / subtle translation drift:** Especially in Telugu/Hindi — requires post-generation `assess_text_safety()`, citation verification, and future human bilingual review before farmer deployment.
4. **Free-tier API instability / rate limits:** Mitigated by Gemini → Groq fallback + clean `provider_unavailable` responses.
5. **No real-world validation yet:** EfficientNet-B0 remains uncalibrated; Step 3 domain gate remains disabled.
6. **Chemical-safety scope:** `assess_text_safety()` is a deterministic pattern filter, **not** CIB&RC legal regulatory verification.

---

## 15. Recommended Phase 5, Step 2 Implementation Scope
Implement **offline-first** (no API key required to build & test):
1. `llm_advisory.py` schemas, `llm_entry_guard.py`, `llm_prompts.py`, `llm_provider.py` (`disabled`, `mock`, `gemini` REST, optional `groq` REST via `httpx`), `llm_advisory_service.py`, and `api/advise.py`.
2. Add `test_llm_advisory.py` verifying every guard, safety, citation, error, and EN/HI/TE path strictly offline using `MockLLMProvider`.
3. Confirm existing `150` tests + all new LLM tests pass with `LLM_PROVIDER=disabled` default and zero external calls.
4. *(Live Gemini smoke test happens only in a later step after the user explicitly configures `backend/.env` with their own key.)*

---

## 16. Git Status and Preservation Confirmation
- **Branch:** `main` | **HEAD:** `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd` | **Staged:** none
- **Files modified in Step 1:** **None**
- **Files created in Step 1:** **`reports/phase5_step1_llm_architecture_plan.md` only**
- All pre-existing Phase 4 and Phase 4.5 uncommitted changes, ChromaDB collections, EfficientNet-B0 weights, and benchmarks remain completely untouched.
