# KisanAI — Phase 6, Step 2.1: Kaggle Notebook Execution Guide

This is a complete, copy-ready Kaggle Notebook guide for running **`scripts/kaggle_external_eval_audit.py`** inside Kaggle to perform:
1. Dataset independence auditing (`SHA-256` exact duplicates + 64-bit `dHash` near-duplicates across train, fine-tune, validation, and candidate sets).
2. Reproducible external evaluation manifest generation.
3. Read-only EfficientNet-B0 evaluation **only** when verified independent labeled images exist (`eligible_independent_images > 0`).

> **Strict rules honored:** Zero local dataset downloads, zero retraining, zero checkpoint modification, zero invented `/kaggle/input/...` directory names, and all outputs strictly inside `/kaggle/working/kisanai_phase6_step2`.

---

## 1. Exact Expected Inputs

### A. Model Checkpoint
- **Filename:** `kisanai_efficientnet_b0_experiment_c.pth`
- **Expected size:** `16,391,653` bytes (`~15.63 MB`)
- **Expected SHA-256:** `c625cce369e64499f74ba45ab1c6aef74726d6015271408c38d8114a704fe310`
- **Expected PyTorch format:** `dict` deserializable with `torch.load(..., map_location="cpu", weights_only=True)` containing:
  - `architecture`: `"efficientnet_b0"`
  - `input_size`: `224`
  - `class_names`: exact 10 official labels in indices `0..9`
  - `model_state_dict`: matching `torchvision.models.efficientnet_b0` with `Linear(in_features, 10)` classifier head

### B. Required Directory Structure
`infer_class_index(path)` in `scripts/kaggle_external_eval_audit.py` reads **`path.parent.name`** (the immediate parent folder of each image):

```text
<dataset-root>/
├── Tomato___Bacterial_spot/                         # or bacterial_spot / tomato_bacterial_spot
├── Tomato___Early_blight/                           # or early_blight / tomato_early_blight
├── Tomato___Late_blight/                            # or late_blight / tomato_late_blight
├── Tomato___Leaf_Mold/                              # or leaf_mold / tomato_leaf_mold
├── Tomato___Septoria_leaf_spot/                     # or septoria_leaf_spot / tomato_septoria_leaf_spot
├── Tomato___Spider_mites Two-spotted_spider_mite/   # or spider_mites / two-spotted spider mite
├── Tomato___Target_Spot/                            # or target_spot / tomato_target_spot
├── Tomato___Tomato_Yellow_Leaf_Curl_Virus/          # or yellow_leaf_curl_virus / tylcv
├── Tomato___Tomato_mosaic_virus/                    # or mosaic_virus / tmv
└── Tomato___healthy/                                # or healthy / tomato_healthy
```

Accepted image extensions: `.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`.

### C. CLI Arguments of `scripts/kaggle_external_eval_audit.py`
| Flag | Required | Default | Description |
|---|---|---|---|
| `--checkpoint` | Yes | — | Path to `kisanai_efficientnet_b0_experiment_c.pth` |
| `--candidate-dir` | Yes | — | External dataset folder to audit (e.g., PlantDoc tomato directory) |
| `--train-dir` | No (repeatable) | `[]` | Pass once per training **and** fine-tuning image root to detect leakage |
| `--val-dir` | No (repeatable) | `[]` | Pass once per validation **and** prior external-eval image root |
| `--output-dir` | Yes | — | Output directory (use `/kaggle/working/kisanai_phase6_step2`) |
| `--dataset-version` | No | `"unspecified"` | Label recorded in manifests (e.g., `"plantdoc_v1"`) |
| `--source-name` | No | `"PlantDoc"` | Dataset source label recorded in manifests |
| `--near-dup-hamming` | No | `4` | Max 64-bit `dHash` Hamming distance flagged as near-duplicate |
| `--seed` | No | `42` | Fixed random seed |
| `--run-eval` | No | `False` | When set and `eligible_independent_images > 0`, runs read-only evaluation |

*(If PlantDoc or any mounted dataset contains **non-tomato** folders alongside tomato folders, point `--candidate-dir` to the **tomato-only** directory so non-tomato folders are not counted as missing-label tomato images.)*

---

## 2. Copy-Ready Kaggle Notebook Cells (Execution Order)

### Cell 1 — Inspect Environment and `/kaggle/input`
```python
import os
from pathlib import Path
import torch, torchvision, PIL, numpy, sklearn

print("PyTorch:", torch.__version__, "| CUDA available:", torch.cuda.is_available())
print("Torchvision:", torchvision.__version__)
print("NumPy:", numpy.__version__, "| Pillow:", PIL.__version__, "| scikit-learn:", sklearn.__version__)

INPUT_ROOT = Path("/kaggle/input")
WORK_DIR = Path("/kaggle/working/kisanai_phase6_step2")
WORK_DIR.mkdir(parents=True, exist_ok=True)

print("\nMounted /kaggle/input entries:")
for item in sorted(INPUT_ROOT.iterdir()):
    print(" -", item)
```

