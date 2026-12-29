# KisanAI — Phase 4.5, Step 2: Image Quality Validation & Input Reliability

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Status:** Complete (Phase 4.5 Step 2 only — Step 3+ not started)

> **Threshold Calibration Notice:** Zero real tomato leaf images exist under `data/` in this repository (`IMG_COUNT = 0`). All thresholds in this step are **PROVISIONAL** and calibrated solely against deterministic synthetic control images. They must be re-validated once real field photographs become available.

---

## 1. Files Inspected
- `backend/app/services/prediction_service.py`
- `backend/app/models/efficientnet_classifier.py`
- `backend/app/api/predict.py`
- `backend/app/api/analyze.py`
- `backend/app/services/advisory_service.py`
- `backend/app/core/config.py`
- `backend/tests/test_predict.py`
- `backend/tests/test_analyze.py`
- `reports/phase4_5_reliability_audit.md`
- `data/` (recursive image scan: `0` images found)

## 2. Files Created and Modified

### Created (2)
- `backend/app/services/image_quality_service.py` — dedicated OpenCV/NumPy pre-inference image-quality service (`assess_image_quality()`, `validate_image_quality()`, `ImageQualityMetrics`, `ImageQualityResult`, `ImageQualityValidationError`).
- `backend/tests/test_image_quality.py` — 12 unit and endpoint integration tests covering blank, uniform, gradient, blurry, soft, dark, shadowed, overexposed, sunlit, grayscale, small, corrupt, and valid synthetic leaf-like images across both `/api/v1/predict` and `/api/v1/analyze`.

### Modified (6)
- `backend/app/core/config.py` — added 13 provisional `QUALITY_*` / `IMAGE_QUALITY_VALIDATION_ENABLED` settings with safe conservative defaults.
- `backend/app/services/prediction_service.py` — extracted `_decode_image_with_mode()` (preserving original Pillow mode), preserved `validate_and_load_image()` compatibility, added `validate_and_check_image_quality()`, and wired it inside `predict_leaf_disease()` before `get_classifier()`.
- `backend/app/services/advisory_service.py` — calls `validate_and_check_image_quality()` before `predict_leaf_disease()` so rejected images never reach EfficientNet inference or embedding/retrieval.
- `backend/app/api/predict.py` — documented HTTP `422` in OpenAPI `responses` metadata (already present in `analyze.py`).
- `backend/tests/test_predict.py` & `backend/tests/test_analyze.py` — **fixture-only updates** to generate textured synthetic leaf-like images instead of flat solid-color squares for existing valid-upload tests (zero assertions weakened or removed; see Section 7).
- `README.md` — added a brief Phase 4.5 Step 2 note under Section 9.

### Unchanged
- EfficientNet-B0 architecture, weights (`models/kisanai_efficientnet_b0_experiment_c.pth`), and 10-class mapping.
- All ChromaDB collections (`kisanai_tomato_kb`=128, `kisanai_tomato_kb_curated_v1`=18, `kisanai_tomato_kb_safe_v2`=8).
- Evidence safety/governance modules, retrieval threshold (`0.35`), and `backend/requirements.txt` (zero new dependencies).

## 3. Image-Quality Checks Implemented
1. **Image Information & Decoding:** valid non-empty 3-channel decoded RGB array, dimensions `>= MIN_IMAGE_DIMENSION` (`16 px`), preserves original `input_mode` and records `is_grayscale_input` (valid textured grayscale images remain accepted; uniform blank grayscale images are rejected).
2. **A. Blank / Solid / Nearly Uniform Detection** *(runs first so ±2 pixel sensor jitter cannot fool Laplacian variance)*: rejects solid black, solid white, solid green, solid gray, and low-variance near-uniform frames. Distinguishes `blank_black_image`, `blank_white_image`, `blank_green_image`, `uniform_image`, and dark/bright low-variance photos (`too_dark_image` / `overexposed_image`).
3. **B. Exposure Validation:** rejects extremely dark images and severely overexposed/clipped images while keeping naturally shadowed and sunlit leaf-like images usable.
4. **C. Blur / Insufficient-Detail Detection:** isotropic Laplacian variance normalized to max working side `512 px` (`cv2.INTER_AREA` downscale when larger).

