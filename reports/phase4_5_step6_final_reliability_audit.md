# KisanAI — Phase 4.5, Step 6: Final Reliability Validation & Release Readiness Audit

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Audit Date:** 2026-12-28
- **Audit Mode:** **READ-ONLY** (no production code, thresholds, collections, checkpoints, or benchmark labels modified)
- **Active Collection:** `kisanai_tomato_kb_safe_v2` (**8** approved English-only chunks)
- **Supported / Unsupported Classes:** `{0, 1, 4, 5, 7, 8}` / `{2, 3, 6, 9}`
- **Final Phase 5 Readiness Verdict:** **`READY WITH CONDITIONS`**

> **Evidence Separation:** Sections explicitly distinguish **Verified code behaviour**, **Reproduced live evaluation results**, and **Proposed future work / Phase 5 conditions**.

---

## 1. Executive Summary

All Phase 4.5 Steps 1–5 safeguards were **independently reproduced live**:
- **Backend regression suite:** **`150 passed, 1 warning in 34.79s`**; **`pip check`**: **`No broken requirements found.`**
- **OOD false acceptance:** **`1/36 (2.78%)`** overall and **`1/18 (5.56%)`** on the frozen held-out split — **reproduced identically** from Step 5 (down from `36/36 = 100%` in Phase 4 Step 6).
- **Production collection safety:** `kisanai_tomato_kb_safe_v2` contains **8** chunks, **0** quarantined IDs, **0** candidate IDs, and **0** chemical-safety failures.
- **Governance parity:** **29** candidates validated, **0** production-approved.
- **Image quality & uncertainty gates:** verified live on `/api/v1/predict` and `/api/v1/analyze` with exact early rejection (`HTTP 422`), CPU fallback verified, `run_in_threadpool` confirmed on all 3 endpoints.
- **Remaining non-code / real-data gaps:** Step 3 domain model remains disabled (`0` local images), EfficientNet-B0 softmax & uncertainty thresholds remain uncalibrated (`0` validation images), 1 Telugu held-out hard negative passed (`ood_te_12`), and active corpus remains 8 English-only chunks (`{2, 3, 6, 9}` unsupported).

---

## 2. Files Inspected
- API routes: `backend/app/api/{health,predict,retrieve,analyze,__init__}.py`, `backend/app/main.py`
- Services: `prediction_service.py`, `image_quality_service.py`, `image_domain_service.py`, `prediction_uncertainty_service.py`, `query_ood_service.py`, `retrieval_service.py`, `advisory_service.py`, `embedding_service.py`, `vector_store.py`, `evidence_safety.py`, `evidence_promotion_gate.py`
- Models & schemas: `efficientnet_classifier.py`, `common.py`, `prediction.py`, `retrieval.py`, `advisory.py`, `evidence_governance.py`
- Config & deps: `backend/app/core/config.py`, `backend/.env.example`, `backend/requirements.txt`, `README.md`
- Tests & scripts: `backend/tests/test_*.py`, `scripts/validate_evidence_governance.py`, `data/evaluation/retrieval_benchmark*.json`
- Reports: `reports/phase4_final_audit.md`, `reports/phase4_5_reliability_audit.md`, `reports/phase4_5_step{2,3,4,5}_*.md`

---

## 3. End-to-End Architecture Validation *(Verified code behaviour)*

### Image Analysis Pipeline (`POST /api/v1/analyze`)
Verified execution order in `advisory_service.py` + `prediction_service.py` + `retrieval_service.py`:
1. Bounded upload read (`_read_bounded_upload`)
2. File format, MIME/extension, size (`<=10 MB`), dimensions (`16–8192 px`), integrity (`_decode_image_with_mode`) → `400/413/415`
3. Step 2 image-quality validation (`validate_image_quality`) → `422` (stops before inference & retrieval)
4. Step 3 optional validated tomato-leaf domain gate (`IMAGE_DOMAIN_VALIDATION_ENABLED=False` default) → `422`/`503` when active
5. EfficientNet-B0 single-pass 10-class inference (`get_classifier().predict`)
6. Step 4 prediction uncertainty assessment (`evaluate_prediction_uncertainty`) → `uncertain_prediction` / `abstained_prediction` (stops before retrieval)
7. Disease-class evidence support check (`{0,1,4,5,7,8}` vs `{2,3,6,9}`) → `unsupported_class` (skips embedding & ChromaDB)
8. Step 5 multilingual query-intent / OOD validation (`ContrastiveQueryIntentGate`) → `out_of_domain_query` / `ambiguous_query` (skips ChromaDB)
9. Retrieval relevance filtering (`sim >= 0.35`, class-scoped `safe_v2`)
10. Evidence sufficiency evaluation (`sufficient` / `insufficient` / `empty_index`)
11. Safe structured `APIResponse[AnalyzeData]` return (no client `class_index` override possible)

