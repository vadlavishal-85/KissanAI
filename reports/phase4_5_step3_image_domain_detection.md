# KisanAI — Phase 4.5, Step 3: Tomato Leaf vs Non-Tomato Image Detection

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Status:** **BLOCKED ON TRAINING DATA — SAFE INACTIVE INTEGRATION INTERFACE IMPLEMENTED**
- **Ready to Activate Domain Detection?** **`NO`** (zero positive and zero negative images exist in the repository; no domain model trained or activated)

---

## 1. Files Inspected
- `backend/app/services/image_quality_service.py`
- `backend/app/services/prediction_service.py`
- `backend/app/models/efficientnet_classifier.py`
- `backend/app/services/advisory_service.py`
- `backend/app/api/predict.py` & `backend/app/api/analyze.py`
- `backend/app/core/config.py`
- Full recursive workspace scan of `data/`, `models/`, `notebooks/`, `reports/`, `scripts/`
- `reports/phase4_5_reliability_audit.md` & `reports/phase4_5_step2_image_quality.md`
- Git branch, HEAD, staged diff, and full working-tree status

## 2. Available Datasets and Suitability

Full recursive scan (`*.jpg`, `*.jpeg`, `*.png`, `*.webp`, `*.bmp`) excluding `.venv/` and `.git/` returned **zero images**:
- `data/raw/` — **empty** (0 files)
- `data/processed/` — **empty** (0 files)
- `notebooks/` — **empty** (0 files)
- Only checkpoints present:
  - `models/kisanai_efficientnet_b0_experiment_c.pth` (`16,391,653` bytes — 10-class disease classifier)
  - `models/embeddings/multilingual-e5-small/model.safetensors` (`470,641,600` bytes — text embedding model)
- **No unauthorized datasets were downloaded**, and no Kaggle datasets were moved to local storage.
- **Data quality / duplicates / leakage / licensing:** Not applicable — no local image datasets exist yet to audit.

## 3. Positive and Negative Image Counts

| Category | Available Locally | Missing for Training & Held-Out Eval |
| --- | ---: | --- |
| **Positive (`tomato_leaf`)** — healthy + diseased tomato leaves across backgrounds, lighting, angles | **0** | Yes — recommend diverse lab + field tomato leaf photos (e.g., licensed subsets of PlantVillage/PlantDoc/field photos, duplicate-audited!) |
| **Negative (`non_tomato_other`)** — other crop leaves, weeds/other plants, humans, animals, buildings, food, everyday objects, unrelated photos | **0** | Yes — especially **hard negatives** (other crop leaves like potato, pepper, eggplant, rice, weeds) plus general natural/indoor objects |

Because suitable data is **not** available:
- No labels were fabricated.
- No arbitrary/synthetic images were used for training.
- No color thresholds were added as a tomato detector.
- Disease-class softmax was **never** used as domain validation.
- No untrained model was activated.

## 4. Evaluation of Domain-Detection Approaches & Selected Architecture

| Approach | Accuracy Potential | Training Data Needed | Inference Speed (RTX 3050 4 GB / CPU) | Model Size | Dependencies | Pros / Cons |
| --- | --- | --- | --- | --- | --- | --- |
| **A. Lightweight binary CNN from scratch** | Low–moderate | Very high (prone to overfitting) | Fast (~2–5 ms CUDA / ~15 ms CPU) | Small (~2–10 MB) | PyTorch (installed) | Needs far more data than transfer learning; poor generalization to unseen objects |
| **B. Pretrained image encoder + linear/MLP head** | High for general objects; moderate–high for fine-grained crop leaves | Low–moderate (hundreds–low thousands) | Moderate (depends on encoder) | Large if CLIP/DINOv2 (`300 MB–1.2 GB`) | Extra download; ESET-safe direct download needed | Strong open-world rejection, but larger VRAM/disk footprint |
| **C. Transfer learning with lightweight pretrained backbone (`MobileNetV3-Small` or `EfficientNet-B0` binary head)** | **High** (strong balance on hard crop-leaf negatives!) | Moderate (balanced pos + hard neg, split cleanly with dedup) | **Very fast** (~2–5 ms CUDA / ~15–25 ms CPU) | **Small** (`~6–16 MB` `.pth`) | **Zero new dependencies** (`torchvision` already installed) | Matches existing PyTorch/checkpoint conventions; tiny VRAM; easy CPU fallback |
| **D. Color / green-ratio heuristics** | **Unacceptable** (rejected) | None | Negligible | 0 MB | None | Fails on diseased brown/yellow leaves, green shirts, grass, pepper leaves — **explicitly forbidden** |

