# KisanAI — Phase 4.5, Step 4: Prediction Uncertainty & Confidence-Based Abstention

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Status:** Complete (**Implemented — model remains uncalibrated; zero validation images locally**)

> **Label Legend**
> - **[Verified from code]** — Directly confirmed in repository source files or checkpoint inspection.
> - **[Verified from evaluation]** — Directly confirmed by executed pytest/command outputs.
> - **[Implemented but uncalibrated]** — Active code/threshold whose reliability has not been fitted on independent labeled data.
> - **[Requires future real-world validation]** — Blocked on real labeled validation/test tomato datasets.

---

## 1. Files Inspected
- `backend/app/models/efficientnet_classifier.py`
- `backend/app/services/prediction_service.py`
- `backend/app/services/advisory_service.py`
- `backend/app/services/image_quality_service.py`
- `backend/app/services/image_domain_service.py`
- `backend/app/api/predict.py` & `backend/app/api/analyze.py`
- `backend/app/schemas/prediction.py` & `backend/app/schemas/advisory.py`
- `backend/app/core/config.py`
- `models/kisanai_efficientnet_b0_experiment_c.pth` (read-only metadata inspection)
- `reports/phase4_5_reliability_audit.md`, `reports/phase4_5_step2_image_quality.md`, `reports/phase4_5_step3_image_domain_detection.md`

## 2. Existing Prediction Behaviour & Checkpoint Metadata
- **Checkpoint keys [Verified from code]:** `['architecture', 'ashish_val_accuracy', 'best_epoch', 'best_selection_loss', 'class_names', 'class_to_idx', 'input_size', 'model_state_dict', 'original_val_accuracy']` (`360` state_dict tensors).
  - `best_epoch`: `8`
  - `best_selection_loss`: `0.08184028024543165`
  - `original_val_accuracy`: `99.26778242677824`
  - `ashish_val_accuracy`: `95.30586766541823`
- **No calibration metadata present [Verified from code]:** No `temperature`, `is_calibrated`, ECE, or reliability-diagram data exists inside the checkpoint.
- **No local validation dataset [Verified from code]:** `0` images exist under `data/`.
- **Prior behaviour [Verified from code]:** Raw logits were converted via `F.softmax(logits, dim=1)` into top-3 predictions; `analyze_leaf_image()` always passed `prediction.class_index` into retrieval without checking score, margin, or entropy.

## 3. Uncertainty Metrics Implemented
Created **`backend/app/services/prediction_uncertainty_service.py`** evaluating the complete **10-class softmax probability vector** in a single inference pass (zero extra forward passes):
- **`top1_score`** — highest uncalibrated model softmax score **[Implemented but uncalibrated]**
- **`top2_score`** — second-highest uncalibrated model softmax score **[Implemented but uncalibrated]**
- **`margin`** — `top1_score - top2_score` **[Implemented but uncalibrated]**
- **`entropy`** — Shannon predictive entropy $H(p)$ in nats **[Implemented but uncalibrated]**
- **`normalized_entropy`** — $H(p) / \ln(10) \in [0, 1]$ **[Implemented but uncalibrated]**
- **`is_calibrated`** — `False` (reads optional checkpoint `temperature` + `is_calibrated=True` only when genuinely present) **[Verified from code]**
- **`thresholds_validated`** — `False` (`UNCERTAINTY_THRESHOLDS_VALIDATED=False`) **[Verified from code]**
- **`calibration_status`** — `"uncalibrated_no_validation_data"` **[Verified from code]**
- **`prediction_consistency`** — `"not_available_single_pass"` (avoids redundant multi-pass inference cost; no MC-dropout calibration data exists) **[Verified from code]**

Strict validation guards reject `NaN`, `±inf`, negative values (`< -1e-6`), wrong class counts, empty vectors, zero sums, or sums outside `[0.99, 1.01]` via `InvalidProbabilityDistributionError`. Exact zeros are skipped cleanly to avoid `0 * log(0)`.

## 4. Mathematical Explanations
For the complete 10-class probability vector $p = (p_0, \dots, p_9)$ with $p_i \ge 0$, $\sum_i p_i = 1$, and sorted values $p_{(1)} \ge p_{(2)} \ge \dots \ge p_{(10)}$:

- **Top-1/top-2 margin:** $m = p_{(1)} - p_{(2)} \in [0, 1]$
- **Predictive entropy (nats):** $H(p) = -\sum_{i:\,p_i > 0} p_i \ln(p_i) \in [0, \ln(10)]$
- **Normalized entropy:** $H_{\text{norm}}(p) = \frac{H(p)}{\ln(10)} \in [0, 1]$ (where $0$ = completely peaked, $1$ = uniform across all 10 classes)

**Terminology note:** Softmax scores are **uncalibrated model scores**, not calibrated probabilities or confirmed diagnoses.

## 5. Conservative 3-State Abstention Policy **[Implemented but uncalibrated]**

| Outcome | Trigger Conditions (any triggers state) | Retrieval / Advice Allowed? |
| --- | --- | --- |
| **`abstained`** | `top1 < 0.25` OR `margin < 0.05` OR `normalized_entropy > 0.85` | **No** — skips embedding & retrieval (`analysis_status="abstained_prediction"`, `evidence_status="insufficient"`) |
| **`uncertain`** | `top1 < 0.45` OR `margin < 0.12` OR `normalized_entropy > 0.70` | **No** — skips embedding & retrieval (`analysis_status="uncertain_prediction"`, `evidence_status="insufficient"`) |
| **`accepted`** | None of the above triggered | **Subject to all downstream gates** (unsupported-class `{2, 3, 6, 9}`, retrieval, etc.) |

