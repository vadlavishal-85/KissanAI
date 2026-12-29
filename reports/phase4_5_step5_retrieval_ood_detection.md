# KisanAI — Phase 4.5, Step 5: Retrieval OOD Detection & Relevance Filtering

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Active Collection:** `kisanai_tomato_kb_safe_v2` (**8** chunks — **unchanged**)
- **Supported / Unsupported Classes:** `{0, 1, 4, 5, 7, 8}` / `{2, 3, 6, 9}` (**unchanged**)
- **Safe Enough for Phase 5 LLM Integration?** **`YES — WITH CONDITIONS`** *(see Section 12)*

> **Verified Results vs Proposed Improvements:** Every benchmark metric, latency number, and test count below was measured directly on the live system with frozen calibration thresholds. Proposed future improvements (multilingual cross-encoder reranking, larger farmer-query benchmark, corpus expansion) are separated explicitly in Section 10.

---

## 1. Files Inspected
- `backend/app/services/retrieval_service.py`, `embedding_service.py`, `vector_store.py`, `advisory_service.py`, `prediction_uncertainty_service.py`
- `backend/app/schemas/retrieval.py` & `backend/app/schemas/advisory.py`
- `backend/app/core/config.py`
- `backend/tests/test_retrieval.py`
- `data/evaluation/retrieval_benchmark.json` & `data/evaluation/retrieval_benchmark_splits.json`
- `data/evaluation/results/threshold_calibration_report.json` & `phase4_step6_safe_v2_multilingual_eval.json`
- `reports/phase4_final_audit.md` & `reports/phase4_5_*.md`

## 2. Root Cause of Retrieval OOD Failures
- `intfloat/multilingual-e5-small` produces normalized vectors inside a compressed positive cone: unrelated EN/HI/TE queries sit near `0.72–0.81` cosine similarity against English tomato chunks (`ood_en_01`: `0.783814`, `ood_hi_09`: `0.814399` on `safe_v2`).
- With `RETRIEVAL_MIN_SIMILARITY=0.35` as the sole gate, **`36/36` (100%)** OOD queries were falsely accepted across EN/HI/TE.
- Raising a single global threshold or using margin-only fails because HI/TE supported queries overlap the OOD band (max TE OOD `0.8056` > min TE supported `0.7573`).

## 3. Selected Architecture & Comparison

| Approach | Multilingual | False Accept Risk | False Reject Risk | Latency / Memory | Extra Downloads / Data | Selected? |
| --- | --- | --- | --- | --- | --- | --- |
| **A. Contrastive E5 Domain-Anchor Intent Gate** (`query: -> query:` top-2 mean margin) | **Native EN/HI/TE** | **Very low** (`1/36 = 2.78%` overall; `1/18 = 5.56%` held-out) | **Very low** (`1/54 = 1.85%` excl. cls 2) | **~0.2 ms** dot product, ~36 KB RAM, **0 extra VRAM** | **None** (reuses loaded E5-small; generic anchors) | **Yes — Primary OOD Gate** |
| **B. Existing E5 similarity threshold (`0.35`)** | Native | High alone (`100%`) | Very low | Existing | None | **Yes — Kept as Layer 2 Relevance Filter** |
| **C. Multilingual cross-encoder reranker** | High | Very low | Low | ~50–250 ms CPU / ~15–60 ms CUDA; ~0.5–2.2 GB VRAM | New download required (unavailable locally) | Proposed future upgrade |
| **D. Keyword blocklist/allowlist** | Fragile across scripts | Medium | High on unseen farmer terms | Negligible | Manual curation | **Rejected** |
| **E. Conservative 3-state abstention (`in_domain` / `ambiguous` / `out_of_domain`)** | Native | Lowers borderline leaks | Safe trade-off | Zero | None | **Yes — Enforced** |

**Why symmetric `query: -> query:` outperformed asymmetric `query: -> passage:` on the 78-query calibration split:**
- `query->passage` (top-2 mean): EN gap `+0.0406`, **HI gap `+0.0124`**, TE gap `+0.0281` (`ood_FAR=1/18` at `0.035`).
- `query->query` (top-2 mean): EN gap **`+0.0374`**, **HI gap `+0.0323`**, TE gap **`+0.0178`** (**`sup_FRR=0/42`, `ood_FAR=0/18` at `0.030`, `0.035`, `0.040`**!).

## 4. Implementation Details
- **Created:** `backend/app/services/query_ood_service.py` — `ContrastiveQueryIntentGate` with 10 generic positive anchors (`4 EN, 3 HI, 3 TE`) and 14 generic negative anchors (`8 EN, 3 HI, 3 TE`) — zero benchmark queries copied.
- **Frozen calibration-only thresholds** (in `backend/app/core/config.py`):
  - `QUERY_OOD_FILTER_ENABLED = True`
  - `QUERY_OOD_TOP_K_ANCHORS = 2`
  - `QUERY_OOD_ACCEPT_MARGIN = 0.035` *(midpoint between calibration `ood_max=+0.0291` and `sup_min=+0.0439`)*
  - `QUERY_OOD_REJECT_MARGIN = 0.010`
  - `QUERY_OOD_MIN_POS_SIMILARITY = 0.70`
