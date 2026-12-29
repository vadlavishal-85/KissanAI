# KisanAI — Phase 4.5, Step 1: Critical Reliability Audit

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Audit Mode:** **READ-ONLY** (no production code, configs, collections, checkpoints, or existing reports modified)
- **Audit Date:** 2026-12-28
- **Hardware Observed:** NVIDIA GeForce RTX 3050 Laptop GPU (`4.29 GB` VRAM, CUDA available)
- **Active Production Collection:** `kisanai_tomato_kb_safe_v2` (`8` chunks)
- **Overall Readiness Assessment:** **`NOT READY FOR UNGUARDED FARMER-FACING DEPLOYMENT — RELIABILITY HARDENING REQUIRED BEFORE PHASE 5`**

> **Evidence Labels Used Throughout This Report**
> - **[Verified from code]** — Directly confirmed by reading current workspace source files.
> - **[Verified from existing evaluation]** — Directly confirmed from saved evaluation JSON reports or command outputs in this repository.
> - **[Hypothesis requiring testing]** — Plausible technical explanation not yet isolated by controlled experiment.
> - **[Proposed improvement]** — Recommended design/change for later approved Phase 4.5 implementation steps (NOT implemented here).

> **Safety Notice:** This audit does not modify thresholds, enable unsupported classes, claim regulatory compliance (CIB&RC), or represent synthetic images / small dev benchmarks as real-world diagnostic accuracy.

---

## 1. Current Project Status

- **Backend foundation, vision, retrieval, and governance layers are implemented and passing tests** (`104 passed, 1 warning` recorded in Phase 4 Step 6; `pip check` clean). **[Verified from existing evaluation]**
- **Classifier:** EfficientNet-B0 (Experiment C), `10` official tomato classes (`0–9`), `224×224` RGB input, checkpoint `models/kisanai_efficientnet_b0_experiment_c.pth` (`16,391,653` bytes). **[Verified from code]**
- **Embeddings:** Local-only `intfloat/multilingual-e5-small` (`384`-dim, L2-normalized, `query: ` / `passage: ` prefixes) at `models/embeddings/multilingual-e5-small/` (`model.safetensors`: `470,641,600` bytes). **[Verified from code]**
- **Production ChromaDB collection:** `kisanai_tomato_kb_safe_v2` (**8** approved English-only chunks). Legacy collections `kisanai_tomato_kb` (`128`) and `kisanai_tomato_kb_curated_v1` (`18`) remain retained and isolated. **[Verified from code] [Verified from existing evaluation]**
- **Supported vs unsupported evidence classes** in `backend/app/services/retrieval_service.py` (lines 28–29): **[Verified from code]**
  - **Supported:** `{0, 1, 4, 5, 7, 8}` (`Bacterial Spot`, `Early Blight`, `Septoria Leaf Spot`, `Two-Spotted Spider Mite`, `Tomato Yellow Leaf Curl Virus`, `Tomato Mosaic Virus`) — active chunk counts: `0:1, 1:1, 4:1, 5:2, 7:3, 8:2`.
  - **Unsupported (must abstain):** `{2, 3, 6, 9}` (`Late Blight`, `Leaf Mold`, `Target Spot`, `Healthy`) — active chunk counts: `0`.
- **LLM advisory generation & BHASHINI translation:** Not yet implemented (`GEMINI_API_KEY` is a placeholder in `backend/app/core/config.py`; `backend/.env` does not exist). **[Verified from code]**
- **Installed packages relevant to reliability hardening:** `opencv-python-headless==5.1.0.95`, `pillow==13.0.0`, `numpy==2.5.5`, `torch==2.14.1+cu130`, `torchvision==0.29.1+cu130`, `sentence-transformers==6.3.0`, `chromadb==1.5.9`, `fastapi==0.168.4`, `pydantic==2.14.4`. **[Verified from code]**

---

## 2. Git Branch, HEAD, and Working-Tree Status

- **Branch:** `main` **[Verified from code]**
- **HEAD:** `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd` (`feat: add RAG retrieval and unified analysis endpoint`) **[Verified from code]**
- **Staged changes:** None (`git diff --cached --stat` empty). **[Verified from code]**
- **Uncommitted tracked modifications (9):** `README.md`, `backend/.env.example`, `backend/app/api/analyze.py`, `backend/app/core/config.py`, `backend/app/schemas/advisory.py`, `backend/app/services/advisory_service.py`, `backend/app/services/retrieval_service.py`, `backend/tests/test_analyze.py`, `backend/tests/test_retrieval.py`. **[Verified from code]**
- **Pre-existing untracked files (15):** `backend/app/schemas/evidence_governance.py`, `backend/app/services/evidence_promotion_gate.py`, `backend/app/services/evidence_safety.py`, `backend/tests/test_evidence_governance.py`, `backend/tests/test_evidence_safety.py`, 7 JSON files under `data/documents/candidates/`, `reports/phase4_final_audit.md`, `scripts/build_safe_evidence_v2.py`, `scripts/validate_evidence_governance.py`. **[Verified from code]**
- **New file created in this step:** `reports/phase4_5_reliability_audit.md` only. All existing work preserved untouched.