`abstained` is checked before `uncertain`. Defaults are intentionally conservative so genuine tomato leaf photos are not aggressively rejected prior to real calibration data.

## 6. Threshold Calibration Status
- **Temperature scaling:** **Not applied** — no independent labeled validation dataset exists locally (`0` images in `data/`). **[Requires future real-world validation]**
- **ECE / reliability diagrams / class-wise recall / margin & entropy histograms:** **Unavailable — not invented.** **[Requires future real-world validation]**
- **Settings status:** `UNCERTAINTY_THRESHOLDS_VALIDATED = False`. **[Verified from code]**

## 7. API Integration Details **[Verified from code]**
1. File/format/integrity checks (`400/413/415`).
2. Step 2 image-quality validation (`422`).
3. Step 3 domain gate (disabled by default; `IMAGE_DOMAIN_VALIDATION_ENABLED=False`).
4. EfficientNet-B0 single-pass inference (`all_probabilities` returned internally by `efficientnet_classifier.py`).
5. `evaluate_prediction_uncertainty()` attaches optional **`uncertainty: PredictionUncertainty`** inside `PredictionData` (fully backward-compatible on `POST /api/v1/predict` and `POST /api/v1/analyze`).
6. In `advisory_service.py`: if `uncertainty.status in ("uncertain", "abstained")`, embedding and ChromaDB lookup are skipped completely, returning `evidence_status="insufficient"` and `analysis_status="uncertain_prediction"` or `"abstained_prediction"`.
7. Internal model paths and exceptions remain hidden on errors (`503`/`500`).

### Files Created / Modified in Step 4
- **Created:** `backend/app/services/prediction_uncertainty_service.py`, `backend/tests/test_prediction_uncertainty.py`, `reports/phase4_5_step4_prediction_uncertainty.md`.
- **Modified:** `backend/app/core/config.py`, `backend/app/models/efficientnet_classifier.py`, `backend/app/schemas/prediction.py`, `backend/app/schemas/advisory.py`, `backend/app/services/prediction_service.py`, `backend/app/services/advisory_service.py`.
- **Unchanged:** checkpoint `.pth`, 10-class mapping, all 3 ChromaDB collections, Step 2/Step 3 services, existing tests (`test_predict.py`, `test_analyze.py`, etc.), `requirements.txt`.

## 8. Supported & Unsupported Class Handling **[Verified from code]**
- Supported evidence classes: **`{0, 1, 4, 5, 7, 8}`** — unchanged.
- Unsupported evidence classes: **`{2, 3, 6, 9}`** — unchanged.
- High top-1 score (`0.91`, large margin) on an unsupported class (e.g., class `2` Late Blight) still returns `analysis_status="unsupported_class"`, `supported_class=False`, `evidence_status="insufficient"`, and **zero** embedding/retrieval calls.

## 9. Automated Test Results **[Verified from evaluation]**
Added **`backend/tests/test_prediction_uncertainty.py`** (**15 tests** — all **15/15 PASSED**):
- High top-1 + large margin + low entropy (`accepted`, `is_calibrated=False`, `thresholds_validated=False`)
- High top-1 + small margin (`uncertain`)
- Similar top-1/top-2 scores (`abstained`)
- Uniform 10-class high entropy (`abstained`, `H = ln(10)`, `norm_entropy = 1.0`)
- Numerical stability (exact zeros, tiny float drift & `-1e-8` clamping)
- Invalid probability distributions (empty, length 1, length 2 vs 10, `NaN`, `inf`, negative, sum `2.0`, sum `0.0`)
- Both `/api/v1/predict` and `/api/v1/analyze` routing for `accepted`, `uncertain` (zero embedding calls), `abstained` (zero embedding calls), and high-score unsupported class `2` (`unsupported_class`, zero embedding calls)
- Missing checkpoint `503` path hiding and Step 2 solid-green `422` preservation

## 10. Full Regression Test Results **[Verified from evaluation]**
- **`pytest backend/tests -v`:** **`144 passed, 1 warning in 27.38s`** (`129` prior + `15` new).
- Pre-existing upstream warning only: `chromadb/telemetry/opentelemetry/__init__.py:128: DeprecationWarning: 'asyncio.iscoroutinefunction'`.
- **`pip check`:** **`No broken requirements found.`**

## 11. Evaluation Results
- **Independent labeled validation/test data:** **NONE locally** (`0` images in `data/`).
- No accuracy, calibration, ECE, or reliability-diagram numbers are invented.

## 12. Known Limitations
1. **Model remains uncalibrated** — high softmax scores can still occur on ambiguous or OOD images (e.g., sharp non-tomato photos while Step 3 domain gate is disabled). **[Requires future real-world validation]**
2. **Thresholds are conservative & unvalidated** — must be tuned on a held-out validation split before claiming target FRR/error rates. **[Implemented but uncalibrated]**
3. **Single-pass uncertainty only** — does not capture epistemic variance from MC-dropout or test-time augmentation. **[Verified from code]**

## 13. Git Status
*(Live `git status` recorded after writing this report: branch `main`, HEAD `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`, zero staged files, all Phase 4 + Phase 4.5 Steps 1–4 changes preserved uncommitted.)*

## 14. Remaining Work
1. Collect/use an independent labeled tomato validation set to fit **temperature scaling**, compute **ECE** / reliability diagrams, and validate abstention/uncertainty thresholds (never tuning on the test split).
2. Complete Step 3 domain dataset & classifier training to reject sharp non-tomato photographs upstream.
3. Address **retrieval OOD detection** (`100%` false acceptance at `0.35` across EN/HI/TE) in a separate future step.
4. Complete governance/licensing clearance for the 29 Phase 4 candidate evidence records before expanding `kisanai_tomato_kb_safe_v2` or enabling `{2, 3, 6, 9}`.