## 4. Mathematical Methods & Provisional Thresholds

| Metric | Formula | Provisional Setting | Value | Rationale |
| --- | --- | --- | ---: | --- |
| Grayscale brightness mean | $\mu_Y = \frac{1}{HW}\sum Y(x,y)$ | `QUALITY_MIN_MEAN_BRIGHTNESS` / `QUALITY_MAX_MEAN_BRIGHTNESS` | `25.0` / `235.0` | Reject extreme dark/bright exposure without dropping shadowed/sunlit leaves |
| Grayscale std dev | $\sigma_Y = \sqrt{\operatorname{Var}(Y)}$ | `QUALITY_MIN_BRIGHTNESS_STD` | `8.0` | Paired with RGB channel std to reject blank/near-uniform frames |
| Max RGB channel std dev | $\max(\sigma_R, \sigma_G, \sigma_B)$ | `QUALITY_MIN_RGB_CHANNEL_STD` | `10.0` | Rejects solid/jittered colored frames (`±2` jitter: `1.4`) |
| Dark pixel fraction | $\frac{1}{HW}\sum \mathbb{1}[Y < 20]$ | `QUALITY_MAX_DARK_PIXEL_FRACTION` (when $\mu_Y < 45.0$) | `0.85` | Catches mostly-black photos even with a few bright specks |
| Bright pixel fraction | $\frac{1}{HW}\sum \mathbb{1}[Y > 245]$ | `QUALITY_MAX_BRIGHT_PIXEL_FRACTION` (when $\mu_Y > 215.0$) | `0.70` | Catches blown-out/glare-dominated photos |
| Isotropic sharpness | $\operatorname{Var}(\nabla^2 Y_{\text{work}})$ (`CV_64F`, max side `512`) | `QUALITY_MIN_LAPLACIAN_VARIANCE` | `5.0` | Conservative floor: rejects smooth gradients & moderate-to-heavy blur while keeping mild softness |
| Edge density *(info only)* | Canny `(50, 150)` fraction | *(diagnostic only)* | — | Logged inside `ImageQualityMetrics` for future calibration |

**Uniformity sub-classification (`_classify_uniform_failure`):** when `brightness_std < 8.0` and `rgb_channel_std_max < 10.0`, mean `<= 5.0` → `blank_black_image`; `<= 25.0` → `too_dark_image`; `>= 250.0` → `blank_white_image`; `>= 235.0` → `overexposed_image`; green-dominant (`mean_g > mean_r + 15` and `mean_g > mean_b + 15`) → `blank_green_image`; else `uniform_image`.

*(Refinement made during Step 2 testing: initial `<= 15.0` cutoff classified the `x0.10` dark leaf synthetic test as `blank_black_image`; tightening true-black to `<= 5.0` yields more actionable `too_dark_image` guidance for farmers.)*

## 5. Threshold Calibration Evidence (Synthetic Only — Zero Real Field Images Available)