---

## 3. Files Inspected

### Backend Application & Config
- `backend/app/main.py`
- `backend/app/core/config.py`
- `backend/app/api/__init__.py`
- `backend/app/api/health.py`
- `backend/app/api/predict.py`
- `backend/app/api/retrieve.py`
- `backend/app/api/analyze.py`
- `backend/app/models/efficientnet_classifier.py`
- `backend/app/services/prediction_service.py`
- `backend/app/services/embedding_service.py`
- `backend/app/services/vector_store.py`
- `backend/app/services/retrieval_service.py`
- `backend/app/services/advisory_service.py`
- `backend/app/services/knowledge_base.py` (lines 1–120)
- `backend/app/services/evidence_safety.py`
- `backend/app/services/evidence_promotion_gate.py`
- `backend/app/schemas/common.py`
- `backend/app/schemas/prediction.py`
- `backend/app/schemas/retrieval.py`
- `backend/app/schemas/advisory.py`
- `backend/app/schemas/evidence_governance.py`
- `backend/.env.example` & `backend/requirements.txt`

### Evaluation Scripts, Reports, & Docs
- `scripts/evaluate_retrieval.py`
- `scripts/calibrate_retrieval_thresholds.py` (lines 1–160)
- `scripts/validate_evidence_governance.py`
- `data/evaluation/retrieval_benchmark.json` (header & query schema)
- `data/evaluation/retrieval_benchmark_splits.json`
- `data/evaluation/results/phase4_step6_safe_v2_multilingual_eval.json`
- `data/evaluation/results/retrieval_eval_baseline_vs_curated.json` (Kubernetes rows)
- `data/evaluation/results/threshold_calibration_report.json` (frozen rules & `top_k=5` evals)
- `data/evaluation/results/evidence_governance_report_v1.json`
- `reports/phase4_final_audit.md`
- `README.md` & `.gitignore`

---

## 4. Verified OOD Root Causes (Separated from Hypotheses)

### Root Cause 1 — Severely Low Global Cosine Similarity Threshold (`0.35`)
- **Label:** **[Verified from code] [Verified from existing evaluation]**
- **Code reference:** `backend/app/core/config.py:175` (`RETRIEVAL_MIN_SIMILARITY: float = 0.35`); `backend/app/services/retrieval_service.py:173` (`if sim < threshold: continue`).
- **Evidence:** On `kisanai_tomato_kb_safe_v2`, **36/36 (100%)** OOD queries passed `sim >= 0.35` (`EN: 12/12`, `HI: 12/12`, `TE: 12/12`), including all `21` obvious OOD queries and `15` lexical hard negatives. Kubernetes `ood_en_01` scored `0.80001` on `baseline_128`, `0.799839` on `curated_18_allowlist`, and `0.783814` on `safe_v2` (5/5 hits returned).

### Root Cause 2 — Compressed Anisotropic Embedding Space with Heavy Cross-Lingual OOD Overlap
- **Label:** **[Verified from existing evaluation]**
- **Evidence (`safe_v2`, `intfloat/multilingual-e5-small`, L2-normalized):**
  - **EN:** OOD `[0.7505, 0.8112]` vs Supported `[0.8115, 0.9095]` — gap of only `0.0003` on the 126-query dev set.
  - **HI:** OOD `[0.7201, 0.8144]` vs Supported `[0.7652, 0.8603]` — heavy overlap (`ood_hi_09 = 0.814399`).
  - **TE:** OOD `[0.7679, 0.8056]` vs Supported `[0.7573, 0.8379]` — max TE OOD exceeds min TE supported by **`+0.0483`**.
- **Calibration proof (`curated_18`, `top_k=5`, `threshold_calibration_report.json`):** Raising thresholds or using margin alone fails to separate OOD safely:
  - `A_tuned_global_0.79`: held-out `FRR=0.1429`, `OOD_FAR=0.3889` (`HI FRR=0.2857`, `TE OOD_FAR=0.5000`).
  - `B_lang_specific_sim (en=0.82, hi=0.78, te=0.79)`: held-out `FRR=0.1429`, `OOD_FAR=0.2222` (`TE OOD_FAR=0.5000`).
  - `C_margin_only_0.006`: calibration `FRR=0.4048` (`TE FRR=0.5714`), unusable false rejections.
  - `D1_global_sim_0.79_margin_0.004`: held-out `OOD_FAR=0.0556`, but calibration `FRR=0.3095` (`TE FRR=0.5714`) and held-out `FRR=0.1905` (`HI/TE FRR=0.2857`).