### Cell 2 — Locate Checkpoint and Image Directories (Do Not Guess Paths)
```python
from pathlib import Path

INPUT_ROOT = Path("/kaggle/input")
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

print("=== CHECKPOINT SEARCH ===")
ckpts = sorted(INPUT_ROOT.rglob("kisanai_efficientnet_b0_experiment_c.pth"))
for c in ckpts:
    print("CKPT:", c, f"({c.stat().st_size:,} bytes)")
if not ckpts:
    print("WARNING: Checkpoint not found under /kaggle/input. Attach your model dataset first.")

print("\n=== AUDIT SCRIPT SEARCH ===")
scripts = sorted(INPUT_ROOT.rglob("kaggle_external_eval_audit.py"))
for s in scripts:
    print("SCRIPT:", s)

print("\n=== DIRECTORIES CONTAINING IMAGES (depth <= 5) ===")
for root in sorted(p for p in INPUT_ROOT.rglob("*") if p.is_dir() and len(p.relative_to(INPUT_ROOT).parts) <= 5):
    imgs = [f for f in root.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTS]
    if imgs:
        print(f"DIR: {root}  ->  {len(imgs)} image(s)")
```

### Cell 3 — Make `kaggle_external_eval_audit.py` Available Inside `/kaggle/working`
**Option A (recommended if you uploaded `scripts/kaggle_external_eval_audit.py` as a Kaggle dataset or notebook utility):**
```python
import shutil
from pathlib import Path

SCRIPT_SRC = Path("/kaggle/input/<REPLACE_WITH_MOUNTED_FOLDER>/kaggle_external_eval_audit.py")
SCRIPT_DST = Path("/kaggle/working/kaggle_external_eval_audit.py")
assert SCRIPT_SRC.is_file(), f"Script not found at {SCRIPT_SRC}"
shutil.copy2(SCRIPT_SRC, SCRIPT_DST)
print("Copied script to:", SCRIPT_DST)
```

**Option B (if the script is not mounted in `/kaggle/input`):**
Create a cell starting with `%%writefile /kaggle/working/kaggle_external_eval_audit.py` and paste the exact contents of local `scripts/kaggle_external_eval_audit.py`.

### Cell 4 — Set Exact Paths & Validate Everything Before Auditing
*(Copy the exact paths printed by Cell 2. Leave `FINE_TUNE_DIRS = []` or `VAL_DIRS = []` empty ONLY if those splits genuinely do not exist — otherwise include EVERY split used during training/fine-tuning/prior evaluation.)*
```python
import hashlib
from pathlib import Path

# === REPLACE ALL <...> WITH EXACT PATHS PRINTED BY CELL 2 ===
CHECKPOINT_PATH = Path("<EXACT_PATH_TO>/kisanai_efficientnet_b0_experiment_c.pth")
CANDIDATE_DIR = Path("<EXACT_PATH_TO_PLANTDOC_TOMATO_DIR>")
TRAIN_DIRS = [
    Path("<EXACT_PATH_TO_PLANTVILLAGE_TRAIN_DIR>"),
    # Add PlantDoc fine-tuning directory if any PlantDoc images were used in training/fine-tuning:
    # Path("<EXACT_PATH_TO_FINE_TUNE_DIR>"),
]
VAL_DIRS = [
    # Path("<EXACT_PATH_TO_VAL_OR_PRIOR_EVAL_DIR>"),
]
OUTPUT_DIR = Path("/kaggle/working/kisanai_phase6_step2")
DATASET_VERSION = "plantdoc_v1"
SOURCE_NAME = "PlantDoc"
SEED = 42
NEAR_DUP_HAMMING = 4

EXPECTED_CKPT_SHA256 = "c625cce369e64499f74ba45ab1c6aef74726d6015271408c38d8114a704fe310"

# Hard validations
assert CHECKPOINT_PATH.is_file(), f"Missing checkpoint: {CHECKPOINT_PATH}"
actual_sha = hashlib.sha256(CHECKPOINT_PATH.read_bytes()).hexdigest()
print("Checkpoint SHA-256:", actual_sha)
assert actual_sha == EXPECTED_CKPT_SHA256, "SHA-256 mismatch! Verify you mounted the exact Experiment C checkpoint."

assert CANDIDATE_DIR.is_dir(), f"Missing candidate dir: {CANDIDATE_DIR}"
for d in TRAIN_DIRS + VAL_DIRS:
    assert d.is_dir(), f"Missing reference split dir: {d}"

# Preview candidate folder names against script CLASS_ALIASES
import importlib.util
spec = importlib.util.spec_from_file_location("audit_mod", "/kaggle/working/kaggle_external_eval_audit.py")
audit_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_mod)

print("\nCandidate folder mapping check:")
for sub in sorted(p for p in CANDIDATE_DIR.rglob("*") if p.is_dir()):
    imgs = [f for f in sub.iterdir() if f.is_file() and f.suffix.lower() in audit_mod.IMAGE_EXTS]
    if imgs:
        idx = audit_mod.infer_class_index(imgs[0])
        mapped = audit_mod.CLASS_NAMES[idx] if idx is not None else "UNMAPPED (will be excluded!)"
        print(f" - {sub.name!r} ({len(imgs)} imgs) -> {mapped}")
```