| Synthetic Case (256×256 unless noted) | `meanB` | `stdB` | `cStdM` | `darkF` | `brtF` | `lapVar` | `edges` | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `solid_black` | 0.0 | 0.0 | 0.0 | 1.000 | 0.000 | 0.00 | 0.000 | **Reject** (`blank_black_image`) |
| `solid_white` | 255.0 | 0.0 | 0.0 | 0.000 | 1.000 | 0.00 | 0.000 | **Reject** (`blank_white_image`) |
| `solid_green_34_139_34` | 96.0 | 0.0 | 0.0 | 0.000 | 0.000 | 0.00 | 0.000 | **Reject** (`blank_green_image`) |
| `solid_green_60_140_60` | 107.0 | 0.0 | 0.0 | 0.000 | 0.000 | 0.00 | 0.000 | **Reject** (`blank_green_image`) |
| `solid_gray_128` | 128.0 | 0.0 | 0.0 | 0.000 | 0.000 | 0.00 | 0.000 | **Reject** (`uniform_image`) |
| `near_uniform_jitter2` | 107.0 | 1.0 | 1.4 | 0.000 | 0.000 | 20.30 | 0.000 | **Reject** (`blank_green_image`) |
| `smooth_gradient` | 67.0 | 11.5 | 14.5 | 0.000 | 0.000 | 0.32 | 0.000 | **Reject** (`blurry_image`) |
| `valid_leaf_sharp` | 152.8 | 38.4 | 58.0 | 0.000 | 0.000 | 790.03 | 0.031 | **Pass** |
| `valid_leaf_shadowed_x0.35` | 53.1 | 13.3 | 20.4 | 0.022 | 0.000 | 98.17 | 0.008 | **Pass** |
| `too_dark_x0.10` | 14.9 | 3.6 | 5.8 | 1.000 | 0.000 | 9.93 | 0.000 | **Reject** (`too_dark_image`) |
| `too_dark_x0.05` | 7.1 | 1.9 | 2.8 | 1.000 | 0.000 | 4.01 | 0.000 | **Reject** (`too_dark_image`) |
| `valid_leaf_sunlit_+45` | 197.8 | 38.4 | 58.0 | 0.000 | 0.000 | 790.03 | 0.031 | **Pass** |
| `overexposed_+110` | 240.4 | 25.8 | 43.9 | 0.000 | 0.743 | 396.56 | 0.031 | **Reject** (`overexposed_image`) |
| `overexposed_whiteout_248` | 247.5 | 5.7 | 8.8 | 0.000 | 0.743 | 19.57 | 0.000 | **Reject** (`overexposed_image`) |
| `leaf_blur_s1.0_mild` | 152.8 | 37.2 | 56.6 | 0.000 | 0.000 | 24.36 | 0.027 | **Pass** (preserves mild softness) |
| `leaf_blur_s1.5_soft` | 152.7 | 36.8 | 56.2 | 0.000 | 0.000 | 8.43 | 0.009 | **Pass** (preserves soft focus) |
| `leaf_blur_s2.5_mod` | 152.8 | 36.0 | 55.3 | 0.000 | 0.000 | 2.16 | 0.008 | **Reject** (`blurry_image`) |
| `leaf_blur_s4.0_heavy` | 152.8 | 35.2 | 54.1 | 0.000 | 0.000 | 1.02 | 0.000 | **Reject** (`blurry_image`) |
| `leaf_blur_s6.0_extreme` | 152.9 | 34.3 | 52.6 | 0.000 | 0.000 | 0.87 | 0.000 | **Reject** (`blurry_image`) |
| `leaf_motion_blur_19` | 152.8 | 35.9 | 55.0 | 0.000 | 0.000 | 31.12 | 0.006 | **Known limitation: passes** (1D motion retains cross-axis edges) |
| `valid_leaf_grayscale` | 152.8 | 38.4 | 38.4 | 0.000 | 0.000 | 790.03 | 0.031 | **Pass** (`is_grayscale_input=True`) |
| `valid_leaf_64px` | 134.2 | 43.6 | 56.7 | 0.000 | 0.000 | 5475.94 | 0.193 | **Pass** |