### Text Retrieval Pipeline (`POST /api/v1/retrieve`)
1. Pydantic request validation (`query` non-blank `1–1000` chars, `class_index` `0–9`, `top_k` `1–10`) → `422`
2. Upfront unsupported-class gate `{2, 3, 6, 9}` → `insufficient` (skips embedding)
3. Empty/missing index check → `empty_index` (no fallback to legacy collections)
4. Query embedding via local-only E5-small
5. Contrastive multilingual query-intent gate → `out_of_domain` / `ambiguous` (`insufficient`, skips ChromaDB)
6. Class-scoped ChromaDB cosine search + `0.35` similarity threshold
7. Return `APIResponse[RetrievalData]` with `query_intent_status`, `query_intent_score`, `relevance_status`, `evidence_status`, citations, and disclaimers

---

## 4. Image Pipeline Matrix Results *(Reproduced live — synthetic PNGs only)*

| Case | `POST /api/v1/predict` | `POST /api/v1/analyze` | Outcome Verified |
| --- | --- | --- | --- |
| Valid synthetic textured leaf | `200` (`uncertainty="accepted"`) | `200` (`evidence_retrieved`) | Passes pipeline cleanly |
| Blurry (`sigma=4.0`) | `422` | `422` | Rejected before inference/retrieval |
| Blank solid green `(34,139,34)` | `422` | `422` | Rejected before inference/retrieval |
| Overexposed (`+110`) | `422` | `422` | Rejected before inference/retrieval |
| Underexposed (`x0.10`) | `422` | `422` | Rejected before inference/retrieval |
| Missing domain ckpt *(when enabled)* | `503` | `503` *(unit test)* | Fails safely, hides internal paths |
| Corrupt / non-image / tiny | `400`/`415` *(pytest)* | `400`/`415` *(pytest)* | Preserved |
| Non-tomato sharp photo *(domain gate disabled)* | Passes into EfficientNet-B0 | Passes into EfficientNet-B0 | **Known limitation (Step 3 inactive)** |

- **CPU fallback verified live:** `EfficientNetTomatoClassifier(device="cpu")` loaded cleanly with `device="cpu"` and `num_classes=10`.
- **Async threadpool verified in code:** `run_in_threadpool` confirmed in `predict.py`, `retrieve.py`, and `analyze.py`.

---

## 5. Prediction Uncertainty Results *(Verified code + pytest)*
- Full 10-class metrics (`top1_score`, `top2_score`, `margin`, `entropy`, `normalized_entropy`) and invalid-input guards (`NaN`, `±inf`, negatives, wrong length, invalid sums) verified in `test_prediction_uncertainty.py` (**15/15 PASSED**).
- `uncertain` and `abstained` predictions verified to skip embedding/retrieval on `/api/v1/analyze`.
- High-score unsupported class (`2` Late Blight) verified to return `unsupported_class` with zero retrieval.
- **Calibration status:** `is_calibrated=False`, **`UNCERTAINTY_THRESHOLDS_VALIDATED=False`** — no local labeled validation dataset exists (`0` images in `data/`).

---

## 6. Domain Validation Status *(Verified code)*
- `IMAGE_DOMAIN_VALIDATION_ENABLED = False` by default.
- No domain checkpoint exists on disk (`models/kisanai_tomato_domain_classifier.pth` absent).
- Untrained/unvalidated checkpoints (`validated_for_production != True`) are refused safely with `HTTP 503`.
- No color heuristics or disease-softmax shortcuts exist.

---

## 7 & 8. Live Retrieval OOD & EN/HI/TE Benchmark Reproduction *(Reproduced live — unchanged 126-query benchmark)*

