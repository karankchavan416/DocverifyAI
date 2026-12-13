#!/usr/bin/env python3
"""
DocVerify Stage 2A Diagnostic & Fusion/Calibration Experiment Script

Strict constraints:
- Does NOT create any new files, folders, CSVs, plots, logs, or artifacts.
- Does NOT read or tune against the test set (outputs/phase8/fusion/*test*).
- Does NOT modify checkpoints, Phase 8 artifacts, datasets, or frontend.
- Generates training features in memory using frozen Phase 2 & Phase 8 CNNs
  and exact DocVerifyInferenceEngine preprocessing.
- Never prints document contents or raw OCR text.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
import PIL
import sklearn
import torch
from PIL import Image
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedGroupKFold

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import (
    DATASET_DIR,
    FUSION_CALIBRATOR_PATH,
    FUSION_MODEL_PATH,
    FUSION_SCALER_PATH,
    OPERATIONAL_THRESHOLDS_PATH,
    PHASE8_FUSION_DIR,
)
from backend.inference.engine import DocVerifyInferenceEngine
from backend.inference.layouts import CANONICAL_TEMPLATE_LAYOUTS

ALL_FEATURES = [
    "p_global_fake",
    "p_patch_fake",
    "ela_inconsistency",
    "noise_inconsistency",
    "edge_variance",
    "ocr_confidence",
    "format_anomaly",
]

CANDIDATE_SETS: Dict[str, List[str]] = {
    "1_full_7": ALL_FEATURES,
    "2_no_ela": [f for f in ALL_FEATURES if f != "ela_inconsistency"],
    "3_no_fmt": [f for f in ALL_FEATURES if f != "format_anomaly"],
    "4_no_ela_no_fmt": [f for f in ALL_FEATURES if f not in ("ela_inconsistency", "format_anomaly")],
    "5_cnn_only_2": ["p_global_fake", "p_patch_fake"],
    "6_cnn_plus_ocr": ["p_global_fake", "p_patch_fake", "ocr_confidence"],
}

_WORKER_ENGINE: Optional[DocVerifyInferenceEngine] = None


def _init_worker() -> None:
    global _WORKER_ENGINE
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    torch.set_num_threads(1)
    _WORKER_ENGINE = DocVerifyInferenceEngine(enable_ocr=True)
    print(f"  Worker PID {os.getpid()} ready", flush=True)


def _extract_single_train_row(task: Tuple[str, int, str, str, str]) -> Dict[str, Any]:
    """Extract features in memory matching DocVerifyInferenceEngine.verify_document (without Grad-CAM)."""
    img_path_str, true_label, filename_tpl, base_id, subtype = task
    eng = _WORKER_ENGINE
    assert eng is not None
    p = Path(img_path_str)

    pil_image = Image.open(p).convert("RGB")
    min_dim = min(pil_image.width, pil_image.height)
    max_dim = max(pil_image.width, pil_image.height)
    if min_dim < 50 or max_dim > 8000:
        raise ValueError(f"Out of bounds dimensions for {p.name}: {pil_image.size}")
    if max_dim > 3500:
        scale = 3500.0 / max_dim
        pil_image = pil_image.resize(
            (int(pil_image.width * scale), int(pil_image.height * scale)),
            resample=Image.Resampling.LANCZOS,
        )

    tpl_id, tpl_conf = eng.identify_template(pil_image, filename_hint="")
    is_known = bool(tpl_id and str(tpl_id).upper() != "UNKNOWN" and tpl_id in CANONICAL_TEMPLATE_LAYOUTS)

    g_tensor = eng.eval_transform(pil_image).unsqueeze(0).to(eng.device)
    with torch.inference_mode():
        g_logits = eng.global_model(g_tensor)
        g_probs = torch.softmax(g_logits, dim=1).cpu().numpy()[0]
        p_global_fake = float(g_probs[1])

    if is_known:
        orig_w, orig_h = pil_image.size
        fields_dict = CANONICAL_TEMPLATE_LAYOUTS[tpl_id].get("fields", {})
        patch_tensors = []
        for f_data in fields_dict.values():
            rx, ry, rw, rh = f_data["norm_bbox"]
            gx, gy, gw, gh = int(rx * orig_w), int(ry * orig_h), int(rw * orig_w), int(rh * orig_h)
            cx, cy = gx + gw / 2.0, gy + gh / 2.0
            nw, nh = max(gw * 2.0, 32), max(gh * 2.0, 32)
            crop_x1, crop_y1 = max(0, int(cx - nw / 2.0)), max(0, int(cy - nh / 2.0))
            crop_x2, crop_y2 = min(orig_w, int(cx + nw / 2.0)), min(orig_h, int(cy + nh / 2.0))
            crop = pil_image.crop((crop_x1, crop_y1, crop_x2, crop_y2)).convert("RGB")
            patch_tensors.append(eng.patch_transform(crop))
        if patch_tensors:
            batch = torch.stack(patch_tensors, dim=0).to(eng.device)
            with torch.inference_mode():
                probs = torch.softmax(eng.patch_model(batch), dim=1)[:, 1].cpu().numpy()
            p_patch_fake = float(np.mean([round(float(x), 4) for x in probs]))
        else:
            p_patch_fake = np.nan
    else:
        p_patch_fake = np.nan

    forensics = eng.compute_forensics(pil_image)

    if is_known:
        ocr_findings = eng.extract_ocr_fields(pil_image, tpl_id)
        total_fields = len(ocr_findings)
        failed_fields = sum(1 for f in ocr_findings if f.get("ocr_failed"))
        succeeded_fields = total_fields - failed_fields
        detected_confs = [
            f["confidence"] for f in ocr_findings
            if f.get("text_detected") and f.get("confidence") is not None
        ]
        ocr_text_detected = bool(detected_confs)
        format_anomalies = sum(1 for f in ocr_findings if f.get("text_detected") and f.get("is_anomaly"))

        if eng.ocr_reader is None or (total_fields > 0 and failed_fields == total_fields):
            ocr_status = "SERVICE_UNAVAILABLE_OR_FAILED"
            ocr_conf = np.nan
            fmt_anom = np.nan
        elif failed_fields > 0 and succeeded_fields > 0:
            ocr_status = "PARTIAL_FAILURE"
            ocr_conf = float(np.mean(detected_confs)) if detected_confs else np.nan
            fmt_anom = 1.0 if format_anomalies > 0 else np.nan
        elif not ocr_text_detected:
            ocr_status = "NO_TEXT_DETECTED"
            ocr_conf = np.nan
            fmt_anom = np.nan
        else:
            ocr_status = "DETECTED"
            ocr_conf = float(np.mean(detected_confs))
            fmt_anom = 1.0 if format_anomalies > 0 else 0.0
    else:
        ocr_status = "SKIPPED_UNSUPPORTED_TEMPLATE"
        ocr_conf = np.nan
        fmt_anom = np.nan

    return {
        "image_filename": p.name,
        "true_label": int(true_label),
        "filename_template": filename_tpl,
        "predicted_template": tpl_id,
        "template_supported": is_known,
        "base_id": base_id,
        "subtype": subtype,
        "ocr_status": ocr_status,
        "p_global_fake": p_global_fake,
        "p_patch_fake": p_patch_fake,
        "ela_inconsistency": float(forensics["ela_inconsistency"]),
        "noise_inconsistency": float(forensics["noise_inconsistency"]),
        "edge_variance": float(forensics["edge_variance"]),
        "ocr_confidence": ocr_conf,
        "format_anomaly": fmt_anom,
    }


def parse_doc_metadata(filename: str, true_label: int) -> Tuple[str, str, str]:
    stem = Path(filename).stem
    parts = filename.split("_")
    tpl = "rus_internalpassport" if parts[0] == "rus" else "_".join(parts[:2])
    base_id = stem.split("_fake_")[0]
    if true_label == 0:
        subtype = "genuine"
    elif "_fake_" in stem:
        fake_tail = stem.split("_fake_", 1)[1]
        subtype = "fake_type_" + fake_tail.split("_")[0]
    else:
        subtype = "forged_other"
    return tpl, base_id, subtype


def generate_split_features_in_memory(split_name: str, max_workers: int = 4) -> pd.DataFrame:
    tasks: List[Tuple[str, int, str, str, str]] = []
    seen_names = set()
    for cls_name, lbl in [("genuine", 0), ("forged", 1)]:
        d = DATASET_DIR / split_name / cls_name
        for p in sorted(d.iterdir()):
            if p.is_file():
                assert p.name not in seen_names, f"Duplicate filename: {p.name}"
                seen_names.add(p.name)
                tpl, base_id, subtype = parse_doc_metadata(p.name, lbl)
                tasks.append((str(p), lbl, tpl, base_id, subtype))

    t0 = time.time()
    print(f"[In-Memory Feature Extraction] Extracting {len(tasks)} {split_name} images using {max_workers} workers...", flush=True)
    rows: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max_workers, initializer=_init_worker) as pool:
        for i, row in enumerate(pool.map(_extract_single_train_row, tasks, chunksize=2), start=1):
            rows.append(row)
            if i % 50 == 0 or i == len(tasks):
                print(f"  [{split_name}] Progress: {i}/{len(tasks)} ({time.time() - t0:.1f}s)", flush=True)

    df = pd.DataFrame(rows)
    assert len(df) == len(tasks)
    assert df["image_filename"].nunique() == len(tasks)
    return df


def standardize_fit_transform(X_tr: np.ndarray, X_ev: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Fit mean/std on non-NaN train rows; map NaNs to 0.0 standardized (matching engine.py neutral evidence)."""
    means = np.nanmean(X_tr, axis=0)
    stds = np.nanstd(X_tr, axis=0, ddof=0)
    stds = np.where(stds < 1e-6, 1.0, stds)

    def _apply(X: np.ndarray) -> np.ndarray:
        out = (X - means) / stds
        return np.where(np.isnan(out), 0.0, out)

    return _apply(X_tr), _apply(X_ev), means, stds


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> Tuple[float, List[Dict[str, Any]]]:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    details: List[Dict[str, Any]] = []
    n = len(y_true)
    for i in range(n_bins):
        lo, hi = float(bins[i]), float(bins[i + 1])
        mask = (y_prob >= lo) & (y_prob <= hi) if i == n_bins - 1 else (y_prob >= lo) & (y_prob < hi)
        cnt = int(mask.sum())
        if cnt > 0:
            obs = float(y_true[mask].mean())
            pred = float(y_prob[mask].mean())
            ece += (cnt / n) * abs(obs - pred)
            details.append({"bin": f"[{lo:.1f},{hi:.1f}]", "n": cnt, "pred": round(pred, 4), "obs": round(obs, 4)})
    return round(ece, 6), details