**Selected architecture (ready in interface, NOT yet trained):** **Option C — `MobileNetV3-Small` binary transfer-learning head** (also accepts `efficientnet_b0` via `SUPPORTED_DOMAIN_ARCHITECTURES` in `image_domain_service.py`). Preserves the existing 10-class EfficientNet-B0 disease classifier completely unchanged.

## 5. Training and Evaluation Results
- **Training performed:** **None** (0 positive, 0 negative images available).
- **Held-out precision / recall / F1 / confusion matrix:** **Unavailable — not invented.**

## 6. Model Metadata and Checkpoint Location
- **Expected future checkpoint path:** `models/kisanai_tomato_domain_classifier.pth` (automatically git-ignored by `models/*.pth`).
- **Currently exists on disk?** **No.**
- **Required checkpoint contract enforced by `TomatoLeafDomainClassifier._validate_checkpoint()`:**
  - `weights_only=True`
  - `validated_for_production: True` *(refuses untrained/unvalidated checkpoints with `DomainModelCompatibilityError` / HTTP `503`!)*
  - `architecture` in `("mobilenet_v3_small", "efficientnet_b0")`
  - `class_names == ("non_tomato_other", "tomato_leaf")`
  - `input_size == DOMAIN_MODEL_IMAGE_SIZE` (`224`)
  - `validation_metrics` dict recorded cleanly (optional metadata field)

## 7. API Integration Details
Created **`backend/app/services/image_domain_service.py`** and wired via `validate_image_pipeline()` in `prediction_service.py` and `advisory_service.py`:

1. Existing file/format/size/dimension/integrity validation (`HTTP 400/413/415`).
2. Phase 4.5 Step 2 image-quality validation (`HTTP 422`, always runs **before** domain gate).
3. Phase 4.5 Step 3 tomato-leaf domain gate (`IMAGE_DOMAIN_VALIDATION_ENABLED = False` **by default**):
   - When disabled (**current default**): returns `status="disabled_no_validated_model"`, `is_allowed=True` — **never** rejects genuine farmer images.
   - When enabled with a **validated** model:
     - `p_tomato >= DOMAIN_TOMATO_ACCEPT_THRESHOLD` (`0.70` placeholder, **uncalibrated**) → continue to EfficientNet-B0.
     - `p_non_tomato >= DOMAIN_NON_TOMATO_REJECT_THRESHOLD` (`0.70` placeholder, **uncalibrated**) → reject (`HTTP 422`, `rejected_non_tomato`); never reaches disease inference or retrieval.
     - Low-confidence/ambiguous band → conservative retake message (`HTTP 422`, `ambiguous_domain`, controlled by `DOMAIN_ABSTAIN_ON_AMBIGUOUS=True`).
   - When enabled without a valid/validated checkpoint → fails safely with `HTTP 503` hiding internal filesystem paths.
4. Valid images continue unchanged to EfficientNet-B0 and (for `/analyze`) class-scoped retrieval.

Applied identically to both **`POST /api/v1/predict`** and **`POST /api/v1/analyze`**.

### Files Created / Modified in Step 3
- **Created:**
  - `backend/app/services/image_domain_service.py`
  - `backend/tests/test_image_domain.py`
  - `reports/phase4_5_step3_image_domain_detection.md`
- **Modified:**
  - `backend/app/core/config.py` (added `IMAGE_DOMAIN_*` settings, default **disabled**)
  - `backend/app/services/prediction_service.py` (added `validate_image_pipeline()`)
  - `backend/app/services/advisory_service.py` (switched pre-inference call to `validate_image_pipeline()`)