- **Implication:** **Simply raising `RETRIEVAL_MIN_SIMILARITY` cannot solve OOD** without unacceptably rejecting valid Hindi and Telugu farmer queries.

### Root Cause 3 — Absence of Query-Domain / Agricultural-Intent Validation
- **Label:** **[Verified from code]**
- **Code reference:** `backend/app/services/retrieval_service.py:72-182` and `backend/app/services/advisory_service.py:66-78`.
- `retrieve_evidence()` embeds *any* non-empty string (`1–1000` chars) with `query: ` and searches ChromaDB directly. `analyze_leaf_image()` passes any user-supplied `query` straight into `retrieve_evidence()` with zero domain or relevance validation. Even with a class filter (`class_index`), ChromaDB returns chunks *from that class* even when the question is about Kubernetes, Python, or physics.

### Root Cause 4 — Closed-Set Classifier & Missing Image-Domain Validation
- **Label:** **[Verified from code]**
- **Code reference:** `backend/app/models/efficientnet_classifier.py:19-30, 179-215` and `backend/app/services/prediction_service.py:75-137`.
- `EfficientNetTomatoClassifier` applies `F.softmax(logits, dim=1)` over exactly 10 tomato classes; probabilities always sum to `1.0`. There is **no** `"not_tomato_leaf"` / `"other"` / `"ood"` class, no pre-classification image-domain gate, and no check for non-tomato plants, people, soil, screenshots, or unrelated objects.
- **Concrete evidence:** During Phase 4 Step 6 regression testing, a flat solid-green synthetic `224×224` PNG produced a valid HTTP `200` prediction of class `7` (`Tomato___Tomato_Yellow_Leaf_Curl_Virus`) and flowed straight through `POST /api/v1/analyze` to retrieve class-7 evidence chunks! **[Verified from existing evaluation]**

### Root Cause 5 — No Image Quality Checks (Blur / Exposure / Blank Inputs)
- **Label:** **[Verified from code]**
- **Code reference:** `backend/app/services/prediction_service.py:75-137`.
- `validate_and_load_image()` checks byte length (`<= 10 MB`), MIME/extension/format (`JPEG/PNG/WEBP/BMP`), dimensions (`16–8192 px`), `probe.verify()`, decompression bombs, and RGB decoding. It does **not** check blur (Laplacian variance), extreme darkness/overexposure, or near-constant/blank pixel variance.

### Root Cause 6 — No Prediction Uncertainty / Top-1 vs Top-2 Margin Abstention
- **Label:** **[Verified from code]**
- **Code reference:** `backend/app/services/advisory_service.py:55-64` and `backend/app/models/efficientnet_classifier.py:210-235`.
- `analyze_leaf_image()` unconditionally uses `prediction_data.prediction.class_index` even if top-1 softmax is very low (e.g., near uniform `0.10–0.30`) or nearly tied with top-2 (high ambiguity between visually similar diseases like Early Blight vs Septoria Leaf Spot). No temperature scaling or entropy check exists.

### Root Cause 7 — Tiny 8-Chunk English-Only Corpus (Margin Collapse & Cross-Lingual Penalty)
- **Label:** **[Verified from code] [Verified from existing evaluation]**
- Three supported classes (`0`, `1`, `4`) have **only 1 chunk each** in `safe_v2`. Top-1 vs top-2 margin **cannot even be computed** inside a single-chunk class filter!
- Because all 8 chunks are English, Hindi (`mean supported sim = 0.8099`) and Telugu (`0.8070`) systematically score `~0.05` lower than English (`0.8615`), compressing them directly into the English/HI/TE OOD score band. **[Verified from existing evaluation]**

### Hypotheses Requiring Testing
1. **E5-small anisotropic baseline shift:** **[Hypothesis requiring testing]** Multilingual E5 bi-encoders commonly place unrelated `query:` vs `passage:` pairs near `0.70–0.80` cosine similarity due to representation collapse/mean direction bias (especially with short technical queries matched against a generic English IPM chunk like `chk_890825f22c5c3fea`, which captured 7 of the top 10 OOD hits!). Centering/whitening or cross-encoder reranking has not yet been tested.
2. **EfficientNet-B0 overconfidence on non-tomato leaves:** **[Hypothesis requiring testing]** Because Experiment C was trained on tomato leaf datasets without a negative `"non-tomato"` class, visually green/textured non-tomato leaves (potato, pepper, weeds) are likely to receive high (>0.70) softmax scores.
3. **Top-1/top-2 margin utility after corpus expansion:** **[Hypothesis requiring testing]** Margin-based rejection may behave meaningfully once supported classes have ≥3–5 diverse chunks, whereas today it degenerates on 1-chunk classes.

