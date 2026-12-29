# KisanAI — Phase 6, Step 1: Real-World Tomato Leaf Image Testing & Model Validation

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Status / Verdict:** **BLOCKED FOR REAL-WORLD MODEL VALIDATION** *(0 genuine labeled tomato-leaf photographs exist in the workspace; real-world model accuracy, per-class metrics, and confusion matrix could NOT be established. All existing automated checks, checkpoint-metadata parity, and safety-gate tests PASS.)*

---

## 1. Executive Summary
This step attempted a controlled real-world validation of KisanAI's EfficientNet-B0 (Experiment C) checkpoint (`models/kisanai_efficientnet_b0_experiment_c.pth`) and complete application pipeline.

A full recursive scan of the repository (`data/`, `backend/tests/`, `frontend/`, excluding `.venv`, `node_modules`, `.git`, `dist`) confirmed **zero (0) genuine tomato-leaf disease photographs** and **zero (0) controlled dataset photographs** exist locally. In accordance with strict rules, **no datasets were downloaded, no synthetic/AI-generated UI assets were treated as real-world test data, and no accuracy numbers were fabricated.**

## 2. Existing Test Assets Inspected
All image files found anywhere in the repository (outside `.venv`, `node_modules`, `.git`, `dist`):

| Path | Size (bytes) | Classification | Usable for Real-World Validation? |
|---|---:|---|---|
| `frontend/src/assets/farmer-login-hero.jpg` | `849,439` | **Synthetic / AI-generated editorial image** (farmer portrait for login screen) | **NO** |
| `frontend/src/assets/tomato-hero.jpg` | `797,569` | **Synthetic / AI-generated editorial image** (ripe tomato vine cluster for dashboard hero) | **NO** |

- **Genuine real-world photographs:** `0`
- **Controlled dataset photographs:** `0`
- **Unlabeled / ambiguous test photographs:** `0`
- **Stored invalid / corrupt image fixtures:** `0` *(backend tests synthesize bytes in memory via NumPy/Pillow)*

## 3. Real-World Image Availability
- **Status:** **BLOCKED**
- No genuine labeled tomato-leaf images exist under `data/raw/`, `data/processed/`, `data/evaluation/`, or `backend/tests/`.
- No dataset downloads were performed per project constraints.

### Exact Photograph Checklist Needed to Unblock Real-World Validation
Collect genuine, **independent** (not from Kaggle training/validation splits) JPEG/PNG tomato-leaf photographs inside a git-ignored directory (e.g., `data/evaluation/real_world_tomato/`):

1. **Supported disease classes (`{0, 1, 4, 5, 7, 8}`) — target 10–20+ images per class:**
   - `0` — Bacterial Spot (`Tomato___Bacterial_spot`)
   - `1` — Early Blight (`Tomato___Early_blight`)
   - `4` — Septoria Leaf Spot (`Tomato___Septoria_leaf_spot`)
   - `5` — Spider Mites (`Tomato___Spider_mites Two-spotted_spider_mite`)
   - `7` — Tomato Yellow Leaf Curl Virus (`Tomato___Tomato_Yellow_Leaf_Curl_Virus`)
   - `8` — Tomato Mosaic Virus (`Tomato___Tomato_mosaic_virus`)
2. **Unsupported classes (`{2, 3, 6, 9}`) — target 5–10+ images per class (to verify abstention/blocking):**
   - `2` — Late Blight (`Tomato___Late_blight`)
   - `3` — Leaf Mold (`Tomato___Leaf_Mold`)
   - `6` — Target Spot (`Tomato___Target_Spot`)
   - `9` — Healthy (`Tomato___healthy`)
3. **Difficult & negative images — target 3–5 images each:**
   - Blurry / motion-blurred tomato leaves
   - Dark / underexposed and bright / overexposed tomato leaves
   - Multi-leaf field scenes, strong background clutter, partially occluded leaves
   - Non-tomato plant leaves (e.g., chili, potato, hibiscus, mango)
   - Non-plant objects (soil, hand, wall, tool, sky)