- **Unchanged:** `efficientnet_classifier.py`, checkpoint, 10-class mapping, all 3 ChromaDB collections, Step 2 `image_quality_service.py`, `test_predict.py`, `test_analyze.py`, `requirements.txt`.

## 8. Automated and Regression Test Results

**Strictly separated reporting:**
- **Unit / mock interface tests (`backend/tests/test_image_domain.py`):** **13/13 PASSED** — covers disabled-by-default pass-through, healthy & diseased tomato accept stubs, other-crop / other-plant / human-animal / building-object / unrelated-photo / ambiguous / low-confidence rejection & conservative abstention, Step 2 quality priority, corrupt `400`, missing-model `503` path hiding, and refusal of `validated_for_production=False` checkpoints. Confirms rejected images never call `get_classifier()`, `predict_leaf_disease()`, or `embed_query()`.
- **Synthetic-image tests (`test_image_quality.py`, etc.):** All pass (included in suite total below).
- **Real-image evaluation:** **NONE — 0 real tomato or non-tomato images exist locally.**
- **Complete backend test suite:** **`pytest backend/tests -v` → `129 passed, 1 warning in 27.59s`** (`116` prior + `13` new).
  - Pre-existing upstream warning only: `chromadb/telemetry/opentelemetry/__init__.py:128: DeprecationWarning: 'asyncio.iscoroutinefunction'`.
- **`pip check`:** **`No broken requirements found.`**

## 9. False-Positive and False-Negative Analysis
- **Real-world FP/FN rates:** **Unavailable** (no real evaluation set exists).
- **Risk noted for future training:** Hard negatives (potato, pepper, eggplant, weed leaves) are the highest risk for false accepts (`non_tomato` passed as `tomato_leaf`); severely diseased/necrotic/yellowed tomato leaves and unusual soil/hand backgrounds are the highest risk for false rejections (`tomato_leaf` rejected as `non_tomato`).

## 10. Known Limitations
1. **Domain gate is currently INACTIVE** (`IMAGE_DOMAIN_VALIDATION_ENABLED=False`) — sharp non-tomato photos still reach EfficientNet-B0 until a real dataset is collected and a model is trained/validated.
2. **Threshold values (`0.70`) are uncalibrated placeholders** and must be tuned on a validation split (never test split) after training.
3. **No open-world guarantee:** Even a binary CNN can produce high confidence on unseen out-of-distribution image styles.

## 11. Git Status
*(Live `git status` recorded after saving this report: branch `main`, HEAD `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`, zero staged files, all Phase 4 + Step 1 + Step 2 + Step 3 changes preserved uncommitted.)*

## 12. Ready to Activate?
**`NO` — BLOCKED ON MISSING DATA.** Activate only after collecting licensed/audited positive + negative images, training with duplicate-free train/val/test splits, achieving acceptable held-out precision/recall/F1 (prioritizing low false rejection of real tomato leaves), calibrating accept/reject/ambiguous thresholds, and setting `validated_for_production=True` inside the saved checkpoint.

## 13. Remaining Work
1. **Dataset preparation (external / Kaggle recommended):** Collect balanced positive tomato leaves (healthy + diseased, lab + field) and diverse negative images (other crop leaves + weeds + humans + animals + buildings + food + everyday objects), deduplicate (SHA-256 / perceptual hash), and split strictly without leakage.
2. **Training & held-out evaluation:** Train `MobileNetV3-Small` binary domain classifier (e.g., on Kaggle GPU, keeping large datasets off personal disk) and save verified checkpoint + metrics to `models/kisanai_tomato_domain_classifier.pth`.
3. **Calibration & activation:** Tune `DOMAIN_TOMATO_ACCEPT_THRESHOLD` and `DOMAIN_NON_TOMATO_REJECT_THRESHOLD` on validation split, evaluate once on held-out test set, then flip `IMAGE_DOMAIN_VALIDATION_ENABLED=True`.
4. **Remaining Phase 4.5 items (out of scope for Step 3):** Prediction uncertainty/margin abstention and multilingual text query OOD/reranking.