### Can Irrelevant Evidence Reach the Future LLM Today?
- **YES** — **[Verified from code]** Currently, `retrieve_evidence()` returns `evidence_status="sufficient"` with real tomato chunks for **100%** of OOD queries (`POST /api/v1/retrieve`) and for any unrelated `query` sent alongside a supported-class image (`POST /api/v1/analyze`). Without an upstream image-domain gate, prediction uncertainty gate, and query-intent/reranker gate, Phase 5's LLM would receive misleading tomato evidence for unrelated inputs.

---

## 5. Existing Safeguards That Work

All of the following are **[Verified from code]** (and regression-tested at `104/104` passing **[Verified from existing evaluation]**):
1. **Strict upload format/integrity validation** (`prediction_service.py`): size (`<=10 MB`), MIME/ext/format allowlist, `16–8192 px` bounds, `probe.verify()`, decompression-bomb protection, grayscale→RGB normalization, bounded chunked reading in `predict.py`/`analyze.py`.
2. **Official 10-class checkpoint verification** (`efficientnet_classifier.py`): `weights_only=True`, architecture/input-size/`class_names`/`class_to_idx` validation, `strict=True` state dict load, thread-safe lazy singleton + `_inference_lock`.
3. **No client class-index override in `/api/v1/analyze`** (`analyze.py`, `advisory_service.py`): retrieval always derives `class_index` from `prediction_data.prediction.class_index`.
4. **Upfront unsupported-class abstention** (`retrieval_service.py`, `advisory_service.py`): classes `{2, 3, 6, 9}` skip embedding generation and ChromaDB lookup, returning `evidence_status="insufficient"` (`analysis_status="unsupported_class"`).
5. **No silent fallback to legacy collections** (`vector_store.py`, `retrieval_service.py`): if `kisanai_tomato_kb_safe_v2` is absent/empty, returns `evidence_status="empty_index"` instead of touching `kisanai_tomato_kb` or `kisanai_tomato_kb_curated_v1`.
6. **P0 deterministic safety filtering & quarantine** (`evidence_safety.py`, `quarantine_manifest_v2.json`): **0** quarantined chunks and **0** chemical-safety failures in `safe_v2`.
7. **Governance & promotion gate** (`evidence_governance.py`, `evidence_promotion_gate.py`): 8-state lifecycle, separated source verification / full-source inspection / licensing / safety / metadata-safety / human-review gates; **0/29** candidates auto-promoted.
8. **Non-blocking async route execution**: `run_in_threadpool` used in `predict.py`, `retrieve.py`, and `analyze.py`.
9. **Honest disclaimers**: softmax, cosine similarity, and OOD limitations are explicitly disclosed in `prediction_service.py`, `retrieval_service.py`, and `advisory_service.py`.
10. **Traceable citations & safe local-only E5 loading**: `source_id`, `source_title`, `publisher`, `source_url`, `section_or_page`, `class_indices` returned with every hit; `local_files_only=True`.

---

## 6. Remaining Reliability Limitations

1. **No image-quality gate** (blur, darkness, glare, solid/blank images). **[Verified from code]**
2. **No image-domain gate** (non-tomato plants, random objects, screenshots pass straight to disease prediction). **[Verified from code] [Verified from existing evaluation]**
3. **No prediction uncertainty / margin abstention** (low-confidence or tied predictions still trigger retrieval). **[Verified from code]**
4. **No query-intent / agricultural OOD gate** (`100%` OOD false acceptance at `0.35` across EN/HI/TE). **[Verified from code] [Verified from existing evaluation]**
5. **No cross-encoder / semantic relevance verifier** between user query and retrieved English chunks. **[Verified from code]**
6. **Single-chunk classes (`0, 1, 4`)** break intra-class margin heuristics and cap precision/diversity. **[Verified from existing evaluation]**
7. **English-only active corpus (`8` chunks)** creates a ~`0.05` similarity deficit for Hindi/Telugu vs English. **[Verified from existing evaluation]**
8. **No runtime LLM-output safety hook** or automated exclusion wrapper guaranteeing reviewer-only metadata (`known_uncertainty`, `section_or_page` warnings) can never enter future LLM prompts. **[Verified from code]**
9. **Minor code/doc drift items:** **[Verified from code]**
   - `retrieval_service.py:198-203`: empty-result message for a *supported* class still mentions classes `{2, 3, 6, 9}` verbatim, which could confuse API consumers when a supported class falls below threshold.
   - `config.py:34`: `DEBUG: bool = True` default causes `main.py:55` to include raw exception strings on HTTP `500` responses unless overridden in `.env`.
   - `README.md`: still labels current state as Phase 4 Step 2B.

