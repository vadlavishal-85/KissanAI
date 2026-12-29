# KisanAI — Phase 6, Step 2: External Tomato Disease Dataset Audit & Independent Evaluation Preparation

- **Project:** KisanAI — A Multilingual, Image-Based and Evidence-Grounded Tomato Disease Advisory System
- **Repository:** `https://github.com/vadlavishal-85/KissanAI.git`
- **Branch / Base HEAD:** `main` at `dd1f33ed0af6f108b25bc6be7aec743fab7fb7cd`
- **Date:** 2026-12-28
- **Final Verdict:** **BLOCKED (AWAITING KAGGLE EXECUTION)** *(No Kaggle CLI, Kaggle credentials, or PlantVillage/PlantDoc datasets exist in this local VS Code environment. Per strict rules, no datasets were downloaded locally and no evaluation accuracy was calculated. Local checkpoint compatibility **PASSED**, and a standalone read-only Kaggle audit & evaluation script has been prepared.)*

---

## 1. Dataset Inventory
- **Environment:** Local Windows VS Code workspace (`e:\BTECH\sem3-even\GENAI\KissanAI`).
- **Kaggle CLI (`kaggle`):** Not installed.
- **Kaggle credentials (`~/.kaggle/kaggle.json`):** Absent (`False`).
- **Local `notebooks/` directory:** Empty (no Kaggle training, fine-tuning, or evaluation notebooks present).
- **Local `data/evaluation/` directory:** Contains **text/RAG retrieval benchmarks only** (`retrieval_benchmark.json`, `retrieval_benchmark_splits.json`, and `results/*.json`) — zero image-classification dataset manifests.
- **Status:** **BLOCKED** (remote Kaggle `/kaggle/input/...` datasets and working manifests are inaccessible from this session).

## 2. PlantVillage and PlantDoc Counts
- **PlantVillage tomato image count:** **BLOCKED** (inaccessible inside Kaggle; not downloaded locally per rules).
- **PlantDoc tomato image count:** **BLOCKED** (earlier project prompt noted ~743 unique tomato images historically, **not** independently re-verified in this session).
- **Earlier 77% result:** Explicitly **NOT** accepted as proof of current independent real-world performance until PlantDoc overlap with fine-tuning/validation is audited inside Kaggle.

## 3. Training and Fine-Tuning Overlap Audit
- **Status:** **BLOCKED** — Training/fine-tuning manifests and original Kaggle directories are not present in this local repository.
- **Required audit inside Kaggle:** Compare SHA-256 exact hashes and 64-bit dHash near-duplicate distances between PlantDoc candidates and every image used in PlantVillage training, Experiment C fine-tuning, validation, and prior external evaluation.

## 4. Duplicate Audit
- **Status:** **BLOCKED** (no image datasets accessible in this session).
- **Implemented for Kaggle execution:** Exact `SHA-256` hashing + 64-bit perceptual `dHash` (configurable Hamming threshold, default `<= 4`) in `scripts/kaggle_external_eval_audit.py`.

## 5. Independent Evaluation Eligibility
- **Status:** **BLOCKED** (`n = 0` independent labeled images verified in this session).
- **Safety stop honored:** Evaluation accuracy was **NOT** calculated.

## 6. Class Coverage (Official 10-Class List)
| Index | Official Class | Production KB Status | Independent Eval Count | Status |
|---:|---|---|---:|---|
| 0 | Bacterial Spot | Supported | Unknown (Kaggle) | **BLOCKED** |
| 1 | Early Blight | Supported | Unknown (Kaggle) | **BLOCKED** |
| 2 | Late Blight | Unsupported (abstained) | Unknown (Kaggle) | **BLOCKED** |
| 3 | Leaf Mold | Unsupported (abstained) | Unknown (Kaggle) | **BLOCKED** |
| 4 | Septoria Leaf Spot | Supported | Unknown (Kaggle) | **BLOCKED** |
| 5 | Spider Mites | Supported | Unknown (Kaggle) | **BLOCKED** |
| 6 | Target Spot | Unsupported (abstained) | Unknown (Kaggle) | **BLOCKED** |
| 7 | Tomato Yellow Leaf Curl Virus | Supported | Unknown (Kaggle) | **BLOCKED** |
| 8 | Tomato Mosaic Virus | Supported | Unknown (Kaggle) | **BLOCKED** |
| 9 | Healthy | Unsupported (abstained) | Unknown (Kaggle) | **BLOCKED** |