def eval_metrics(y_true: np.ndarray, y_score: np.ndarray, threshold: float = 0.5) -> Dict[str, Any]:
    y_pred = (y_score >= threshold).astype(int)
    tn, fp, fn, tp = [int(x) for x in confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()]
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
    ece, _ = compute_ece(y_true, y_score, 10)
    return {
        "n": len(y_true),
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "acc": round(float(accuracy_score(y_true, y_pred)), 4),
        "bal_acc": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "prec": round(prec, 4),
        "rec": round(rec, 4),
        "spec": round(spec, 4),
        "f1": round(f1, 4),
        "fpr": round(fp / (fp + tn) if (fp + tn) > 0 else 0.0, 4),
        "fnr": round(fn / (fn + tp) if (fn + tp) > 0 else 0.0, 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_score)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_score)), 4),
        "brier": round(float(brier_score_loss(y_true, y_score)), 4),
        "logloss_auto": round(float(log_loss(y_true, y_score)), 4),
        "logloss_1e15": round(float(log_loss(y_true, np.clip(y_score, 1e-15, 1.0 - 1e-15))), 4),
        "ece": round(ece, 4),
    }


def probs_to_logit(p: np.ndarray) -> np.ndarray:
    p_c = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p_c / (1.0 - p_c)).reshape(-1, 1)