---

## 7. Recommended 5-Stage Reliability Architecture **[Proposed improvement]**

Keep the existing FastAPI + EfficientNet-B0 + E5 + ChromaDB stack intact, inserting lightweight fail-closed gates *before* expensive or risky downstream work:

| Stage | Checks | Trigger Conditions | KisanAI Outcome / `analysis_status` | Downstream Call? |
| --- | --- | --- | --- | --- |
| **A. Image Validation** | Bytes/MIME/ext/dims/integrity *(existing)* **+** blur (Laplacian var), brightness/exposure, low-variance/blank image *(new, OpenCV)* | Corrupt/oversized/bad format → HTTP `400`/`413`/`415`; blurry/dark/blank → HTTP `200` with `analysis_status="poor_image_quality"` (or `422` if contract prefers; preserve existing endpoints!) | Clear retake guidance (*"Please upload a sharp, well-lit close-up of a single tomato leaf."*) | Skip classifier, retrieval, LLM |
| **B. Image-Domain Gate** | Binary/lightweight `tomato_leaf` vs `non_tomato_or_other` check (pre-prediction) | `non_tomato` (e.g., car, document, other crop) or `ambiguous_domain` | `analysis_status="out_of_domain_image"` / `"ambiguous_image"`, `evidence_status="insufficient"`, no disease prediction label presented as diagnosis | Skip disease retrieval & LLM |
| **C. Prediction Reliability** | Existing EfficientNet-B0 (10 classes) **+** calibrated top-1 threshold (temperature-scaled if calibrated) + top-1/top-2 margin + normalized entropy | Low confidence / small top-1/top-2 margin / high entropy | `analysis_status="uncertain_prediction"`, `evidence_status="insufficient"`; return top-3 candidates as *possibilities only* with expert-consult notice | Skip retrieval & LLM *(do NOT force single class)* |
| **D. Retrieval Reliability** | 1) Unsupported-class gate `{2,3,6,9}` *(existing)*; 2) Multilingual agricultural-intent / OOD gate on user `query`; 3) Class-scoped ChromaDB search (`safe_v2`); 4) Cross-encoder / relevance check on `(query, chunk)` pairs; 5) Empty-index check *(existing)* | Unsupported class → `"unsupported_class"`; OOD query → `"out_of_domain_query"`; weak relevance → `"insufficient_evidence"`; empty index → `"empty_index"` | Return `results=[]`, `evidence_status="insufficient"`, never surface unrelated chunks; preserve exact `source_id`, `section_or_page`, `source_url` for valid hits | Skip LLM if `evidence_status != "sufficient"` |
| **E. Future LLM Safety** | Strict evidence-only prompt template; explicit field allowlist (exclude `known_uncertainty`, reviewer notes, quarantined IDs); mandatory citation tags; post-generation `assess_text_safety()` check; refusal if query outside retrieved context | Unverified chemical/dosage/antibiotic detected, missing citations, or LLM abstains | Fall back to raw retrieved excerpts + abstention message; never invent treatments or dosages; keep `prediction`, `retrieval`, and `advisory` strictly separated | N/A (final response) |

---

## 8. Comparison of Technical Solutions