- **Strictly separated concepts in `RetrievalData` (`backend/app/schemas/retrieval.py`):**
  - `query_intent_status`: `"in_domain" | "out_of_domain" | "ambiguous" | "not_evaluated"`
  - `query_intent_score`: contrastive margin (`pos - neg`; **not a probability**)
  - `relevance_status`: `"relevant" | "low_relevance" | "not_evaluated"`
  - `evidence_status`: `"sufficient" | "insufficient" | "empty_index"` *(unchanged)*
- **Pipeline order preserved in `advisory_service.py`:** (1) file validation → (2) Step 2 quality → (3) Step 3 optional domain gate (disabled) → (4) EfficientNet-B0 → (5) Step 4 uncertainty → (6) unsupported class check `{2, 3, 6, 9}` → **(7) Step 5 query-intent/OOD & relevance** → (8) evidence sufficiency.
- **Minor fix in `retrieval_service.py`:** corrected empty-result message for supported classes so it no longer mentions `{2, 3, 6, 9}`.
- **Unit-test compatibility:** automatically runs on real E5 embeddings (`embedder._injected_encoder is None`) or whenever an explicit `intent_gate` is injected.

## 5. English, Hindi, and Telugu Benchmark Results *(Verified — Frozen, Zero Leakage)*
Source: git-ignored `data/evaluation/results/phase4_5_step5_ood_eval.json` (`kisanai_tomato_kb_safe_v2`, count `8 -> 8`, unchanged 126-query benchmark & `split_seed=20261225`).

### Before vs After (Full 126-Query Benchmark)
| Metric | Phase 4 Step 6 (`0.35` only) | Phase 4.5 Step 5 (Layered Gate) |
| --- | ---: | ---: |
| **OOD False Accept (Overall)** | `36/36 (100.0%)` | **`1/36 (2.78%)`** *(31 OOD + 4 ambiguous blocked)* |
| **OOD False Accept (EN / HI / TE)** | `12/12` / `12/12` / `12/12` | **`0/12 (0.0%)`** / **`0/12 (0.0%)`** / **`1/12 (8.33%)`** |
| **Supported Intent FRR (excl. Class 2)** | `0/54 (0.0%)` | **`1/54 (1.85%)`** *(1 EN query → `ambiguous`)* |
| **Unsupported Class False Accepts** | `0/27` | **`0/27`** |

### Detailed Split & Language Breakdown

| Split / Language | OOD False Accept | OOD Rej / Amb | Sup FRR (incl. cls 2) | Sup Intent FRR (excl. cls 2) | Unsup FA | P@1 | R@5 | MRR@5 | Class-Match | Intent Abstain Rate |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Full 126 — Overall** | `1/36 (0.0278)` | `31 / 4` | `10/63 (0.1587)` | `1/54 (0.0185)` | 0 | 0.6667 | 0.5873 | 0.7063 | 0.8413 | 0.2857 |
| Full 126 — **EN** | `0/12 (0.0000)` | `11 / 1` | `4/21 (0.1905)` | `1/18 (0.0556)` | 0 | 0.6667 | 0.5714 | 0.6905 | 0.8095 | 0.3095 |
| Full 126 — **HI** | `0/12 (0.0000)` | `10 / 2` | `3/21 (0.1429)` | `0/18 (0.0000)` | 0 | 0.7143 | 0.5952 | 0.7381 | 0.8571 | 0.2857 |
| Full 126 — **TE** | `1/12 (0.0833)` | `10 / 1` | `3/21 (0.1429)` | `0/18 (0.0000)` | 0 | 0.6190 | 0.5952 | 0.6905 | 0.8571 | 0.2619 |
| **Calibration (78) — Overall** | `0/18 (0.0000)` | `16 / 2` | `6/42 (0.1429)` | `0/36 (0.0000)` | 0 | 0.7381 | 0.6071 | 0.7619 | 0.8571 | 0.2308 |
| **Held-Out (48) — Overall** | **`1/18 (0.0556)`** | `15 / 2` | `4/21 (0.1905)` | **`1/18 (0.0556)`** | 0 | 0.5238 | 0.5476 | 0.5952 | 0.8095 | 0.3750 |
| Held-Out — **EN** | `0/6 (0.0000)` | `5 / 1` | `2/7 (0.2857)` | `1/6 (0.1667)` | 0 | 0.4286 | 0.5000 | 0.5000 | 0.7143 | 0.4375 |
| Held-Out — **HI** | `0/6 (0.0000)` | `5 / 1` | `1/7 (0.1429)` | `0/6 (0.0000)` | 0 | 0.5714 | 0.5714 | 0.6429 | 0.8571 | 0.3750 |
| Held-Out — **TE** | `1/6 (0.1667)` | `5 / 0` | `1/7 (0.1429)` | `0/6 (0.0000)` | 0 | 0.5714 | 0.5714 | 0.6429 | 0.8571 | 0.3125 |

