"""Standalone, read-only Kaggle external dataset audit & evaluation script for KisanAI.

Purpose (Phase 6, Step 2):
  Run INSIDE Kaggle where PlantVillage, PlantDoc, and training/fine-tuning manifests live.
  Does NOT download datasets, does NOT retrain, and does NOT modify checkpoints or source files.

Outputs (written ONLY inside --output-dir, e.g., /kaggle/working/kisanai_phase6_step2):
  - external_eval_manifest.csv / .json  (fixed seed, full hash/overlap/eligibility/exclusion record)
  - audit_summary.json                  (counts, duplicate groups, cross-split overlap, class coverage)
  - evaluation_metrics.json             (ONLY when eligible independent labeled images > 0)

Usage inside Kaggle notebook cell:
  !python scripts/kaggle_external_eval_audit.py \\
      --checkpoint /kaggle/input/<model>/kisanai_efficientnet_b0_experiment_c.pth \\
      --candidate-dir /kaggle/input/<plantdoc_tomato_dir> \\
      --train-dir /kaggle/input/<plantvillage_and_finetune_train_dir> \\
      --val-dir /kaggle/input/<val_or_prior_eval_dir> \\
      --output-dir /kaggle/working/kisanai_phase6_step2 \\
      --seed 42 \\
      --run-eval
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
from PIL import Image, UnidentifiedImageError

CLASS_NAMES: Tuple[str, ...] = (
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy",
)
SUPPORTED_CLASS_INDICES = {0, 1, 4, 5, 7, 8}
UNSUPPORTED_CLASS_INDICES = {2, 3, 6, 9}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

# Normalized aliases mapping common PlantDoc/folder names -> official class index.
CLASS_ALIASES: Dict[str, int] = {
    name.lower(): idx for idx, name in enumerate(CLASS_NAMES)
}
CLASS_ALIASES.update(
    {
        "tomato_bacterial_spot": 0,
        "bacterial_spot": 0,
        "bacterial spot": 0,
        "tomato_early_blight": 1,
        "early_blight": 1,
        "early blight": 1,
        "tomato_late_blight": 2,
        "late_blight": 2,
        "late blight": 2,
        "tomato_leaf_mold": 3,
        "leaf_mold": 3,
        "leaf mold": 3,
        "tomato_septoria_leaf_spot": 4,
        "septoria_leaf_spot": 4,
        "septoria leaf spot": 4,
        "tomato_spider_mites": 5,
        "spider_mites": 5,
        "spider mites": 5,
        "two-spotted spider mite": 5,
        "tomato_target_spot": 6,
        "target_spot": 6,
        "target spot": 6,
        "tomato_yellow_leaf_curl_virus": 7,
        "yellow_leaf_curl_virus": 7,
        "tylcv": 7,
        "tomato_mosaic_virus": 8,
        "mosaic_virus": 8,
        "tmv": 8,
        "healthy": 9,
        "tomato_healthy": 9,
    }
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dhash_64(image: Image.Image) -> str:
    """Compute 64-bit difference hash for near-duplicate detection."""
    gray = image.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    arr = np.asarray(gray, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = "".join("1" if b else "0" for b in diff.flatten())
    return f"{int(bits, 2):016x}"


def hamming_hex(a: str, b: str) -> int:
    return (int(a, 16) ^ int(b, 16)).bit_count()


def infer_class_index(path: Path) -> Optional[int]:
    parent_key = path.parent.name.strip().lower()
    if parent_key in CLASS_ALIASES:
        return CLASS_ALIASES[parent_key]
    normalized = parent_key.replace("___", "_").replace("  ", " ").strip()
    return CLASS_ALIASES.get(normalized)


def iter_images(root: Optional[Path]) -> Iterable[Path]:
    if root is None or not root.exists():
        return []
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS)


def inspect_image_quality(path: Path) -> Tuple[bool, str, Optional[str], Optional[Tuple[int, int]]]:
    """Basic integrity + brightness + flatness check (mirrors backend safety spirit)."""
    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            rgb = img.convert("RGB")
            dims = rgb.size
            arr = np.asarray(rgb, dtype=np.float32)
            gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
            mean_b = float(gray.mean())
            std_b = float(gray.std())
            dh = dhash_64(rgb)
            if dims[0] < 16 or dims[1] < 16:
                return False, "dimensions_too_small", dh, dims
            if std_b < 8.0:
                return False, "blank_or_uniform", dh, dims
            if mean_b < 25.0:
                return False, "underexposed_too_dark", dh, dims
            if mean_b > 235.0:
                return False, "overexposed_too_bright", dh, dims
            return True, "", dh, dims
    except (UnidentifiedImageError, OSError, ValueError):
        return False, "corrupt_or_unreadable", None, None


def collect_reference_hashes(dirs: List[Path], label: str) -> Tuple[set[str], List[str], List[Dict[str, Any]]]:
    exact: set[str] = set()
    dhashes: List[str] = []
    meta: List[Dict[str, Any]] = []
    for d in dirs:
        for p in iter_images(d):
            try:
                fh = sha256_file(p)
                exact.add(fh)
                with Image.open(p) as img:
                    dh = dhash_64(img)
                dhashes.append(dh)
                meta.append({"split": label, "path": str(p), "sha256": fh, "dhash": dh})
            except Exception:
                continue
    return exact, dhashes, meta


def main() -> None:
    parser = argparse.ArgumentParser(description="KisanAI Kaggle External Dataset Audit & Evaluation")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--candidate-dir", type=Path, required=True, help="External dataset dir (e.g., PlantDoc tomato)")
    parser.add_argument("--dataset-version", type=str, default="unspecified")
    parser.add_argument("--source-name", type=str, default="PlantDoc")
    parser.add_argument("--train-dir", type=Path, action="append", default=[], help="Training/fine-tuning dir(s) to check overlap against")
    parser.add_argument("--val-dir", type=Path, action="append", default=[], help="Validation/prior-eval dir(s) to check overlap against")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--near-dup-hamming", type=int, default=4, help="Max dHash Hamming distance flagged as near-duplicate")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--run-eval", action="store_true", help="Run read-only EfficientNet-B0 evaluation on eligible images")
    args = parser.parse_args()

    random.seed(args.seed)
    np.random.seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).isoformat()

    train_exact, train_dhashes, _ = collect_reference_hashes(args.train_dir, "train")
    val_exact, val_dhashes, _ = collect_reference_hashes(args.val_dir, "val")

    seen_candidate_sha: Dict[str, str] = {}
    seen_candidate_dhashes: List[Tuple[str, str]] = []
    manifest: List[Dict[str, Any]] = []
    excluded_reasons = Counter()

    for p in iter_images(args.candidate_dir):
        cls_idx = infer_class_index(p)
        fh = sha256_file(p)
        ok_quality, q_reason, dh, dims = inspect_image_quality(p)

        reasons: List[str] = []
        dup_status = "unique"
        split_history = "unknown_external_candidate"

        if cls_idx is None:
            reasons.append("missing_or_unmapped_label")
        if not ok_quality:
            reasons.append(q_reason)
        if fh in train_exact:
            reasons.append("exact_overlap_with_train_or_finetune")
            dup_status = "exact_dup_train"
            split_history = "used_in_train_or_finetune"
        elif fh in val_exact:
            reasons.append("exact_overlap_with_val_or_prior_eval")
            dup_status = "exact_dup_val"
            split_history = "used_in_val_or_prior_eval"
        elif fh in seen_candidate_sha:
            reasons.append("exact_duplicate_within_candidate")
            dup_status = "exact_dup_candidate"
        elif dh is not None:
            if any(hamming_hex(dh, rdh) <= args.near_dup_hamming for rdh in train_dhashes):
                reasons.append("near_duplicate_with_train_or_finetune")
                dup_status = "near_dup_train"
                split_history = "likely_used_in_train_or_finetune"
            elif any(hamming_hex(dh, rdh) <= args.near_dup_hamming for rdh in val_dhashes):
                reasons.append("near_duplicate_with_val_or_prior_eval")
                dup_status = "near_dup_val"
                split_history = "likely_used_in_val_or_prior_eval"
            elif any(hamming_hex(dh, cdh) <= args.near_dup_hamming for cdh, _ in seen_candidate_dhashes):
                reasons.append("near_duplicate_within_candidate")
                dup_status = "near_dup_candidate"

        if fh not in seen_candidate_sha:
            seen_candidate_sha[fh] = str(p)
        if dh is not None:
            seen_candidate_dhashes.append((dh, str(p)))

        eligible = len(reasons) == 0
        if not eligible:
            for r in reasons:
                excluded_reasons[r] += 1

        manifest.append(
            {
                "image_path": str(p),
                "source_dataset": args.source_name,
                "dataset_version": args.dataset_version,
                "ground_truth_label": CLASS_NAMES[cls_idx] if cls_idx is not None else None,
                "class_index": cls_idx,
                "production_supported": (cls_idx in SUPPORTED_CLASS_INDICES) if cls_idx is not None else None,
                "sha256": fh,
                "dhash": dh,
                "dimensions": f"{dims[0]}x{dims[1]}" if dims else None,
                "duplicate_status": dup_status,
                "split_history": split_history,
                "eligible": eligible,
                "exclusion_reason": ";".join(reasons),
                "evaluation_split": "external_independent_candidate" if eligible else "excluded",
                "prepared_at": timestamp,
            }
        )

    # Save manifests (JSON + CSV)
    manifest_json = args.output_dir / "external_eval_manifest.json"
    manifest_csv = args.output_dir / "external_eval_manifest.csv"
    manifest_json.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if manifest:
        with manifest_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(manifest[0].keys()))
            writer.writeheader()
            writer.writerows(manifest)

    eligible_rows = [r for r in manifest if r["eligible"]]
    class_counts = Counter(r["class_index"] for r in eligible_rows)
    summary = {
        "prepared_at": timestamp,
        "seed": args.seed,
        "dataset_version": args.dataset_version,
        "source_name": args.source_name,
        "reference_train_images_hashed": len(train_exact),
        "reference_val_images_hashed": len(val_exact),
        "total_candidate_images": len(manifest),
        "eligible_independent_images": len(eligible_rows),
        "excluded_images": len(manifest) - len(eligible_rows),
        "exclusion_reason_counts": dict(excluded_reasons),
        "eligible_class_coverage": {
            f"{idx}_{CLASS_NAMES[idx]}": class_counts.get(idx, 0) for idx in range(len(CLASS_NAMES))
        },
        "supported_classes_covered": {
            str(idx): class_counts.get(idx, 0) for idx in sorted(SUPPORTED_CLASS_INDICES)
        },
        "unsupported_classes_covered": {
            str(idx): class_counts.get(idx, 0) for idx in sorted(UNSUPPORTED_CLASS_INDICES)
        },
    }
    (args.output_dir / "audit_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

    # Stop before metrics if no eligible independent images exist
    if not args.run_eval or not eligible_rows:
        print("Evaluation skipped (either --run-eval omitted or 0 eligible independent images).")
        return

    # Read-only PyTorch evaluation (EfficientNet-B0 Experiment C)
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix
    from torchvision import transforms
    from torchvision.models import efficientnet_b0

    ckpt = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    assert str(ckpt.get("architecture", "")).lower() == "efficientnet_b0", "Unexpected architecture"
    assert int(ckpt.get("input_size", 224)) == 224, "Unexpected input_size"
    assert tuple(ckpt.get("class_names", ())) == CLASS_NAMES, "Class mapping mismatch"

    model = efficientnet_b0(weights=None)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, len(CLASS_NAMES))
    model.load_state_dict(ckpt["model_state_dict"], strict=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device).eval()

    tfm = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=(0.485, 0.456, 0.406), std=(0.229, 0.224, 0.225)),
        ]
    )

    y_true: List[int] = []
    y_pred: List[int] = []
    top1_scores: List[float] = []
    margins: List[float] = []
    with torch.inference_mode():
        for row in eligible_rows:
            with Image.open(row["image_path"]) as img:
                x = tfm(img.convert("RGB")).unsqueeze(0).to(device)
            probs = F.softmax(model(x), dim=1).squeeze(0).cpu()
            top2 = torch.topk(probs, k=2)
            y_true.append(int(row["class_index"]))
            y_pred.append(int(top2.indices[0].item()))
            top1_scores.append(float(top2.values[0].item()))
            margins.append(float((top2.values[0] - top2.values[1]).item()))

    acc = float(np.mean(np.array(y_true) == np.array(y_pred)))
    bal_acc = float(balanced_accuracy_score(y_true, y_pred))
    report = classification_report(
        y_true,
        y_pred,
        labels=list(range(len(CLASS_NAMES))),
        target_names=list(CLASS_NAMES),
        output_dict=True,
        zero_division=0,
    )
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(CLASS_NAMES)))).tolist()
    pred_dist = Counter(y_pred)

    eval_out = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "checkpoint": str(args.checkpoint),
        "n_samples": len(y_true),
        "overall_accuracy": round(acc, 6),
        "balanced_accuracy": round(bal_acc, 6),
        "classification_report": report,
        "confusion_matrix_labels": list(CLASS_NAMES),
        "confusion_matrix": cm,
        "prediction_distribution": {str(k): v for k, v in sorted(pred_dist.items())},
        "mean_uncalibrated_top1_score": round(float(np.mean(top1_scores)), 6),
        "mean_top1_top2_margin": round(float(np.mean(margins)), 6),
        "calibration_note": "Softmax outputs are UNCALIBRATED relative scores, not diagnostic probabilities.",
    }
    (args.output_dir / "evaluation_metrics.json").write_text(json.dumps(eval_out, indent=2), encoding="utf-8")
    print(f"Evaluation complete on n={len(y_true)} eligible images: accuracy={acc:.4f}, balanced_accuracy={bal_acc:.4f}")


if __name__ == "__main__":
    main()