| Solution | How It Works | Limitation Addressed | Pros | Cons | Compute / Local Feasibility (RTX 3050 4 GB) | Dependencies / Downloads | Testing Needs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **1. Lightweight Image-Domain Classifier** *(e.g., frozen MobileNetV3-Small / EfficientNet-B0 binary head or OpenCV+embedding prototype)* | Binary `tomato_leaf` vs `non_tomato_other` gate before disease classifier | Rejects unrelated objects, screenshots, other plants | Directly stops closed-set disease hallucinations; tiny latency (~5–15 ms on CUDA) | Needs curated negative dataset (other plants, soil, objects) + held-out eval to avoid false rejections of real tomato leaves | Very low (<50 MB VRAM; runs easily on CPU/CUDA) | None if PyTorch/torchvision used; requires collecting/labeling negative dataset | Tomato vs non-tomato plants vs objects vs field backgrounds |
| **2. Prediction Uncertainty & Top-1/Top-2 Margin** | Compute entropy, top-1 score, and `top1 - top2` margin (optionally with temperature scaling fitted on val set) | Abstains on ambiguous/blended/low-quality disease predictions | Zero extra model/VRAM; mathematically transparent; deterministic | **Cannot** reliably reject all OOD images alone (deep nets can be overconfident on foreign images); requires labeled validation split to calibrate thresholds | Negligible (<0.1 ms, pure PyTorch/Python) | Zero new dependencies | Calibration ECE, ambiguous/blurry tomato leaves, visual lookalikes (cls 1 vs 4) |
| **3. Class-Aware Retrieval Filtering** *(existing)* | ChromaDB `where={"class_X": True}` + `SUPPORTED_EVIDENCE_CLASSES` | Prevents cross-disease leakage and blocks `{2, 3, 6, 9}` | Already built, zero latency, guarantees class scoping | Does **not** stop OOD user queries (still returns chunks from the predicted class) | Zero extra cost | Already installed | Regression across all 10 classes *(exists)* |
| **4. Cross-Encoder Reranking** *(e.g., `BAAI/bge-reranker-v2-m3` or lighter multilingual MiniLM/mMarco cross-encoder)* | Jointly scores `(query, retrieved_chunk)` token interactions instead of bi-encoder cosine similarity | Directly fixes E5-small anisotropic OOD overlap in EN/HI/TE! | Vastly sharper relevance separation than bi-encoder cosine; works natively on top-5 hits (~5 pairs per request) | Higher latency (~50–250 ms CPU / ~15–60 ms CUDA); larger model download (`bge-reranker-v2-m3` ~2.2 GB vs lightweight ~0.5–1 GB) | Feasible on RTX 3050 4 GB VRAM (use FP16 or lighter multilingual model; `safe_v2` only has 8 chunks so reranking top-5 is fast!) | New local model download required (ESET-safe direct download, no symlinks; check Windows wheel compatibility if extra lib) | Full 126-query EN/HI/TE benchmark + hard-negative OOD + latency test |
| **5. Separate OOD / Agricultural-Intent Classifier** | Lightweight binary classifier (e.g., logistic/MLP head over existing E5-small query embeddings, or small zero-shot/rule+ML router) | Rejects obvious & technical OOD queries *before* retrieval (`Kubernetes`, `Python`, `SQL`, `physics`) | **Reuses already-loaded E5-small embeddings** (zero extra VRAM, <1 ms!); supports EN/HI/TE automatically; very fast | Needs balanced agricultural vs non-agricultural EN/HI/TE training/eval set; weak on borderline lexical hard negatives unless paired with reranker | Minimal (kilobytes for linear probe; ~0.1 ms inference) | Zero new dependencies (`numpy`/PyTorch already installed) | Stratified EN/HI/TE held-out OOD + hard negatives + farmer phrasing |
| **6. Conservative Abstention Rules** | Fail-closed policy: abstain on any failed gate (`poor_image`, `non_tomato`, `uncertain`, `unsupported_class`, `ood_query`, `empty_index`, `low_relevance`) + LLM evidence-only check | Prevents unsafe/fabricated advice across the entire pipeline | Simple, auditable, zero compute, highest safety payoff per line of code | Slightly higher abstention rate until corpus & data improve (safe trade-off for agricultural advisory) | Zero | Zero | End-to-end negative tests for every abstention branch |

### Recommended Simplest Reliable Architecture (No EfficientNet-B0 Replacement Needed!)
Do **not** replace EfficientNet-B0 (`Experiment C`) and do **not** simply raise `RETRIEVAL_MIN_SIMILARITY`. Combine the lightest, highest-ROI layers compatible with the existing stack: **[Proposed improvement]**
1. **OpenCV image-quality gate** (zero new deps — `opencv-python-headless` already installed).
2. **E5-embedding-based lightweight agricultural-intent / OOD gate** (reuses already-loaded E5-small; near-zero RAM/VRAM) + **optional lightweight multilingual cross-encoder reranker** benchmarked on the 126-query EN/HI/TE split (evaluated strictly on calibration vs held-out).
3. **Prediction uncertainty + top-1/top-2 margin abstention** (zero new deps; calibrated later on real validation data).
4. **Lightweight binary `tomato_leaf` vs `non_tomato_other` domain classifier** (only once a clean negative image dataset is collected and verified — do not invent thresholds before data exists!).
5. **Conservative fail-closed abstention rules** + **strict Phase 5 LLM prompt allowlist & output `assess_text_safety()` guard**.

---

## 9. Recommended Implementation Sequence (Later Approved Steps) **[Proposed improvement]**