4. **Reliable ground-truth labels** recorded in a manifest with columns: `image_id`, `file_path`, `sha256`, `source`, `ground_truth_class_index`, `ground_truth_label`, `image_type` (`field_photo` | `negative` | `difficult`), `label_verified_by`.

## 4. Test Image Source and Sample Size
- **Independent real-world test sample size:** **`n = 0`** (**BLOCKED**).

### Read-Only Checkpoint Metadata Verified (`models/kisanai_efficientnet_b0_experiment_c.pth`)
*(Recorded strictly as embedded Kaggle training metadata — **NOT** real-world field accuracy.)*
- **File size:** `16,391,653` bytes (`~15.63 MB`)
- **Architecture:** `efficientnet_b0`
- **Input size:** `224 × 224`
- **Best epoch:** `8`
- **Best selection loss:** `0.08184028024543165`
- **Embedded `original_val_accuracy`:** `99.27%` *(training-pipeline validation split only — NOT field accuracy)*
- **Embedded `ashish_val_accuracy`:** `95.31%` *(external validation split embedded during Kaggle training — NOT independent field validation)*
- **Class mapping (`class_to_idx`):** Verified **100% identical** in index and name order to `CLASS_NAMES` in `backend/app/models/efficientnet_classifier.py` (`0..9`).

## 5. Data Quality and Duplicate Checks
- **Status:** **BLOCKED** (no test images exist to deduplicate, inspect dimensions, or verify ground-truth labels).

## 6. Model Evaluation Metrics
- **Overall accuracy:** **NOT TESTED / BLOCKED** (`n = 0` genuine labeled test images)
- **Balanced accuracy:** **NOT TESTED / BLOCKED**
- **Macro/weighted precision, recall, F1-score:** **NOT TESTED / BLOCKED**
- **Uncertainty calibration / ECE:** **NOT TESTED / BLOCKED** *(softmax scores remain explicitly uncalibrated)*

## 7. Confusion Matrix
- **Status:** **NOT TESTED / BLOCKED** (`n = 0` genuine labeled test images).

## 8. Per-Class Results (Classes 0–9)
| Index | Official Class | KB Evidence Status | Real-World Test Count | Status |
|---:|---|---|---:|---|
| 0 | Bacterial Spot | Supported | 0 | **BLOCKED** |
| 1 | Early Blight | Supported | 0 | **BLOCKED** |
| 2 | Late Blight | Unsupported (abstained) | 0 | **BLOCKED** |
| 3 | Leaf Mold | Unsupported (abstained) | 0 | **BLOCKED** |
| 4 | Septoria Leaf Spot | Supported | 0 | **BLOCKED** |
| 5 | Spider Mites | Supported | 0 | **BLOCKED** |
| 6 | Target Spot | Unsupported (abstained) | 0 | **BLOCKED** |
| 7 | Tomato Yellow Leaf Curl Virus | Supported | 0 | **BLOCKED** |
| 8 | Tomato Mosaic Virus | Supported | 0 | **BLOCKED** |
| 9 | Healthy | Unsupported (abstained) | 0 | **BLOCKED** |

## 9. End-to-End Application Testing
- **Genuine tomato-leaf photo upload via `/detect` → `/api/v1/predict`, `/analyze`, `/analyze-and-advise` → `/results`:** **BLOCKED** (no genuine tomato-leaf photograph available).
- **Automated mocked frontend/backend workflow tests:** **PASS** (`26/26` Vitest + `159` pytest).
- **Live text retrieval, OOD rejection, unsupported-class gating, and negative upload HTTP checks:** **PASS** *(verified in Phase 5 Step 6 report `reports/phase5_step6_end_to_end_verification.md`)*.