def run_stage_2a() -> None:
    print(f"Environment: Python={sys.version.split()[0]}, sklearn={sklearn.__version__}, numpy={np.__version__}, pandas={pd.__version__}, torch={torch.__version__}, PIL={PIL.__version__}")

    df_train = generate_split_features_in_memory("train", max_workers=4)
    df_val_live = generate_split_features_in_memory("val", max_workers=4)
    df_val = pd.read_csv(PHASE8_FUSION_DIR / "validation_features.csv")
    df_val["base_id"] = df_val["image_filename"].apply(lambda x: Path(x).stem.split("_fake_")[0])
    df_val["subtype"] = [parse_doc_metadata(fn, lbl)[2] for fn, lbl in zip(df_val["image_filename"], df_val["true_label"])]

    # Align df_val_live to df_val row order by image_filename and verify 1-to-1 label parity
    assert set(df_val_live["image_filename"]) == set(df_val["image_filename"]), "Val filename mismatch!"
    df_val_live = df_val_live.set_index("image_filename").loc[df_val["image_filename"]].reset_index()
    assert (df_val_live["true_label"].values == df_val["true_label"].values).all(), "Val true_label mismatch!"

    print("\n[Validation Parity Check] Live vs Saved validation_features.csv (N=337):")
    print("  Live Val OCR status counts:", df_val_live["ocr_status"].value_counts().to_dict())
    print("  Live Val template match vs filename:", int((df_val_live["filename_template"] == df_val_live["predicted_template"]).sum()), "/", len(df_val_live))
    print("  Live Val missing feature counts:", df_val_live[ALL_FEATURES].isna().sum().to_dict())
    tolerances = {
        "p_global_fake": 1e-4,
        "p_patch_fake": 1e-4,
        "ela_inconsistency": 1e-4,
        "noise_inconsistency": 1e-4,
        "edge_variance": 1e-2,
        "ocr_confidence": 1e-3,
        "format_anomaly": 0.0,
    }
    for col in ALL_FEATURES:
        s_val = df_val[col].values.astype(np.float64)
        l_val = df_val_live[col].values.astype(np.float64)
        valid = (~np.isnan(s_val)) & (~np.isnan(l_val))
        n_comp = int(valid.sum())
        n_miss = int((~valid).sum())
        diff = np.abs(l_val[valid] - s_val[valid])
        tol = tolerances[col]
        n_match = int((diff <= tol).sum())
        if col == "format_anomaly":
            n_mismatch = n_comp - n_match
            print(f"  {col:20s} | comp={n_comp}, miss={n_miss} | exact_match={n_match}/{n_comp}, mismatch={n_mismatch} ({n_mismatch/max(n_comp,1)*100:.2f}%) | saved_mean={np.nanmean(s_val):.4f}, live_mean={np.nanmean(l_val):.4f}")
        else:
            print(f"  {col:20s} | comp={n_comp}, miss={n_miss} | MAD={diff.mean():.6f}, MaxAD={diff.max():.6f} | within_tol({tol})={n_match}/{n_comp} | saved_mean={np.nanmean(s_val):.4f}, live_mean={np.nanmean(l_val):.4f}")

    print("\n[Stage 2A.3 Summary] Train rows:", len(df_train), "| Class counts:", df_train["true_label"].value_counts().to_dict())
    print("  Unique base_id groups:", df_train["base_id"].nunique())
    print("  Template match vs filename match:", int((df_train["filename_template"] == df_train["predicted_template"]).sum()), "/", len(df_train))
    print("  OCR status counts:", df_train["ocr_status"].value_counts().to_dict())
    print("  Missing feature counts:", df_train[ALL_FEATURES].isna().sum().to_dict())

    # Verify zero group overlap between train and val
    overlap_groups = set(df_train["base_id"]).intersection(set(df_val["base_id"]))
    print("  Train/Val base_id overlap:", len(overlap_groups))

    # Stage 2A.4: 5-fold StratifiedGroupKFold on training split only
    sgkf = StratifiedGroupKFold(n_splits=5)
    y_tr_all = df_train["true_label"].values
    groups_tr = df_train["base_id"].values
    splits = list(sgkf.split(df_train, y_tr_all, groups_tr))

    print("\n[Stage 2A.4] 5-Fold StratifiedGroupKFold Structure (Train N=1565, 703 base_id groups):")
    for f_idx, (tr_idx, va_idx) in enumerate(splits):
        g_va = len(set(groups_tr[va_idx]))
        c0 = int((y_tr_all[va_idx] == 0).sum())
        c1 = int((y_tr_all[va_idx] == 1).sum())
        assert len(set(groups_tr[tr_idx]).intersection(set(groups_tr[va_idx]))) == 0
        print(f"  Fold {f_idx}: n={len(va_idx)}, groups={g_va}, genuine(0)={c0}, forged(1)={c1}")

    print("\n[Stage 2A.4] Grouped CV Comparison (LogisticRegression C=0.5, StandardScaler per fold):")
    oof_raw_preds: Dict[str, np.ndarray] = {}
    fold_weights: Dict[str, List[np.ndarray]] = {}

    for cand_name, cols in CANDIDATE_SETS.items():
        X_all = df_train[cols].values.astype(np.float64)
        oof = np.zeros(len(df_train), dtype=np.float64)
        fold_metrics = []
        weights_list = []

        for f_idx, (tr_idx, va_idx) in enumerate(splits):
            X_tr_s, X_va_s, _, _ = standardize_fit_transform(X_all[tr_idx], X_all[va_idx])
            clf = LogisticRegression(C=0.5, max_iter=1000, random_state=42)
            clf.fit(X_tr_s, y_tr_all[tr_idx])
            p_va = clf.predict_proba(X_va_s)[:, 1]
            oof[va_idx] = p_va
            weights_list.append(clf.coef_[0].copy())
            fold_metrics.append(eval_metrics(y_tr_all[va_idx], p_va, 0.5))

        oof_raw_preds[cand_name] = oof
        fold_weights[cand_name] = weights_list

        pooled = eval_metrics(y_tr_all, oof, 0.5)
        accs = [m["acc"] for m in fold_metrics]
        aucs = [m["roc_auc"] for m in fold_metrics]
        lls = [m["logloss_auto"] for m in fold_metrics]
        print(
            f"  {cand_name:16s} | OOF Acc={pooled['acc']:.4f} (fold {np.mean(accs):.4f}+/-{np.std(accs):.4f}) "
            f"| F1={pooled['f1']:.4f} | AUC={pooled['roc_auc']:.4f} (fold {np.mean(aucs):.4f}+/-{np.std(aucs):.4f}) "
            f"| PR-AUC={pooled['pr_auc']:.4f} | Brier={pooled['brier']:.4f} | LogLoss={pooled['logloss_auto']:.4f} (+/-{np.std(lls):.4f}) | ECE={pooled['ece']:.4f}"
        )

    # Print fold-by-fold details for key candidates
    for cand_name in ["1_full_7", "4_no_ela_no_fmt"]:
        W = np.vstack(fold_weights[cand_name])
        cols = CANDIDATE_SETS[cand_name]
        print(f"\n  Fold weight stability for {cand_name} (mean +/- std [min, max]):")
        for j, col in enumerate(cols):
            print(f"    {col:20s}: {W[:, j].mean():+.4f} +/- {W[:, j].std():.4f} [{W[:, j].min():+.4f}, {W[:, j].max():+.4f}]")

    # Stage 2A.5: Calibration evaluation on cross-fitted training OOF predictions
    print("\n[Stage 2A.5] Cross-Fitted Calibration Evaluation on Training OOF (nested 5-fold grouped OOF):")
    for cand_name in ["1_full_7", "4_no_ela_no_fmt", "6_cnn_plus_ocr"]:
        p_raw_oof = oof_raw_preds[cand_name]
        p_platt_oof = np.zeros_like(p_raw_oof)
        p_iso_oof = np.zeros_like(p_raw_oof)

        for tr_idx, va_idx in splits:
            platt = LogisticRegression(C=1e6, max_iter=1000, random_state=42)
            platt.fit(probs_to_logit(p_raw_oof[tr_idx]), y_tr_all[tr_idx])
            p_platt_oof[va_idx] = platt.predict_proba(probs_to_logit(p_raw_oof[va_idx]))[:, 1]

            iso = IsotonicRegression(out_of_bounds="clip")
            iso.fit(p_raw_oof[tr_idx], y_tr_all[tr_idx])
            p_iso_oof[va_idx] = iso.predict(p_raw_oof[va_idx])

        print(f"  Candidate: {cand_name}")
        for cal_name, p_cal in [("raw", p_raw_oof), ("platt_oof", p_platt_oof), ("isotonic_oof", p_iso_oof)]:
            m = eval_metrics(y_tr_all, p_cal, 0.5)
            near0 = int((p_cal <= 1e-4).sum())
            near1 = int((p_cal >= 1.0 - 1e-4).sum())
            ece, bins = compute_ece(y_tr_all, p_cal, 10)
            print(
                f"    {cal_name:12s} | Brier={m['brier']:.4f} | LogLoss(auto)={m['logloss_auto']:.4f} | LogLoss(1e-15)={m['logloss_1e15']:.4f} "
                f"| ECE={ece:.4f} | <=1e-4: {near0} | >=1-1e-4: {near1}"
            )
            print(f"      Bins: {bins}")

    # Stage 2A.6: Fit final candidates on FULL training split, calibrate on training OOF, evaluate on Validation ONLY
    print("\n[Stage 2A.6] Validation Evaluation (N=337, NO fitting on validation labels):")
    y_val = df_val["true_label"].values

    # Existing Phase 8 baseline on validation (in-sample warning!)
    p8_scaler = joblib.load(FUSION_SCALER_PATH)
    p8_clf = joblib.load(FUSION_MODEL_PATH)
    p8_cal = joblib.load(FUSION_CALIBRATOR_PATH)
    p8_val_raw = p8_clf.predict_proba(p8_scaler.transform(df_val[ALL_FEATURES].values))[:, 1]
    p8_val_cal = p8_cal.predict(p8_val_raw)
    print("  [Phase 8 Baseline IN-SAMPLE on Val] Raw@0.50:", eval_metrics(y_val, p8_val_raw, 0.50))
    print("  [Phase 8 Baseline IN-SAMPLE on Val] Cal@0.72:", eval_metrics(y_val, p8_val_cal, 0.72))

    val_results_store = {}
    for cand_name in ["1_full_7", "2_no_ela", "3_no_fmt", "4_no_ela_no_fmt", "6_cnn_plus_ocr"]:
        cols = CANDIDATE_SETS[cand_name]
        X_tr_full = df_train[cols].values.astype(np.float64)
        X_val_full = df_val[cols].values.astype(np.float64)
        X_tr_s, X_val_s, _, _ = standardize_fit_transform(X_tr_full, X_val_full)

        clf_full = LogisticRegression(C=0.5, max_iter=1000, random_state=42)
        clf_full.fit(X_tr_s, y_tr_all)
        p_val_raw = clf_full.predict_proba(X_val_s)[:, 1]

        # Fit Platt & Isotonic on cross-fitted training OOF predictions (NOT on validation!)
        platt_full = LogisticRegression(C=1e6, max_iter=1000, random_state=42)
        platt_full.fit(probs_to_logit(oof_raw_preds[cand_name]), y_tr_all)
        p_val_platt = platt_full.predict_proba(probs_to_logit(p_val_raw))[:, 1]

        iso_full = IsotonicRegression(out_of_bounds="clip")
        iso_full.fit(oof_raw_preds[cand_name], y_tr_all)
        p_val_iso = iso_full.predict(p_val_raw)

        # Youden's J threshold on validation for Platt
        fpr_v, tpr_v, thr_v = roc_curve(y_val, p_val_platt)
        best_j_idx = int(np.argmax(tpr_v - fpr_v))
        youden_thr = round(float(thr_v[best_j_idx]), 4)

        print(f"\n  Candidate {cand_name} (fitted on Train N=1565, calibrated on Train OOF):")
        print("    Raw @0.50     :", eval_metrics(y_val, p_val_raw, 0.50))
        print("    Platt @0.50   :", eval_metrics(y_val, p_val_platt, 0.50))
        print(f"    Platt @{youden_thr:.4f} :", eval_metrics(y_val, p_val_platt, youden_thr))
        print("    Isotonic @0.50:", eval_metrics(y_val, p_val_iso, 0.50))
        val_results_store[cand_name] = (p_val_platt, youden_thr)

    # Per-template validation breakdown for 4_no_ela_no_fmt (Platt @0.50) vs Phase 8 baseline
    p_best_val, _ = val_results_store["4_no_ela_no_fmt"]
    print("\n  Per-Template Validation Breakdown (4_no_ela_no_fmt Platt @0.50 vs Phase 8 Cal @0.72):")
    for tpl, grp_idx in df_val.groupby("template").groups.items():
        idx = list(grp_idx)
        yt = y_val[idx]
        m_new = eval_metrics(yt, p_best_val[idx], 0.50)
        m_p8 = eval_metrics(yt, p8_val_cal[idx], 0.72)
        print(
            f"    {tpl:20s} n={len(idx):2d} | New(Platt@0.50) Acc={m_new['acc']:.3f} F1={m_new['f1']:.3f} AUC={m_new['roc_auc']:.3f} "
            f"| Phase8(InSample@0.72) Acc={m_p8['acc']:.3f} F1={m_p8['f1']:.3f} AUC={m_p8['roc_auc']:.3f}"
        )

    # Re-evaluate candidates on BOTH saved and live recomputed validation features
    print("\n[Stage 2A Parity] Re-evaluating Candidates on LIVE Recomputed Validation Features (N=337):")
    for cand_name, pre_thr in [("1_full_7", 0.50), ("3_no_fmt", 0.3531), ("4_no_ela_no_fmt", 0.6159)]:
        cols = CANDIDATE_SETS[cand_name]
        X_tr_full = df_train[cols].values.astype(np.float64)
        X_val_live = df_val_live[cols].values.astype(np.float64)
        X_tr_s, X_val_live_s, _, _ = standardize_fit_transform(X_tr_full, X_val_live)

        clf_full = LogisticRegression(C=0.5, max_iter=1000, random_state=42)
        clf_full.fit(X_tr_s, y_tr_all)
        p_val_live_raw = clf_full.predict_proba(X_val_live_s)[:, 1]

        platt_full = LogisticRegression(C=1e6, max_iter=1000, random_state=42)
        platt_full.fit(probs_to_logit(oof_raw_preds[cand_name]), y_tr_all)
        p_val_live_platt = platt_full.predict_proba(probs_to_logit(p_val_live_raw))[:, 1]

        fpr_l, tpr_l, thr_l = roc_curve(y_val, p_val_live_platt)
        live_youden_thr = round(float(thr_l[int(np.argmax(tpr_l - fpr_l))]), 4)
        _, live_bins = compute_ece(y_val, p_val_live_platt, 10)

        print(f"\n  Candidate {cand_name} on LIVE Val (fitted on Train N=1565, Platt on Train OOF):")
        print("    Platt @0.50 (preselected)         :", eval_metrics(y_val, p_val_live_platt, 0.50))
        if pre_thr != 0.50:
            print(f"    Platt @{pre_thr:.4f} (saved-val Youden)  :", eval_metrics(y_val, p_val_live_platt, pre_thr))
        print(f"    Platt @{live_youden_thr:.4f} (LIVE-VAL SELECTED, biased):", eval_metrics(y_val, p_val_live_platt, live_youden_thr))
        print("    Calibration bins (10 uniform)     :", live_bins)

        if cand_name in ("3_no_fmt", "4_no_ela_no_fmt"):
            print(f"    Per-Template LIVE Val ({cand_name} Platt @0.50):")
            for tpl, grp_idx in df_val_live.groupby("filename_template").groups.items():
                idx = list(grp_idx)
                yt = y_val[idx]
                m_l = eval_metrics(yt, p_val_live_platt[idx], 0.50)
                print(f"      {tpl:20s} n={len(idx):2d} | Acc={m_l['acc']:.3f} F1={m_l['f1']:.3f} AUC={m_l['roc_auc']:.3f} TN={m_l['tn']} FP={m_l['fp']} FN={m_l['fn']} TP={m_l['tp']}")

    # Stage 2A.7: Investigate negative weights for ela_inconsistency and format_anomaly
    print("\n[Stage 2A.7] Investigation of ela_inconsistency and format_anomaly (Train & Val only):")
    for split_name, dff in [("Train (N=1565)", df_train), ("Val (N=337)", df_val)]:
        print(f"  {split_name} by Class:")
        print(dff.groupby("true_label")[["ela_inconsistency", "format_anomaly", "ocr_confidence"]].agg(["count", "mean", "std", "median"]).round(4).to_string())
        tpl_col = "filename_template" if "filename_template" in dff.columns else "template"
        print(f"  {split_name} by Template x Class (means):")
        print(dff.groupby([tpl_col, "true_label"])[["ela_inconsistency", "format_anomaly"]].mean().unstack().round(4).to_string())
        print(f"  {split_name} by Forgery Subtype (means):")
        print(dff.groupby("subtype")[["ela_inconsistency", "format_anomaly", "p_global_fake", "p_patch_fake"]].agg(["count", "mean"]).round(4).to_string())


if __name__ == "__main__":
    run_stage_2a()