| Split / Language | OOD False Accept | Sup. Intent FRR (excl. cls 2) | Unsup. FA (`{3,6,9}`) | P@1 | R@5 | MRR@5 | Class-Match |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| **Phase 4 Step 6 Baseline (`0.35` only)** | `36/36 (100.0%)` | `0/54 (0.0%)` | `0/27` | 0.6825 | 0.5952 | 0.7222 | 0.8571 |
| **Current — Full 126 Overall** | **`1/36 (2.78%)`** | **`1/54 (1.85%)`** | **`0/27`** | 0.6667 | 0.5873 | 0.7063 | 0.8413 |
| Current — **EN** | **`0/12 (0.0%)`** | `1/18 (5.56%)` | `0/9` | 0.6667 | 0.5714 | 0.6905 | 0.8095 |
| Current — **HI** | **`0/12 (0.0%)`** | `0/18 (0.0%)` | `0/9` | 0.7143 | 0.5952 | 0.7381 | 0.8571 |
| Current — **TE** | **`1/12 (8.33%)`** | `0/18 (0.0%)` | `0/9` | 0.6190 | 0.5952 | 0.6905 | 0.8571 |
| **Calibration (78)** | `0/18 (0.0%)` | `0/36 (0.0%)` | `0/18` | 0.7381 | 0.6071 | 0.7619 | 0.8571 |
| **Held-Out (48)** | **`1/18 (5.56%)`** | **`1/18 (5.56%)`** | `0/9` | 0.5238 | 0.5476 | 0.5952 | 0.8095 |

- **Collection count before/after:** `8 -> 8` (read-only).
- **Latency (RTX 3050 Laptop GPU):** one-time anchor cache `555.44 ms`; avg end-to-end query **`22.19 ms`** (max `310.38 ms`).
- **Live Text Safety Matrix:**
  - `en_disease` → `in_domain` (`+0.1170`, `sufficient`, `1` hit)
  - `hi_agri` → `in_domain` (`+0.1407`, `sufficient`, `1` hit)
  - `te_agri` → `in_domain` (`+0.0955`, `sufficient`, `1` hit)
  - `cultivation` → `in_domain` (`+0.0905`, `sufficient`, `5` hits)
  - `kubernetes` → `out_of_domain` (`-0.0408`, `insufficient`, `0` hits)
  - `programming` → `out_of_domain` (`-0.0353`, `insufficient`, `0` hits)
  - `cricket_movie` → `out_of_domain` (`-0.0383`, `insufficient`, `0` hits)
  - `stock_market` → `out_of_domain` (`-0.0445`, `insufficient`, `0` hits)
  - `ambiguous` → `ambiguous` (`+0.0111`, `insufficient`, `0` hits)
  - Empty query → `HTTP 422`; invalid `class_index=99` → `HTTP 422`
  - Missing collection → `evidence_status="empty_index"`, `result_count=0` (no legacy fallback)

---

## 9. Evidence Governance Verification *(Reproduced live)*

| Collection | Count | Metric | Quarantined Overlap | Candidate Overlap | Safety Failures |
| --- | ---: | --- | ---: | ---: | ---: |
| `kisanai_tomato_kb` *(retained)* | 128 | `cosine` | 10 | 0 | N/A |
| `kisanai_tomato_kb_curated_v1` *(retained)* | 18 | `cosine` | 10 | 0 | N/A |
| `kisanai_tomato_kb_safe_v2` *(ACTIVE)* | **8** | `cosine` | **0** | **0** | **0** |

Live `run_governance_report()` totals: `total_candidates=29`, `structurally_valid=29`, `eligible_for_human_review=29`, `blocked_by_source_verification=18`, `blocked_by_licensing=29`, `blocked_by_safety_or_provenance=4`, `metadata_safety_flagged=4`, **`approved_for_production=0`**.

---

## 10. Phase 5 LLM Safety Contract Verification

| Requirement | Status Today | Notes |
| --- | --- | --- |
| 1. OOD queries blocked upstream | **ENFORCED** | `query_intent_status="out_of_domain"`, `results=[]`, `evidence_status="insufficient"` |
| 2. Ambiguous queries blocked upstream | **ENFORCED** | `query_intent_status="ambiguous"`, `results=[]`, `evidence_status="insufficient"` |
| 3. Insufficient evidence blocked upstream | **ENFORCED** | `evidence_status="insufficient"`, `results=[]` |
| 4. Unsupported classes `{2,3,6,9}` blocked | **ENFORCED** | Upfront abstention, zero embedding/retrieval |
| 5. Reviewer-only metadata never exposed | **ENFORCED for current API** | Excluded from `safe_v2` & `RetrievedEvidence`; **Phase 5 prompt must keep allowlist** |
| 6. Quarantined chemicals excluded | **ENFORCED in `safe_v2`** | `0` quarantined IDs, `0` safety failures in `safe_v2` |
| 7. Post-generation `assess_text_safety()` | **NOT YET IMPLEMENTED (Phase 5)** | Required once LLM generation is built |
| 8. Citations traceable to approved records | **ENFORCED** | `source_id`, `source_title`, `publisher`, `source_url`, `section_or_page`, `class_indices` |
| 9. Central LLM-invocation guard | **NOT YET IMPLEMENTED (Phase 5)** | Must require `evidence_status=="sufficient"` AND `query_intent_status=="in_domain"` AND (`not image_flow` OR `uncertainty.status=="accepted" and supported_class is True`) |