### Cell 5 — Run Dataset Independence Audit & Generate Manifest (NO Evaluation Yet)
```python
import subprocess, sys

cmd = [
    sys.executable, "/kaggle/working/kaggle_external_eval_audit.py",
    "--checkpoint", str(CHECKPOINT_PATH),
    "--candidate-dir", str(CANDIDATE_DIR),
    "--dataset-version", DATASET_VERSION,
    "--source-name", SOURCE_NAME,
    "--output-dir", str(OUTPUT_DIR),
    "--near-dup-hamming", str(NEAR_DUP_HAMMING),
    "--seed", str(SEED),
]
for d in TRAIN_DIRS:
    cmd += ["--train-dir", str(d)]
for d in VAL_DIRS:
    cmd += ["--val-dir", str(d)]

print("Running:", " ".join(cmd))
subprocess.run(cmd, check=True)
```

### Cell 6 — Review Audit Summary & Excluded Images
```python
import json
import pandas as pd

summary = json.loads((OUTPUT_DIR / "audit_summary.json").read_text(encoding="utf-8"))
print("=== AUDIT SUMMARY ===")
print(json.dumps(summary, indent=2))

df = pd.read_csv(OUTPUT_DIR / "external_eval_manifest.csv")
print("\nTotal rows:", len(df), "| Eligible:", int(df["eligible"].sum()), "| Excluded:", int((~df["eligible"]).sum()))
print("\nTop exclusion reasons:")
print(df.loc[~df["eligible"], "exclusion_reason"].value_counts().head(15))

display(df.head(10))
```

### Cell 7 — Run Read-Only Evaluation ONLY If Eligible Independent Images > 0
```python
import json, subprocess, sys

summary = json.loads((OUTPUT_DIR / "audit_summary.json").read_text(encoding="utf-8"))
eligible = int(summary["eligible_independent_images"])

if eligible == 0:
    print("STOP: 0 eligible independent images found. Evaluation NOT executed.")
else:
    print(f"Found {eligible} eligible independent images. Running read-only evaluation...")
    cmd = [
        sys.executable, "/kaggle/working/kaggle_external_eval_audit.py",
        "--checkpoint", str(CHECKPOINT_PATH),
        "--candidate-dir", str(CANDIDATE_DIR),
        "--dataset-version", DATASET_VERSION,
        "--source-name", SOURCE_NAME,
        "--output-dir", str(OUTPUT_DIR),
        "--near-dup-hamming", str(NEAR_DUP_HAMMING),
        "--seed", str(SEED),
        "--run-eval",
    ]
    for d in TRAIN_DIRS:
        cmd += ["--train-dir", str(d)]
    for d in VAL_DIRS:
        cmd += ["--val-dir", str(d)]
    subprocess.run(cmd, check=True)
```

### Cell 8 — Inspect Evaluation Metrics & Confusion Matrix
```python
import json
import pandas as pd

metrics_path = OUTPUT_DIR / "evaluation_metrics.json"
if not metrics_path.is_file():
    print("No evaluation_metrics.json generated (evaluation skipped because 0 eligible images).")
else:
    m = json.loads(metrics_path.read_text(encoding="utf-8"))
    print(f"Samples evaluated (n): {m['n_samples']}")
    print(f"Overall accuracy:      {m['overall_accuracy']:.4f}")
    print(f"Balanced accuracy:     {m['balanced_accuracy']:.4f}")
    print(f"Mean top-1 score:      {m['mean_uncalibrated_top1_score']:.4f} (UNCALIBRATED)")
    print(f"Mean top-1/top-2 gap:  {m['mean_top1_top2_margin']:.4f}")
    print("\nCalibration note:", m["calibration_note"])

    rep_df = pd.DataFrame(m["classification_report"]).T
    print("\nPer-class metrics (with support):")
    display(rep_df)

    labels = [f"{i}:{n.replace('Tomato___','')}" for i, n in enumerate(m["confusion_matrix_labels"])]
    cm_df = pd.DataFrame(m["confusion_matrix"], index=labels, columns=labels)
    print("\nConfusion matrix (rows = true, cols = predicted):")
    display(cm_df)

    print("\nPrediction distribution:", m["prediction_distribution"])
```

