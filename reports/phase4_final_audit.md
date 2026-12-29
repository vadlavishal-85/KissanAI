# KisanAI — Phase 4 Final Audit Report

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Agricultural Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd` (uncommitted Phase 4 Steps 2–6 preserved)
- **Audit Date:** 2026-12-25
- **Overall Verdict:** **`READY WITH CONDITIONS`**

> **Scope & Safety Notice:** This document records a technical, safety, evidence-governance, and multilingual retrieval audit. It does **not** certify Indian CIB&RC regulatory compliance, pesticide label validity, clinical/agronomic certainty, or real-world diagnostic accuracy on farmer field photos.

---

## 1. Phase 4 Objectives

Phase 4 audited and remediated KisanAI's agricultural knowledge base prior to LLM advisory generation (Phase 5):
1. Audit all 18 curated tomato chunks and identify safety, licensing, and evidence gaps (Step 1).
2. Implement deterministic P0 content-safety filtering and quarantine unsafe legacy chemical/off-crop chunks (Step 2).
3. Switch production retrieval safely to `kisanai_tomato_kb_safe_v2` with explicit unsupported-class abstention (Step 2B).
4. Research and prepare candidate evidence for unsupported classes `{2, 3, 6, 9}` (Step 3) and supported classes `{0, 1, 4, 5, 7, 8}` (Step 4) without activating candidates.
5. Implement strict provenance, licensing, safety, and human-approval governance gates (Step 5).
6. Run full regression tests, collection integrity checks, governance parity verification, and multilingual retrieval / OOD evaluation (Step 6).

---

## 2. P0 Safety Remediation

- Step 1 verbatim review of the 18 curated chunks found **10 chunks** containing unverified/historical chemical ingredients, dosages, or off-crop treatments, including **prohibited/restricted** substances (e.g., `captafol`, `phorate`, `dimethoate`, `carbofuran`, `agrimycin`, `carbendazim`, `oxydemeton-methyl`, `acephate`) and multi-crop contamination (`onion`, `chilli`, `watermelon`, `bhendi`).
- Step 2 implemented `backend/app/services/evidence_safety.py` and `scripts/build_safe_evidence_v2.py`, producing:
  - `data/documents/processed/chunks_tomato_safe_v2.jsonl`: **8** approved chunks (`7` `approved_diagnostic`, `1` `approved_cultural_ipm`), SHA-256 `e6164b1a9f29423ea95b3fd9086d73f689312a1d2464b00690c7a3e79e25f23b`.
  - `data/documents/processed/quarantine_manifest_v2.json`: **10** quarantined chunks (`8` `quarantined_chemical`, `2` `quarantined_mixed_or_uncertain`), SHA-256 `3a6e74b565f0ef957eb25ef83976c3e8da2252892986f138e090f288e767e647`.
- **Limitation:** Deterministic regex/keyword screening prevents known risky patterns from entering `safe_v2`, but is **not** CIB&RC legal registration verification or label validation.

---

## 3. Production Switch to `safe_v2`

Active configuration verified in `backend/app/core/config.py` and `backend/app/services/retrieval_service.py`:

| Setting | Value |
| --- | --- |
| `CHROMA_COLLECTION_NAME` | `kisanai_tomato_kb_safe_v2` |
| `SUPPORTED_EVIDENCE_CLASSES` | `{0, 1, 4, 5, 7, 8}` |
| `UNSUPPORTED_EVIDENCE_CLASSES` | `{2, 3, 6, 9}` |
| `RETRIEVAL_MIN_SIMILARITY` | `0.35` |
| `RETRIEVAL_TOP_K` / `RETRIEVAL_MAX_TOP_K` | `5` / `10` |
| `EMBEDDING_MODEL_NAME` / `EMBEDDING_DIMENSION` | `intfloat/multilingual-e5-small` / `384` |

### ChromaDB Collection Integrity Audit (Read-Only)

| Collection | Count | Metric | Dim | Dup IDs | Max L2 Err | Meta Errors | Quarantined Overlap | Candidate Overlap |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `kisanai_tomato_kb` *(retained legacy)* | 128 | `cosine` | 384 | 0 | `7.28e-08` | 0 | 10 | 0 |
| `kisanai_tomato_kb_curated_v1` *(retained legacy)* | 18 | `cosine` | 384 | 0 | `5.35e-08` | 0 | 10 | 0 |
| `kisanai_tomato_kb_safe_v2` *(ACTIVE)* | **8** | `cosine` | 384 | 0 | `3.39e-08` | 0 | **0** | **0** |

Active `safe_v2` class counts: `0: 1`, `1: 1`, `2: 0`, `3: 0`, `4: 1`, `5: 2`, `6: 0`, `7: 3`, `8: 2`, `9: 0`.  
Re-running `assess_text_safety()` over all 8 documents in `kisanai_tomato_kb_safe_v2` returned **0** failures.  
Missing/unavailable `safe_v2` returns `evidence_status="empty_index"` with **no fallback** to legacy collections.

---

## 4. Evidence Expansion for Unsupported Classes (`{2, 3, 6, 9}`)

Prepared (not activated) under `data/documents/candidates/`:
- `candidate_sources_v1.json` (13 source entries)
- `candidate_evidence_v1.json` (**11** candidate summaries: Class 2: 3, Class 3: 3, Class 6: 3, Class 9: 2)
- `candidate_safety_review_v1.json` (11/11 farmer-facing summaries pass deterministic safety filter)
- `class_evidence_gap_report_v1.json`

All four classes remain **unsupported in production** (`insufficient`).

---

## 5. Evidence Expansion for Supported Classes (`{0, 1, 4, 5, 7, 8}`)

Prepared (not activated) under `data/documents/candidates/`:
- `supported_classes_sources_v1.json` (15 source entries)
- `supported_classes_evidence_v1.json` (**18** candidate summaries: 3 per class)
- `supported_classes_safety_review_v1.json` (18/18 farmer-facing summaries pass deterministic safety filter)

Specific issues addressed in candidate drafts (still awaiting human review and licensing clearance):
- Class 0: Streptocycline and all antibiotics excluded.
- Class 1: Clarifies NIPHM p. 50 (`chk_092298e4b192222e`) source typo (*"late blight fungus"*) without altering the original chunk.
- Class 4: Diagnostic pycnidia and differential traits vs Early Blight / Target Spot.
- Class 5: `Tetranychus urticae` vs red morphs / `Tetranychus spp.` taxonomic alignment.
- Class 7: Indian ToLCV/TLCV vs TYLCV label and upward/downward curl terminology.
- Class 8: Visual diagnosis limits and ELISA/PCR confirmation requirements.

---

## 6. Provenance and Licensing Governance

Implemented in:
- `backend/app/schemas/evidence_governance.py` (8-state `EvidenceApprovalState`, separated `EvidenceSourceMetadata` and `EvidenceGovernanceRecord`, `PromotionCheckResult`, `extra="forbid"`).
- `backend/app/services/evidence_promotion_gate.py` (`evaluate_promotion_gate()` — keeps structural validity, source accessibility/verification, full-source inspection, licensing clearance, deterministic content/metadata safety, and human approval strictly independent; passing safety screening **never** auto-approves promotion).
- `scripts/validate_evidence_governance.py` (read-only audit).

Re-running governance validation in Step 6 matched the Step 5 report **exactly** (`totals_match=True`, `by_class_match=True`):

| Metric | Step 5 | Step 6 Recheck |
| --- | ---: | ---: |
| Total candidates | 29 | 29 |
| Structurally valid | 29 | 29 |
| Eligible for human review | 29 | 29 |
| Blocked by source verification | 18 | 18 |
| Blocked by licensing | 29 | 29 |
| Blocked by safety or provenance *(metadata safety flags)* | 4 | 4 |
| Metadata safety flagged | 4 | 4 |
| Approved for production | **0** | **0** |

The 4 metadata-safety-flagged candidates (risky terms strictly in reviewer metadata, not in farmer-facing summaries):
- `cand_sup_cls0_03_cultural` (`['antibiotic', 'streptocycline']`)
- `cand_cls3_03_cultural` (`['chemical_class_term']`)
- `cand_sup_cls5_03_cultural` (`['chemical_class_term']`)
- `cand_cls6_03_cultural` (`['chemical_class_term']`)

---

## 7. Multilingual Retrieval Evaluation (`kisanai_tomato_kb_safe_v2`)

Evaluated read-only against the **unchanged** 126-query benchmark (`data/evaluation/retrieval_benchmark.json`, `split_seed=20261225`, `top_k=5`, `min_similarity=0.35`, `intfloat/multilingual-e5-small` on CUDA). Detailed JSON saved to git-ignored `data/evaluation/results/phase4_step6_safe_v2_multilingual_eval.json`.

**Benchmark vs `safe_v2` label note:** Of the 63 supported benchmark queries (`cls 0, 1, 2, 4, 5, 7, 8`), **48** have at least one expected chunk ID present in `safe_v2`, while **15** point strictly to quarantined chunks (9 Class 2 Late Blight queries + 6 supported-class queries referencing quarantined chemical chunks). Labels were **not** modified.

### Full 126-Query Benchmark Results (Production `retrieve_evidence()` Path)

| Split | Supp. Q | Unsupp. Q | OOD Q | P@1 | P@3 | P@5 | R@1 | R@3 | R@5 | MRR@5 | Class-Match Rate | Supp. FRR | Unsupp. FAR | OOD FAR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Overall** | 63 | 27 | 36 | 0.6825 | 0.2593 | 0.1556 | 0.5079 | 0.5952 | 0.5952 | 0.7222 | 0.8571 | 0.1429 (9/63) | 0.0000 (0/27) | **1.0000 (36/36)** |
| **EN** | 21 | 9 | 12 | 0.7143 | 0.2540 | 0.1524 | 0.5476 | 0.5952 | 0.5952 | 0.7381 | 0.8571 | 0.1429 (3/21) | 0.0000 (0/9) | **1.0000 (12/12)** |
| **HI** | 21 | 9 | 12 | 0.7143 | 0.2698 | 0.1619 | 0.5238 | 0.5952 | 0.5952 | 0.7381 | 0.8571 | 0.1429 (3/21) | 0.0000 (0/9) | **1.0000 (12/12)** |
| **TE** | 21 | 9 | 12 | 0.6190 | 0.2540 | 0.1524 | 0.4524 | 0.5952 | 0.5952 | 0.6905 | 0.8571 | 0.1429 (3/21) | 0.0000 (0/9) | **1.0000 (12/12)** |
| **Calibration (78)** | 42 | 18 | 18 | 0.7381 | 0.2698 | 0.1619 | 0.5476 | 0.6071 | 0.6071 | 0.7619 | 0.8571 | 0.1429 (6/42) | 0.0000 (0/18) | **1.0000 (18/18)** |
| **Held-Out (48)** | 21 | 9 | 18 | 0.5714 | 0.2381 | 0.1429 | 0.4286 | 0.5714 | 0.5714 | 0.6429 | 0.8571 | 0.1429 (3/21) | 0.0000 (0/9) | **1.0000 (18/18)** |

*Notes:*
- All 9 supported false rejections (`0.1429`) are **Class 2 (Late Blight)** queries intentionally abstained by the P0 safety gate.
- On the **48 supported queries with ≥1 unquarantined `safe_v2` label**, class-match rate is **1.0000**, false rejection rate is **0.0000**, MRR@5 is **0.9479** (`EN: 0.9688`, `HI: 0.9688`, `TE: 0.9062`), and Recall@3/Recall@5 is **0.7812** across all three languages.
- Precision@3 and Precision@5 are structurally capped because most supported classes contain only 1–2 chunks in `safe_v2`.
- Empty-index test (isolated temp dir) returned `evidence_status="empty_index"`, `result_count=0`.

### OOD Rejection Diagnostics (Threshold `0.35`)

- **36/36 (`100%`) OOD queries falsely accepted** (`15/15` lexical hard negatives + `21/21` obvious OOD).
- Kubernetes queries on `safe_v2`: `ood_en_01` = **`0.783814`** (previously `~0.799839` on the 128-chunk index), `ood_hi_01` = **`0.761848`**, `ood_te_01` = **`0.781437`** (all return 5/5 chunks above `0.35`).
- Highest OOD score overall: `ood_hi_09` (Hindi programming hard negative) = **`0.814399`**, followed by `ood_en_12` (`0.811176`), `ood_en_09` (`0.811043`), `ood_en_08` (`0.807571`), `ood_hi_11` (`0.806868`).
- **Similarity range overlap (OOD vs Supported In-Domain):**
  - **EN:** OOD `[0.7505, 0.8112]` vs Supported `[0.8115, 0.9095]` (near-touching gap of `0.0003`)
  - **HI:** OOD `[0.7201, 0.8144]` vs Supported `[0.7652, 0.8603]` (heavy overlap)
  - **TE:** OOD `[0.7679, 0.8056]` vs Supported `[0.7573, 0.8379]` (severe overlap; max TE OOD exceeds min TE supported by `+0.0483`)

**Conclusion:** A global cosine threshold cannot reliably reject OOD queries without harming Hindi and Telugu recall. Production threshold `0.35` was intentionally left unchanged.

---

## 8. API and Classifier Regression Results

Verified via FastAPI `TestClient` with synthetic PNG images only (not real-world diagnostic validation):
- `GET /` → `200`, `GET /api/health` → `200` (`status="healthy"`).
- `POST /api/v1/predict` → `200`, `APIResponse` envelope (`data`, `message`, `status`), EfficientNet-B0 Experiment C, `num_classes=10`, CUDA active, top-3 predictions, softmax disclaimer present; invalid `.txt` upload → `415`.
- `POST /api/v1/retrieve` → `200` across all 10 classes on `kisanai_tomato_kb_safe_v2`: classes `{0, 1, 4, 5, 7, 8}` return `sufficient` (`1, 1, 1, 2, 3, 2` chunks); classes `{2, 3, 6, 9}` return `insufficient` (`0` chunks).
- `POST /api/v1/analyze` → `200`; extra client form field `class_index=9` was **ignored** (`retrieval.class_index == prediction.prediction.class_index`).
- Missing `safe_v2` collection test → `empty_index`, `result_count=0`, no fallback to legacy collections.
- `run_in_threadpool` confirmed in `analyze.py`, `predict.py`, and `retrieve.py`.
- 4 concurrent classifier predictions returned identical outputs (`[7, 7, 7, 7]`).
- Full test suite: **`pytest backend/tests -v` → `104 passed, 1 warning in 11.42s`** (upstream `chromadb/telemetry/opentelemetry/__init__.py:128: DeprecationWarning: 'asyncio.iscoroutinefunction'`).
- Dependency check: **`pip check` → `No broken requirements found.`**
- No project linter config (`pyproject.toml`, `ruff`, `flake8`) is configured in this repository.

---

## 9. Known Limitations

1. **OOD rejection is inadequate** at threshold `0.35` (100% OOD false acceptance; Hindi/Telugu similarity overlap with in-domain queries).
2. **Tiny active corpus:** only **8** English chunks in `kisanai_tomato_kb_safe_v2`; zero Indian-language native text chunks.
3. **Four unsupported classes:** Late Blight (2), Leaf Mold (3), Target Spot (6), and Healthy (9) have zero active production chunks.
4. **Source & licensing barriers:** `18/29` candidates lack full-page inspection; `29/29` lack cleared reuse licenses.
5. **Small developer-authored benchmark:** 126 queries do not represent real-world farmer language, dialects, or code-mixed speech.
6. **Raw softmax & similarity scores** are uncalibrated and must not be presented as confirmed diagnoses or factual certainty.
7. **Deterministic safety filter ≠ regulatory verification:** does not replace CIB&RC checks or licensed agronomist review.
8. **README drift:** `README.md` still labels the current phase as Phase 4 Step 2B and does not yet reflect Steps 3–6.
9. **Domain/source caveats preserved:** Early Blight p. 50 source typo (`chk_092298e4b192222e`), spider mite taxonomy (`T. urticae` vs `Tetranychus spp.`), ToLCV/TLCV/TYLCV curl terminology, US/Florida context for Target Spot, IPGRI 1996 licensing check for Healthy Tomato, missing Indian primary evidence for Leaf Mold/Target Spot, and visual-diagnosis limits (ELISA/PCR needed for ToMV confirmation).

---

## 10. Outstanding Human-Review Requirements

Before promoting **any** of the 29 candidate summaries:
1. Full-page inspection of the **18** search-summarized/partially inspected sources (Cornell, UMN, UF/IFAS, IPGRI, portal leads).
2. Legal/licensing clearance for all **29** candidates (`open_license_verified` or `paraphrase_citation_approved`).
3. Resolution of the **4** metadata-safety flags (`cand_sup_cls0_03_cultural`, `cand_cls3_03_cultural`, `cand_sup_cls5_03_cultural`, `cand_cls6_03_cultural`) to guarantee reviewer notes never leak into farmer-facing prompts.
4. Subject-matter agronomist sign-off (`human_review_status="approved"`) and Indian regional context verification (CIB&RC if any chemical guidance is ever reconsidered).

---

## 11. Final Production Readiness Assessment

| Class | Disease / Condition | Prod. Status | Active Chunks | Candidates | Source Verif. | Licensing | Human Review | Can Remain Enabled? |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- |
| 0 | Bacterial Spot | Supported | 1 | 3 | 3 blocked (search summary) | 3 blocked | Pending | Yes (with caveats) |
| 1 | Early Blight | Supported | 1 | 3 | 2 blocked (1 TNAU full) | 3 blocked | Pending | Yes (note p. 50 typo) |
| 2 | Late Blight | Unsupported | 0 | 3 | 3 blocked (partial) | 3 blocked | Pending | No — keep disabled |
| 3 | Leaf Mold | Unsupported | 0 | 3 | 3 blocked (partial) | 3 blocked | Pending | No — keep disabled |
| 4 | Septoria Leaf Spot | Supported | 1 | 3 | 2 blocked (1 TNAU full) | 3 blocked | Pending | Yes (with caveats) |
| 5 | Two-Spotted Spider Mite | Supported | 2 | 3 | 0 blocked | 3 blocked | Pending | Yes (taxonomy caveat) |
| 6 | Target Spot | Unsupported | 0 | 3 | 3 blocked (partial) | 3 blocked | Pending | No — keep disabled |
| 7 | Tomato Yellow Leaf Curl Virus | Supported | 3 | 3 | 0 blocked | 3 blocked | Pending | Yes (ToLCV/TYLCV caveat) |
| 8 | Tomato Mosaic Virus | Supported | 2 | 3 | 0 blocked | 3 blocked | Pending | Yes (lab-test caveat) |
| 9 | Healthy | Unsupported | 0 | 2 | 2 blocked (partial) | 2 blocked | Pending | No — keep disabled |

**Overall Verdict: `READY WITH CONDITIONS`**

Phase 5 (LLM evidence-grounded advisory) **can** begin architecturally because safe evidence retrieval, abstention on unsupported classes, source/page traceability, prediction-vs-retrieval separation, and governance gates are verified and passing (`104/104` tests). However, Phase 5 **must** treat the OOD gap, tiny 8-chunk corpus, and zero-approved-candidate state as hard runtime guardrails.

---

## 12. Recommendations for Phase 5

1. **Strict LLM grounding & abstention:** Instruct the LLM to answer *only* from retrieved chunk text, refuse off-domain queries (do not rely on the `0.35` cosine threshold), and abstain whenever `evidence_status != "sufficient"`.
2. **Defense-in-depth safety filtering:** Re-run `assess_text_safety()` on LLM outputs and prompt-exclude reviewer-only metadata fields so banned chemicals/dosages/antibiotics can never be synthesized or leaked.
3. **Explicit API separation & citations:** Return classifier prediction, retrieved source citations (`source_id`, `source_title`, `section_or_page`, `source_url`), and generated advisory text as separate fields with clear disclaimers.
4. **Separate OOD-detection workstream:** Before claiming open-domain safety, evaluate a dedicated OOD/intent classifier or cross-encoder reranker (plus a larger, farmer-realistic EN/HI/TE benchmark).
5. **Do not activate candidates yet:** Run a separate human-review + licensing sprint to clear the 29 candidate records before expanding `kisanai_tomato_kb_safe_v2` or enabling `{2, 3, 6, 9}`.
6. **Documentation hygiene:** Update `README.md` status section from Phase 4 Step 2B to reflect Phase 4 completion once approved for commit.