1. **Step 2 (Zero-Model-Download Quick Wins):** Add deterministic OpenCV image-quality checks (blur/brightness/blank), prediction uncertainty/margin metadata fields (default-permissive or clearly gated once calibrated), fix the minor `retrieval_service.py:201` message wording, and add strict fail-closed `AnalysisStatus` enum values (`poor_image_quality`, `uncertain_prediction`, `out_of_domain_query`, `out_of_domain_image` reserved).
2. **Step 3 (Text OOD & Multilingual Relevance Benchmark):** Expand EN/HI/TE query benchmark (include farmer-style, short, and code-mixed queries), then evaluate **(a)** linear/prototype agricultural-intent classifier over existing E5-small embeddings vs **(b)** a local multilingual cross-encoder reranker on `kisanai_tomato_kb_safe_v2` using strict calibration vs held-out splits.
3. **Step 4 (Image-Domain Gate & Prediction Calibration):** Collect a small licensed/verified negative image set (other crops, weeds, soil, objects, screenshots) + real tomato validation images (for temperature scaling & margin calibration); train/evaluate a lightweight binary tomato-leaf gate alongside EfficientNet-B0 (keeping `Experiment C` unchanged).
4. **Step 5 (Evidence-Safe LLM Prompt Contract & Governance Sprint):** Complete human/licensing clearance for the 29 Phase 4 candidates (in parallel or separately), keep `{2,3,6,9}` disabled until cleared, and enforce strict prompt allowlisting + output `assess_text_safety()` in Phase 5.
5. **Step 6 (Operational Hygiene):** Set `DEBUG=False` for non-dev deployments and update `README.md` status cleanly.

---

## 10. Testing Strategy & Acceptance Criteria

*Existing measured baselines are strictly separated from proposed future targets — no unmeasured results are invented.*

| Test Category | Required Inputs | Existing Baseline **[Verified from existing evaluation]** | Proposed Target **[Proposed improvement]** |
| --- | --- | --- | --- |
| Valid tomato leaf images (all 10 classes) | Real held-out tomato leaf photos (PlantDoc / independent field set; NOT synthetic PNGs) | Experiment C PlantDoc dev: `77.36%` acc (53 imgs; dev only, not independent test) | Confirm zero regression on checkpoint predictions & top-3 ordering |
| Unsupported disease classes (`2, 3, 6, 9`) | Images/queries mapped to `{2, 3, 6, 9}` | `100%` abstention (`0/27` false accepts on benchmark; `4/4` API smoke tests) | **Maintain `100%` abstention (`0%` disease-specific advice)** |
| Other plant images & unrelated objects | Pepper/potato/rice/weed leaves, cars, hands, documents, screenshots | **Not tested / no gate** (solid-green synthetic PNG returned class `7`!) | **≥90–95%** rejection on held-out non-tomato set with ≤5–10% false rejection on valid tomato leaves |
| Blurry, dark, blank & low-quality images | Gaussian-blurred, low-light, overexposed, solid-color images | **Not tested / no gate** | **≥95%** flagged as `poor_image_quality` before inference |
| Ambiguous / borderline images | Multi-symptom / Early-vs-Late-Blight / Septoria-vs-Target-Spot leaves | **Not tested / no margin gate** | High-ambiguity cases return `uncertain_prediction` rather than confident single label |
| Relevant EN/HI/TE agricultural queries | 126-query benchmark + expanded farmer-realistic EN/HI/TE queries | `safe_v2` 48-query labeled subset: `FRR=0.0`, `MRR@5=0.9479` (`EN:0.9688`, `HI:0.9688`, `TE:0.9062`) | **FRR ≤ 10%** per language (EN, HI, TE independently) |
| Irrelevant technical & hard-negative queries | Kubernetes, Python, SQL, physics, math, networking + lexical hard negatives (EN/HI/TE) | **`100%` OOD false accept (`36/36`)** at `0.35` on `safe_v2` | **OOD FAR ≤ 5–10%** overall & **≤ 10%** per language on frozen held-out split *(never tuned on held-out!)* |
| Empty ChromaDB collection | Isolated `tempfile.TemporaryDirectory()` empty store | `evidence_status="empty_index"`, `result_count=0`, no legacy fallback | Maintain **100%** safe abstention, no fallback |
| Missing model checkpoint / embedding dir | Isolated missing paths in tests | HTTP `503`, internal paths hidden | Maintain **100%** `503` without path leakage |
| Safety & metadata isolation | Quarantined chunk IDs, chemical dosages, reviewer-only metadata | `0` quarantined IDs in `safe_v2`; `4` metadata flags blocked by promotion gate | **0** quarantined chunks, **0** unverified dosages, **0** reviewer-metadata leaks |

*(ESET note: continue using `tempfile.TemporaryDirectory()` in all tests — never pytest `tmp_path` or symlinks.)*

---

## 11. Exact Files Expected to Change in Later Steps (Not Modified Now)

- **Image quality & prediction reliability:**
  - `backend/app/core/config.py` (new quality/uncertainty/OOD settings with safe defaults)
  - `backend/app/services/prediction_service.py` (OpenCV quality checks, uncertainty/margin computation)
  - `backend/app/schemas/prediction.py` (optional non-breaking margin/entropy/quality fields)
  - `backend/app/models/efficientnet_classifier.py` (optional return of raw entropy/margin alongside top-k — no architecture change)