---

## 3. Expected Outputs (All Inside `/kaggle/working/kisanai_phase6_step2/`)
| File | Always Created? | Contents |
|---|---|---|
| `external_eval_manifest.json` | Yes | Complete per-image record: path, source, version, ground-truth label, `class_index`, `production_supported`, `sha256`, `dhash`, `dimensions`, `duplicate_status`, `split_history`, `eligible`, `exclusion_reason`, `evaluation_split`, `prepared_at` |
| `external_eval_manifest.csv` | When candidate images > 0 | Tabular copy of `external_eval_manifest.json` |
| `audit_summary.json` | Yes | Reference hash counts, total/eligible/excluded counts, exclusion reason breakdown, and per-class coverage for supported `{0,1,4,5,7,8}` vs unsupported `{2,3,6,9}` |
| `evaluation_metrics.json` | **Only** when `--run-eval` is set **and** `eligible_independent_images > 0` | `n_samples`, `overall_accuracy`, `balanced_accuracy`, per-class precision/recall/F1 + support, 10×10 confusion matrix, prediction distribution, mean uncalibrated top-1 score, mean top-1/top-2 margin |

---

## 4. How to Interpret the Generated Metrics
- **Sample count (`n_samples`) and per-class `support`:** Always report metrics alongside `n`. Classes with `0` or very few samples (`< 5`) cannot support reliable precision/recall conclusions.
- **`overall_accuracy` vs `balanced_accuracy`:** If classes are imbalanced, `overall_accuracy` can look high even when rare diseases fail. Use `balanced_accuracy` (mean per-class recall across present classes) alongside per-class F1.
- **Confusion matrix:** Rows = ground-truth class, columns = predicted class. Off-diagonal clusters reveal exact disease pairs confused by EfficientNet-B0 (e.g., Early Blight vs Septoria Leaf Spot vs Late Blight).
- **`mean_uncalibrated_top1_score` & `mean_top1_top2_margin`:** Softmax outputs are **uncalibrated relative scores**, **not** diagnostic probabilities. High confidence on wrong predictions signals overconfidence/domain shift.
- **Supported `{0,1,4,5,7,8}` vs unsupported `{2,3,6,9}`:** Strong classifier recall on class `2`, `3`, `6`, or `9` does **NOT** automatically enable them in production — production gating depends on approved safe agricultural evidence in `kisanai_tomato_kb_safe_v2`.
- **Leakage rule:** If `audit_summary.json` shows high `exact_overlap_with_train_or_finetune` or `near_duplicate_with_train_or_finetune`, treat the earlier `77%` PlantDoc number as non-independent.

---

## 5. Common Errors and Solutions
| Error | Cause | Fix |
|---|---|---|
| `SHA-256 mismatch!` | Wrong or re-saved `.pth` mounted | Mount the exact Experiment C checkpoint (`16,391,653` bytes). |
| `missing_or_unmapped_label` on valid folders | PlantDoc/dataset uses slightly different subfolder names (e.g., `"Tomato leaf late blight"`) | Check Cell 4's preview output; add exact lowercase folder names to `CLASS_ALIASES` in `/kaggle/working/kaggle_external_eval_audit.py`. |
| `0 eligible independent images found` | All candidate images overlapped train/val/fine-tune, had unmapped folder names, or failed quality checks | Inspect `df["exclusion_reason"].value_counts()` in Cell 6 before changing anything. Do **not** loosen leakage checks just to force metrics. |
| `ModuleNotFoundError: No module named 'sklearn'` | Missing `scikit-learn` in a minimal container | Run `!pip install scikit-learn` in a Kaggle cell (Kaggle's default PyTorch environment usually includes it). |
| `RuntimeError` / `weights_only=True` deserialization issue | Older PyTorch version in Kaggle | Confirm PyTorch version in Cell 1; only change `weights_only` if you trust the exact SHA-256-verified checkpoint. |
| Slow near-duplicate check on large candidate set | Script compares candidate `dHash` linearly against all train/val `dHash` values | Expected on very large `train_dir` (>15k images); keep `train_dir` scoped to tomato splits only. |
| `AssertionError: Unexpected architecture` / `Class mapping mismatch` | Mounted a different experiment checkpoint | Verify Cell 2 picked `kisanai_efficientnet_b0_experiment_c.pth`. |

---

## 6. After Running in Kaggle
Download **only** the small JSON/CSV summary files from `/kaggle/working/kisanai_phase6_step2/` (never download large image datasets locally) and share `audit_summary.json` (plus `evaluation_metrics.json` if `eligible_independent_images > 0`) so we can complete the official Phase 6 Step 2 evaluation verdict.