## 6. API Integration Details
- **Flow for both `POST /api/v1/predict` and `POST /api/v1/analyze`:**
  1. Bounded chunked upload read (`_read_bounded_upload`).
  2. Existing format, MIME/extension, size (`<=10 MB`), dimension (`16–8192 px`), and container integrity checks (`_decode_image_with_mode` → HTTP `400`/`413`/`415`).
  3. New `validate_image_quality(image, input_mode=original_mode)` (HTTP `422`).
  4. On failure, returns standardized `ErrorResponse` (`status="error"`, `error="Unprocessable Entity"`, `detail="<farmer-friendly guidance>"`, `status_code=422`) with **no stack traces or internal paths**.
  5. Rejected images **never** call `get_classifier()`, `predict_leaf_disease()`, `embed_query()`, or ChromaDB.
  6. Passing images proceed identically through EfficientNet-B0 and (for `/analyze`) class-scoped retrieval.

## 7. Test Results (Step 2 New Tests + Fixture Transparency)
- Added 12 tests in `backend/tests/test_image_quality.py`: **12/12 PASSED** (including explicit mock/spy assertions proving `get_classifier`, `predict_leaf_disease`, and `embed_query` are never called on rejected images).
- **Transparent fixture note:** Existing tests `test_predict.py` (`test_predict_endpoint_valid_image_response_structure`, `test_predict_endpoint_hides_internal_paths_when_checkpoint_missing`) and `test_analyze.py` (`_png_bytes`) previously uploaded flat solid-green PNG/JPEG squares as mock "valid leaf images". Because flat solid-green images are now intentionally rejected (`HTTP 422`), those helper fixtures were updated to generate textured synthetic leaf-like images. Zero existing assertions were removed or weakened, and `test_validate_and_load_image_converts_grayscale_to_rgb()` was preserved unchanged.

## 8. Complete Regression Test Results
- `pytest backend/tests -v`: **`116 passed, 1 warning in 33.53s`** (`104` existing + `12` new).
- Warning (pre-existing upstream dependency): `chromadb/telemetry/opentelemetry/__init__.py:128: DeprecationWarning: 'asyncio.iscoroutinefunction'`.
- `pip check`: **`No broken requirements found.`**
- *(Note: initial run had 1 test assertion mismatch where `too_dark_x0.10` returned `blank_black_image`; refined `_classify_uniform_failure()` true-black cutoff from `15.0` to `5.0` and re-ran cleanly.)*

## 9. Known Limitations
1. **Synthetic-only calibration:** Zero real tomato field images exist in `data/`; thresholds are **provisional**.
2. **Directional 1D motion blur:** Isotropic Laplacian variance scored `31.12` on a 19 px horizontal motion-blurred leaf because perpendicular edges stayed sharp.
3. **Not an image-domain classifier:** Sharp, well-exposed photos of cars, people, documents, or non-tomato plants will still pass quality checks and receive a closed-set tomato prediction.
4. **High-ISO noise sensitivity:** Heavy salt-and-pepper/sensor noise on an otherwise blurry or blank scene can inflate Laplacian variance and/or pixel std dev.
5. **Minor double-decode in `/analyze`:** `advisory_service.py` validates bytes before calling `predict_leaf_disease(...)` so mocked tests cannot bypass quality gating (~2 ms overhead on small images; can be optimized in a future refactor if needed).

## 10. Final Git Status
*(See live `git status` recorded after writing this report: preserves all Phase 4 work plus the Step 2 files listed in Section 2; zero staged files, no commit or push.)*

## 11. Remaining OOD Problems (Out of Scope for Step 2)
1. **Text query OOD:** `100%` false acceptance (`36/36`) across EN/HI/TE at `RETRIEVAL_MIN_SIMILARITY=0.35` on `kisanai_tomato_kb_safe_v2`.
2. **Image-domain OOD:** Sharp non-tomato plants, weeds, soil, and unrelated objects still pass into EfficientNet-B0.
3. **Prediction uncertainty / margin abstention:** Low-confidence or tied top-1/top-2 predictions still trigger retrieval.
4. **Corpus & class coverage:** 8 active English-only chunks; `{2, 3, 6, 9}` unsupported; `0/29` candidates cleared.