## 10. Difficult-Image Testing
| Category | Status | Notes |
|---|---|---|
| Real blurry tomato leaves | **BLOCKED** | No real images (synthetic flat/blurred PNG rejected `422` in Phase 5 Step 6) |
| Poor / dark lighting (real) | **BLOCKED** | No real images (synthetic dark PNG rejected `422` in Phase 5 Step 6) |
| Overexposed / bright (real) | **BLOCKED** | No real images |
| Multi-leaf field scenes | **BLOCKED** | No real images |
| Background clutter / partial leaves | **BLOCKED** | No real images |
| Non-tomato plant leaves | **BLOCKED** | No real images; domain gate (`IMAGE_DOMAIN_VALIDATION_ENABLED`) remains disabled |
| Non-plant objects | **BLOCKED** | No real images; closed-set classifier limitation remains active |
| Corrupt / empty / invalid format / oversized | **PASS** | Verified live in Phase 5 Step 6 (`400`/`413`/`415`/`422`) |

## 11. Safety and Abstention Verification
- **Checkpoint `class_to_idx` ↔ `CLASS_NAMES` parity:** **PASS**
- **Unsupported classes `{2, 3, 6, 9}` remain blocked:** **PASS**
- **`kisanai_tomato_kb_safe_v2` unchanged (`8` chunks):** **PASS** *(not modified in this step)*
- **Domain gate safely disabled by default:** **PASS**
- **Uncertainty scores labeled uncalibrated:** **PASS**

## 12. Bugs Discovered and Fixes
- No new code bugs were discovered during this inspection/validation pass. No application source files, model checkpoints, or ChromaDB collections were modified.

## 13. Remaining Limitations
1. **No independent real-world test dataset (`n = 0`)** — real-world accuracy, confusion patterns, and field failure rates remain unknown.
2. **Closed-set classifier risk** — sharp non-tomato photos can still receive a tomato disease label until a labeled dataset enables training & validating the Step 3 tomato-leaf domain gate.
3. **Uncalibrated uncertainty thresholds** — softmax scores are relative indicators, not calibrated diagnostic probabilities.
4. **LLM advisory disabled** — `backend/.env` is absent (`LLM_PROVIDER=disabled`), so live Gemini/Groq generation remains blocked.
5. **Knowledge base scope** — 8 approved English-only chunks; classes `{2, 3, 6, 9}` remain unsupported.

## 14. Frontend and Backend Test Results (Re-run Fresh in This Step)
- **`npm.cmd run typecheck` (`tsc --noEmit`):** **PASS (0 errors)**
- **`npm.cmd run build` (`tsc -b && vite build`):** **PASS in 3.45s**
  - `dist/index.html`: `0.83 kB`
  - `dist/assets/tomato-hero-DS7TaIZi.jpg`: `797.57 kB`
  - `dist/assets/farmer-login-hero-CXxvKIlH.jpg`: `849.44 kB`
  - `dist/assets/index-dI5jQ7ZT.css`: `20.72 kB`
  - `dist/assets/index-BTjgDNVE.js`: `366.40 kB`
- **`npm.cmd test` (`vitest run`):** **PASS — `Test Files 3 passed (3), Tests 26 passed (26)`** (`integration.test.tsx`: `8`, `login.test.tsx`: `6`, `app.test.tsx`: `12`).
- **`.venv\Scripts\python.exe -m pytest backend\tests -q`:** **PASS — `159 passed, 1 warning in 25.59s`** (upstream `chromadb` deprecation warning).
- **`.venv\Scripts\python.exe -m pip check`:** **PASS — `No broken requirements found.`**

## 15. Final Readiness Assessment
- **Software, integration, checkpoint parity, and automated test suites:** **PASS**
- **Real-world field-photo model validation:** **BLOCKED (`n = 0` genuine labeled tomato-leaf photos)**
- **Do NOT claim real-world accuracy until genuine labeled photographs are collected and evaluated.**
- **Git status:** Branch `main`, HEAD `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`, **zero staged files**. Nothing was staged, committed, pushed, reset, cleaned, or stashed.