- **Domain gate & query OOD:**
  - New: `backend/app/services/image_domain_service.py` (Step 4, after negative data exists)
  - New: `backend/app/services/query_ood_service.py` (Step 3, lightweight intent gate / optional reranker wrapper)
  - `backend/app/services/retrieval_service.py` (integrate query-OOD/reranker gate + clarify line 201 empty-result message)
  - `backend/app/services/advisory_service.py` (route new abstention statuses cleanly)
  - `backend/app/schemas/advisory.py` & `backend/app/schemas/retrieval.py` (extend status enums cleanly while remaining backward compatible)
- **Tests & docs:**
  - New tests: `backend/tests/test_image_quality.py`, `backend/tests/test_query_ood.py`, `backend/tests/test_image_domain.py`
  - Update: `backend/tests/test_predict.py`, `backend/tests/test_retrieval.py`, `backend/tests/test_analyze.py`
  - Update: `README.md`, `backend/.env.example` (reflect Phase 4.5 settings once implemented)
  - Keep untouched: `models/kisanai_efficientnet_b0_experiment_c.pth`, `kisanai_tomato_kb`, `kisanai_tomato_kb_curated_v1`, `kisanai_tomato_kb_safe_v2`, original/curated/safe JSONLs, quarantine manifest.

---

## 12. Risks and Compatibility Considerations

1. **API backward compatibility:** Adding new `AnalysisStatus` / `EvidenceStatus` literals or optional fields inside `PredictionData` must preserve existing `APIResponse` (`status`, `message`, `data`) envelope and existing required fields so tests and future React UI stay compatible.
2. **VRAM budget (`4.29 GB` RTX 3050 Laptop GPU):** EfficientNet-B0 (~16 MB) + `multilingual-e5-small` (~470 MB) fit easily. Adding a huge reranker (e.g., FP32 `bge-reranker-v2-m3` ~2.2 GB+) could crowd VRAM if loaded concurrently with other tasks; prefer FP16 or a smaller multilingual cross-encoder / E5 linear intent head first.
3. **ESET Windows symlink restriction:** Any future model download (reranker/domain classifier) must write ordinary files directly without Hugging Face cache symlinks.
4. **Over-rejection risk on Hindi & Telugu:** Aggressive similarity or margin thresholds disproportionately drop valid HI/TE queries (proven in `threshold_calibration_report.json`: `TE FRR=57.14%` under `C`/`D1`). Always evaluate per-language!
5. **Dataset risk:** Without real negative images (non-tomato plants/objects) and real farmer-style EN/HI/TE queries, any trained OOD/domain classifier risks overfitting to developer-authored synthetic examples.
6. **Latency:** Adding synchronous CPU-heavy checks could slow endpoints; keep all new inference/OpenCV checks inside `run_in_threadpool` (already used in `predict.py`, `retrieve.py`, `analyze.py`).
7. **Governance & regulatory risk:** Do not treat reliability hardening or passing `assess_text_safety()` as CIB&RC regulatory approval or clinical certainty.

---

## 13. Final Readiness Assessment

**Verdict: `NOT READY FOR UNGUARDED FARMER-FACING DEPLOYMENT — READY FOR PHASE 4.5 RELIABILITY HARDENING (STEP 2+)`**

- **What works safely today:** File/format validation, 10-class EfficientNet-B0 inference with honest disclaimers, server-side class locking, P0 chemical safety quarantine (`safe_v2` = 8 clean chunks), upfront abstention on `{2, 3, 6, 9}`, no silent fallback, and strict Phase 4 Step 5 governance gates (`0/29` candidates auto-approved).
- **Blocking gaps before connecting an unguarded LLM or real farmers:**
  1. `100%` OOD query false acceptance (`36/36`) across EN/HI/TE — irrelevant questions currently return tomato chunks to any downstream LLM.
  2. Zero image-quality and image-domain checks — non-tomato / solid-color / blurry images receive confident tomato disease predictions and trigger evidence retrieval.
  3. Zero prediction uncertainty / margin abstention.
  4. Tiny 8-chunk English-only corpus (4 unsupported classes `{2, 3, 6, 9}`, 3 single-chunk classes `{0, 1, 4}`).
- **Recommended next action:** Proceed to **Phase 4.5 – Step 2** only after user approval (start with zero-download OpenCV image-quality checks, uncertainty/margin surfacing, and fail-closed abstention design; keep EfficientNet-B0, `kisanai_tomato_kb_safe_v2`, and threshold `0.35` unchanged until calibrated alternatives pass held-out EN/HI/TE evaluation).

---

*Audit completed strictly read-only. No fixes implemented, no dependencies installed, no ChromaDB collections modified, no Git staging/commit/push performed.*