- **Exact held-out miss details (NOT re-tuned to avoid overfitting!):**
  - **1 OOD false accept:** `ood_te_12` (`te`, `science_physics`, lexical hard negative, `score=0.035665` — barely over `0.035`).
  - **1 supported intent miss:** `cls7_en_03` (`en`, class `7`, `score=0.028127` → cleanly routed to **`ambiguous`**, NOT `out_of_domain`).

### Extra Out-of-Benchmark Category Probes *(Verified)*
| Category | Intent Status | Score | Evidence Status | Results |
| --- | --- | ---: | --- | ---: |
| `cultivation_en` (spacing & nursery hygiene) | `in_domain` | `+0.0685` | `sufficient` | 5 |
| `cultivation_hi` (रोपाई और नर्सरी देखभाल) | `in_domain` | `+0.1316` | `sufficient` | 5 |
| `cultivation_te` (నారుమడి సంరక్షణ మరియు సాగు) | `in_domain` | `+0.1054` | `sufficient` | 5 |
| `general_unrelated_en` (cricket / movie) | `out_of_domain` | `-0.0418` | `insufficient` | 0 |
| `general_unrelated_hi` (stock market / movie) | `out_of_domain` | `-0.0500` | `insufficient` | 0 |
| `general_unrelated_te` (cricket / movie) | `out_of_domain` | `-0.0306` | `insufficient` | 0 |
| `ambiguous_short_en` (*"Spots appeared today..."*) | `ambiguous` | `+0.0111` | `insufficient` | 0 |

## 6. Latency and Resource Measurements *(NVIDIA RTX 3050 Laptop GPU, 4.29 GB VRAM)*
- Cold E5-small load + warmup: `8,823.68 ms` (one-time)
- One-time domain-anchor cache build (24 short anchors): **`512.82 ms`** (~36 KB cached vectors, **0 extra VRAM**)
- Average end-to-end query (embed + intent gate + ChromaDB search): **`20.02 ms`** (max `63.91 ms`)

## 7. Automated Test Results *(Verified)*
- Added **`backend/tests/test_query_ood.py`** (**6** tests covering EN/HI/TE/OOD/ambiguous/NaN anchor scoring, vector-search short-circuiting, separate `low_relevance` status, `/analyze` pipeline ordering, empty/invalid queries, and missing collection `empty_index`).
- **Complete suite (`pytest backend/tests -v`):** **`150 passed, 1 warning in 28.13s`** (`144` prior + `6` new; pre-existing upstream `chromadb` `asyncio.iscoroutinefunction` deprecation warning only).
- **`pip check`:** **`No broken requirements found.`**

## 8. Changes to API Behaviour
- Backward-compatible optional fields added to `RetrievalData`: `query_intent_status`, `query_intent_score`, `relevance_status`.
- New `AnalysisStatus` values in `AnalyzeData`: `"out_of_domain_query"`, `"ambiguous_query"`.
- Both `POST /api/v1/retrieve` and `POST /api/v1/analyze` still return HTTP `200` with `evidence_status="insufficient"` and `results=[]` when a query is `out_of_domain` or `ambiguous` (and skip ChromaDB search completely).

## 9. Remaining Limitations & Proposed Future Improvements
- **Verified limitations:**
  1. Benchmark is still small (**126** developer-authored queries; `18` held-out OOD queries carry sampling variance) and lacks real farmer-authored, noisy, or code-mixed queries.
  2. One Telugu lexical hard negative (`ood_te_12`, `+0.035665`) slipped past `0.035`.
  3. Active corpus remains **8** English-only chunks; classes `{2, 3, 6, 9}` remain unsupported.
  4. `intent_score` is a cosine margin, not a calibrated probability.
- **Proposed future improvements (not implemented):**
  1. Expand benchmark with real farmer/code-mixed EN/HI/TE queries (including Hinglish/Tenglish).
  2. Evaluate a lightweight local multilingual cross-encoder reranker if stronger pairwise `(query, chunk)` verification is needed in Phase 5+.
  3. Clear Phase 4 candidate evidence governance to grow `safe_v2` beyond 8 chunks.

## 10. Git Status
*(Live `git status` recorded after writing this report: branch `main`, HEAD `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`, zero staged files; all prior Phase 4 & 4.5 work preserved uncommitted.)*

## 11. Safe Enough for Phase 5 LLM Integration?
**`YES — WITH CONDITIONS`:**
- **Ready:** OOD false acceptance dropped from **`100%` (`36/36`) to `2.78%` (`1/36`) overall / `5.56%` (`1/18`) held-out**, with zero new downloads and `20 ms` avg latency; `out_of_domain`, `ambiguous`, `uncertain_prediction`, `abstained_prediction`, and `unsupported_class` all short-circuit before evidence retrieval.
- **Required Phase 5 conditions:**
  1. Only invoke the LLM when `evidence_status == "sufficient"` AND `query_intent_status == "in_domain"`.
  2. Enforce strict evidence-only prompt grounding, citation tracking, exclusion of reviewer-only metadata, and post-generation `assess_text_safety()`.
  3. Do not treat `intent_score`, cosine similarity, or softmax as calibrated probabilities, and keep `{2, 3, 6, 9}` disabled until governance clears new evidence.