*(Production support status was NOT changed.)*

## 7. Image-Quality Exclusions
- **Status:** **BLOCKED** (no external images accessible locally).
- **Implemented inside `scripts/kaggle_external_eval_audit.py`:** Automatic exclusion logging for `corrupt_or_unreadable`, `dimensions_too_small`, `blank_or_uniform`, `underexposed_too_dark`, `overexposed_too_bright`, `missing_or_unmapped_label`, exact/near duplicates within candidate set, and exact/near overlap with train/fine-tune/val directories.

## 8. Checkpoint Compatibility (Verified Read-Only Locally)
- **Status:** **PASS**
- **Path:** `models/kisanai_efficientnet_b0_experiment_c.pth` (`16,391,653` bytes)
- **SHA-256 (verified identical before and after inference):** `c625cce369e64499f74ba45ab1c6aef74726d6015271408c38d8114a704fe310`
- **Device loaded:** `cuda` (NVIDIA RTX 3050 Laptop GPU)
- **Architecture:** `EfficientNet-B0` (`Experiment C`, `best_epoch=8`, `input_size=224`, `num_classes=10`)
- **Forward-pass sanity check:** `PROB_COUNT=10`, `PROB_SUM=1.0`, `WEIGHTS_UNCHANGED=True`
- **Class mapping:** `class_to_idx` matches official `CLASS_NAMES` (`0..9`) verbatim.
- *(Note: dummy random array used strictly for load/shape/immutability sanity — NOT reported as model accuracy.)*

## 9. Evaluation Script & Manifest Location
- **Prepared Kaggle-ready script (local repo):** `scripts/kaggle_external_eval_audit.py`
- **Outputs produced when executed inside Kaggle:**
  - `/kaggle/working/kisanai_phase6_step2/external_eval_manifest.json`
  - `/kaggle/working/kisanai_phase6_step2/external_eval_manifest.csv`
  - `/kaggle/working/kisanai_phase6_step2/audit_summary.json`
  - `/kaggle/working/kisanai_phase6_step2/evaluation_metrics.json` *(written **only** if `eligible_independent_images > 0` and `--run-eval` is passed)*

### Exact Command to Run Inside Your Kaggle Notebook
```bash
python /kaggle/input/<your-script-or-copy>/kaggle_external_eval_audit.py \
  --checkpoint /kaggle/input/<model-dataset>/kisanai_efficientnet_b0_experiment_c.pth \
  --candidate-dir /kaggle/input/<plantdoc-tomato-dir> \
  --train-dir /kaggle/input/<plantvillage-train-dir> \
  --train-dir /kaggle/input/<plantdoc-finetune-dir-if-any> \
  --val-dir /kaggle/input/<val-or-prior-eval-dir> \
  --dataset-version "plantdoc_v1" \
  --source-name "PlantDoc" \
  --output-dir /kaggle/working/kisanai_phase6_step2 \
  --seed 42 \
  --run-eval
```
*(No Kaggle file paths were fabricated — replace `<...>` placeholders with your actual mounted `/kaggle/input/...` directory names.)*

## 10. Remaining Data Gaps
1. Actual Kaggle dataset directory paths, manifests, and split history are only accessible inside your Kaggle workspace.
2. Independent real-world tomato-leaf test set (`n > 0`) with zero training/fine-tuning overlap has not yet been verified.
3. No production frontend/backend code, model checkpoint, or `kisanai_tomato_kb_safe_v2` evidence was modified.

## 11. Final Verdict
| Item | Status |
|---|---|
| Local checkpoint compatibility & immutability | **PASS** |
| Reproducible Kaggle audit & evaluation script | **PASS** (`scripts/kaggle_external_eval_audit.py`) |
| Kaggle dataset inventory (PlantVillage / PlantDoc) | **BLOCKED** (remote Kaggle inaccessible locally) |
| Training / fine-tuning overlap & duplicate audit | **BLOCKED** |
| Independent external evaluation & accuracy metrics | **NOT TESTED / BLOCKED** (stopped per rules) |
| Git preservation (nothing staged/committed/pushed) | **PASS** |