*(No planned Phase 5 safeguard is falsely marked as implemented.)*

---

## 11. Complete Regression Test Results *(Reproduced live)*
- `pytest backend/tests -v`: **`150 passed, 1 warning in 34.79s`**
  - Pre-existing upstream warning only: `chromadb/telemetry/opentelemetry/__init__.py:128: DeprecationWarning: 'asyncio.iscoroutinefunction'`.
- `pip check`: **`No broken requirements found.`**
- Root (`GET /`) → `200`; Health (`GET /api/health`) → `200` (`status="healthy"`, `KisanAI`, `1.0.0`).

---

## 12 & 13. Remaining Limitations — Classified

| Finding | Classification | Required Action |
| --- | --- | --- |
| No central LLM invocation guard / post-gen `assess_text_safety()` | **CONDITION** *(must be built inside Phase 5)* | Enforce before returning any LLM text |
| No real local image-domain training dataset (`IMAGE_DOMAIN_VALIDATION_ENABLED=False`) | **CONDITION** *(for dev)* / **BLOCKER** *(for unguarded farmer launch)* | Collect balanced pos/hard-neg data, train & validate before farmer launch |
| Uncalibrated EfficientNet-B0 softmax & uncertainty thresholds | **CONDITION** | Never display raw softmax as diagnostic probability; calibrate with independent val set |
| One held-out Telugu OOD false accept (`ood_te_12`, `0.035665`) | **CONDITION** | LLM prompt must still refuse non-tomato context even if retrieved |
| Small 8-chunk English-only production evidence corpus | **CONDITION** | Clear Phase 4 candidate governance to expand coverage |
| Unsupported disease classes `{2, 3, 6, 9}` | **CONDITION** | Keep disabled until approved evidence clears promotion gate |
| No real-world farmer / code-mixed traffic evaluation | **FUTURE IMPROVEMENT** | Collect Hinglish/Tenglish/field query benchmark |
| No complete native Hindi/Telugu evidence corpus or cross-encoder reranker | **FUTURE IMPROVEMENT** | Evaluate local reranker + licensed multilingual sources |
| `DEBUG=True` default in `config.py`; README status drift | **FUTURE IMPROVEMENT** | Set `DEBUG=False` for prod; refresh `README.md` at release |

---

## 14. Phase 5 Readiness Verdict

**`READY WITH CONDITIONS`**

All Phase 4.5 reliability gates (`image_quality`, `image_domain` inactive interface, `prediction_uncertainty`, `query_ood`, `unsupported_classes`, `safe_v2`, governance) pass `150/150` tests and reproduce Step 5's dramatic OOD drop (`100% -> 2.78%` overall / `5.56%` held-out). Zero hard architectural blockers remain to begin implementing Phase 5 LLM advisory generation in a controlled development environment — **provided Phase 5 enforces**:
1. Strict LLM entry guard: `evidence_status == "sufficient"` AND `query_intent_status == "in_domain"` AND (when image analysis is used) `uncertainty.status == "accepted"` AND `supported_class is True`.
2. Evidence-only prompt grounding with explicit refusal on off-domain queries (covering residual `ood_te_12`-style leaks).
3. Mandatory source citations & strict exclusion of reviewer-only metadata.
4. Post-generation `assess_text_safety()` screening before returning any generated text.
5. Honest UI/API separation between uncalibrated prediction scores, retrieved citations, and advisory text (keep `{2, 3, 6, 9}` disabled).

*(Note: For **public real-farmer production deployment**, collecting domain-classifier training data, calibrating EfficientNet-B0 uncertainty, expanding `safe_v2` beyond 8 English chunks, and testing on real farmer traffic remain mandatory prerequisites.)*

---

## 15. Git Status
- **Branch:** `main` | **HEAD:** `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd` | **Staged:** none
- **Working tree:** **44 uncommitted entries** (15 pre-existing modified + 28 pre-existing untracked + **1 new:** `reports/phase4_5_step6_final_reliability_audit.md`). Zero production files modified, nothing staged/committed/pushed.
