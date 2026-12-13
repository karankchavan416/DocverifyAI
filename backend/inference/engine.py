#!/usr/bin/env python3
"""
DocVerify - Production Multi-Modal Inference Engine (Phase 8 Remediated Standard)
Author: Senior ML, Computer Vision & Security Research Engineer

Remediation Highlights:
1. Safe Pillow RGB conversion (handles CMYK JPEGs seamlessly).
2. Autonomous template identification (src/template_matcher.py) with zero reliance on filename hints.
3. Global Document Classification (Frozen EfficientNet-B0 backbone: models/phase2/best_model.pth).
4. Mathematically Correct Explainability (CorrectedGradCAM with exact inverse coordinate mapping).
5. Remediated Dedicated Local Patch Verification (models/phase8/dedicated_patch_model.pth) on canonical layout fields.
6. Multi-Modal Evidence Fusion with True Isotonic Calibration (models/phase8/fusion_calibrator.joblib).
7. Monotonically Ordered Operational Thresholds (Balanced: 0.7200, Conservative: 0.5000, Strict: 0.8000).
8. Resilient error handling (handles corrupted inputs, oversized images, and OCR timeouts gracefully).
"""

from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path
import json
import io
import re
import numpy as np
import pandas as pd
from PIL import Image, ImageChops, ImageEnhance, ImageFilter
import joblib

import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision.models as models
import torchvision.transforms as transforms

from backend.config import (
    PROJECT_ROOT, PHASE2_MODEL_PATH, IMAGENET_MEAN, IMAGENET_STD
)
from backend.inference.layouts import CANONICAL_TEMPLATE_LAYOUTS, get_template_display_name
from backend.inference.matcher import identify_document_template
from backend.inference.gradcam import CorrectedGradCAM

PHASE8_PATCH_MODEL = PROJECT_ROOT / "models" / "phase8" / "dedicated_patch_model.pth"
PHASE8_FUSION_WEIGHTS = PROJECT_ROOT / "outputs" / "phase8" / "fusion" / "fusion_weights.json"
PHASE8_THRESHOLDS = PROJECT_ROOT / "outputs" / "phase8" / "fusion" / "operational_thresholds.json"
PHASE8_CALIBRATOR = PROJECT_ROOT / "models" / "phase8" / "fusion_calibrator.joblib"


class DocVerifyInferenceEngine:
    def __init__(
        self,
        global_model_path: Optional[Path] = None,
        patch_model_path: Optional[Path] = None,
        fusion_weights_path: Optional[Path] = None,
        thresholds_path: Optional[Path] = None,
        calibrator_path: Optional[Path] = None,
        device: Optional[torch.device] = None,
        enable_ocr: bool = True
    ):
        self.device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.enable_ocr = enable_ocr

        # 1. Paths resolution
        self.global_model_path = global_model_path or PHASE2_MODEL_PATH
        self.patch_model_path = patch_model_path or PHASE8_PATCH_MODEL
        self.fusion_weights_path = fusion_weights_path or PHASE8_FUSION_WEIGHTS
        self.thresholds_path = thresholds_path or PHASE8_THRESHOLDS
        self.calibrator_path = calibrator_path or PHASE8_CALIBRATOR

        # 2. Setup transforms
        self.eval_transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
        ])

        self.patch_transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
        ])

        # 3. Load Models
        self.global_model = self._load_classifier(self.global_model_path, "Global Model")
        self.patch_model = self._load_classifier(self.patch_model_path, "Dedicated Patch Model")
        self.target_layer = self.global_model.features[8]

        # 4. Load Fusion Parameters and Calibrator
        self.fusion_params = self._load_fusion_params()
        self.calibrator = self._load_calibrator()

        # 5. Load Operational Thresholds
        self.thresholds = self._load_thresholds()

        # 6. Initialize OCR Engine lazily
        self.ocr_reader = None
        if self.enable_ocr:
            try:
                import easyocr
                self.ocr_reader = easyocr.Reader(['en'], gpu=torch.cuda.is_available())
            except Exception as e:
                print(f"Warning: OCR engine initialization deferred: {e}")

    def _load_classifier(self, checkpoint_path: Path, name: str) -> nn.Module:
        """Loads EfficientNet-B0 binary classifier."""
        model = models.efficientnet_b0(weights=None)
        in_features = model.classifier[1].in_features
        model.classifier[1] = nn.Linear(in_features, 2)

        if checkpoint_path.exists():
            checkpoint = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
            state_dict = checkpoint.get("model_state_dict", checkpoint)
            model.load_state_dict(state_dict)
            model.to(self.device)
            model.eval()
            print(f"Loaded {name} weights from {checkpoint_path}")
            return model
        else:
            raise FileNotFoundError(f"Missing {name} checkpoint at {checkpoint_path}")

    def _load_fusion_params(self) -> Dict[str, Any]:
        """Loads Phase 8 validation-derived fusion weights and scaler parameters."""
        if self.fusion_weights_path.exists():
            with open(self.fusion_weights_path, "r", encoding="utf-8") as f:
                params = json.load(f)
            return params
        else:
            # Fallback to Phase 8 default parameters
            return {
                "intercept": 0.8106,
                "feature_weights": {
                    "p_global_fake": 2.9232, "p_patch_fake": 1.5644,
                    "ela_inconsistency": -1.6811, "noise_inconsistency": -0.4144,
                    "edge_variance": 0.0542, "ocr_confidence": -0.8589, "format_anomaly": -0.4393
                },
                "scaler_mean": {
                    "p_global_fake": 0.5102, "p_patch_fake": 0.1058,
                    "ela_inconsistency": 0.2440, "noise_inconsistency": 17.1608,
                    "edge_variance": 2611.6723, "ocr_confidence": 0.7006, "format_anomaly": 0.2285
                },
                "scaler_scale": {
                    "p_global_fake": 0.3074, "p_patch_fake": 0.0896,
                    "ela_inconsistency": 0.2977, "noise_inconsistency": 8.1989,
                    "edge_variance": 976.8066, "ocr_confidence": 0.2886, "format_anomaly": 0.4199
                },
                "feature_order": [
                    "p_global_fake", "p_patch_fake", "ela_inconsistency",
                    "noise_inconsistency", "edge_variance", "ocr_confidence", "format_anomaly"
                ]
            }

    def _load_calibrator(self) -> Optional[Any]:
        """Loads fitted Isotonic Regression calibrator."""
        if self.calibrator_path.exists():
            try:
                return joblib.load(self.calibrator_path)
            except Exception as e:
                print(f"Warning: Failed to load calibrator from {self.calibrator_path}: {e}")
        return None

    def _load_thresholds(self) -> Dict[str, float]:
        """Loads Phase 8 operational decision thresholds."""
        if self.thresholds_path.exists():
            with open(self.thresholds_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {
                "balanced": float(data.get("balanced_threshold", 0.7200)),
                "conservative": float(data.get("conservative_kyc_threshold", 0.5000)),
                "strict": float(data.get("strict_antifraud_threshold", 0.8000))
            }
        return {"balanced": 0.7200, "conservative": 0.5000, "strict": 0.8000}

    def identify_template(self, pil_image: Image.Image, filename_hint: str = "") -> Tuple[str, float]:
        """
        Autonomous, explainable template identification without filename leakage.
        """
        res = identify_document_template(pil_image, ocr_text=None, filename_hint=None)
        return res["template_id"], res["template_confidence"]

    def compute_forensics(self, pil_image: Image.Image) -> Dict[str, float]:
        """Computes Error Level Analysis (ELA), noise residual variance, and edge sharpness."""
        im_rgb = pil_image.convert("RGB")
        buf = io.BytesIO()
        im_rgb.save(buf, format="JPEG", quality=90)
        buf.seek(0)
        recomp = Image.open(buf)
        diff = ImageChops.difference(im_rgb, recomp)
        diff_arr = np.asarray(diff, dtype=np.float32)

        ela_mean = float(np.mean(diff_arr))
        h, w, _ = diff_arr.shape
        q1 = diff_arr[:h//2, :w//2]
        q2 = diff_arr[:h//2, w//2:]
        q3 = diff_arr[h//2:, :w//2]
        q4 = diff_arr[h//2:, w//2:]
        ela_inconsistency = float(np.std([np.mean(q1), np.mean(q2), np.mean(q3), np.mean(q4)]))

        gray = im_rgb.convert("L")
        med = gray.filter(ImageFilter.MedianFilter(size=3))
        noise = ImageChops.difference(gray, med)
        noise_arr = np.asarray(noise, dtype=np.float32)

        nq1 = noise_arr[:h//2, :w//2]
        nq2 = noise_arr[:h//2, w//2:]
        nq3 = noise_arr[h//2:, :w//2]
        nq4 = noise_arr[h//2:, w//2:]
        noise_inconsistency = float(np.std([np.var(nq1), np.var(nq2), np.var(nq3), np.var(nq4)]))

        edges = gray.filter(ImageFilter.FIND_EDGES)
        edge_var = float(np.var(np.asarray(edges, dtype=np.float32)))

        return {
            "ela_mean": round(ela_mean, 4),
            "ela_inconsistency": round(ela_inconsistency, 4),
            "noise_inconsistency": round(noise_inconsistency, 4),
            "edge_variance": round(edge_var, 4)
        }

    def compute_gradcam(self, tensor: torch.Tensor, orig_w: int, orig_h: int, target_class: int = 1) -> Dict[str, np.ndarray]:
        """
        Computes mathematically exact Grad-CAM and HiRes-CAM with zero spatial stretching.
        """
        activations, gradients = [], []

        def fwd_hook(mod, inp, out):
            activations.append(out)

        def bwd_hook(mod, grad_in, grad_out):
            gradients.append(grad_out[0])

        h_fwd = self.target_layer.register_forward_hook(fwd_hook)
        h_bwd = self.target_layer.register_full_backward_hook(bwd_hook)

        try:
            self.global_model.zero_grad()
            logits = self.global_model(tensor)
            score = logits[0, target_class]
            score.backward(retain_graph=True)

            act = activations[0]
            grad = gradients[0]

            # Grad-CAM
            weights = torch.mean(grad, dim=(2, 3), keepdim=True)
            gc_7x7 = F.relu(torch.sum(weights * act, dim=1, keepdim=True))

            # HiRes-CAM
            hr_7x7 = F.relu(torch.sum(grad * act, dim=1, keepdim=True))

            gc_224 = F.interpolate(gc_7x7, size=(224, 224), mode="bicubic", align_corners=False)
            hr_224 = F.interpolate(hr_7x7, size=(224, 224), mode="bicubic", align_corners=False)

            def norm_map(m):
                mx, mn = np.max(m), np.min(m)
                if mx - mn > 1e-8:
                    return (m - mn) / (mx - mn)
                return np.zeros_like(m)

            gc_224_np = norm_map(gc_224.squeeze().detach().cpu().numpy())
            hr_224_np = norm_map(hr_224.squeeze().detach().cpu().numpy())

            # Remediated Inverse Coordinate Back-Projection
            gc_orig = CorrectedGradCAM.map_cam_to_original_image(gc_224_np, orig_w, orig_h)
            hr_orig = CorrectedGradCAM.map_cam_to_original_image(hr_224_np, orig_w, orig_h)

            return {
                "gradcam": norm_map(gc_orig),
                "hirescam": norm_map(hr_orig)
            }
        except Exception as e:
            print(f"CAM computation error: {e}")
            return {
                "gradcam": np.zeros((orig_h, orig_w), dtype=np.float32),
                "hirescam": np.zeros((orig_h, orig_w), dtype=np.float32)
            }
        finally:
            h_fwd.remove()
            h_bwd.remove()

    def run_patch_inspection(self, pil_image: Image.Image, template_id: str) -> List[Dict[str, Any]]:
        """
        Evaluates candidate fields with the remediated Phase 8 patch model.
        Returns empty list if template is unknown or unsupported (no fallback to alb_id).
        """
        if not template_id or str(template_id).upper() == "UNKNOWN" or template_id not in CANONICAL_TEMPLATE_LAYOUTS:
            return []

        orig_w, orig_h = pil_image.size
        tpl_meta = CANONICAL_TEMPLATE_LAYOUTS[template_id]
        fields_dict = tpl_meta.get("fields", {})

        patch_results = []
        for f_name, f_data in fields_dict.items():
            rx, ry, rw, rh = f_data["norm_bbox"]
            gx = int(rx * orig_w)
            gy = int(ry * orig_h)
            gw = int(rw * orig_w)
            gh = int(rh * orig_h)

            cx, cy = gx + gw / 2.0, gy + gh / 2.0
            nw, nh = max(gw * 2.0, 32), max(gh * 2.0, 32)

            crop_x1 = max(0, int(cx - nw / 2.0))
            crop_y1 = max(0, int(cy - nh / 2.0))
            crop_x2 = min(orig_w, int(cx + nw / 2.0))
            crop_y2 = min(orig_h, int(cy + nh / 2.0))

            crop = pil_image.crop((crop_x1, crop_y1, crop_x2, crop_y2)).convert("RGB")
            p_tensor = self.patch_transform(crop).unsqueeze(0).to(self.device)

            with torch.inference_mode():
                logits = self.patch_model(p_tensor)
                probs = torch.softmax(logits, dim=1).cpu().numpy()[0]
                p_patch_fake = float(probs[1])

            patch_results.append({
                "field_name": f_name,
                "field_type": f_data.get("type", "text"),
                "crop_bbox": [crop_x1, crop_y1, crop_x2 - crop_x1, crop_y2 - crop_y1],
                "patch_prob_fake": round(p_patch_fake, 4),
                "patch_pred": "ELEVATED_SIGNAL" if p_patch_fake >= 0.50 else "NO_ELEVATED_SIGNAL"
            })

        return patch_results

    def extract_ocr_fields(self, pil_image: Image.Image, template_id: str) -> List[Dict[str, Any]]:
        """
        Extracts text from canonical layout regions using EasyOCR.
        Returns empty list if template is unknown or unsupported (no fallback to alb_id).
        Does NOT assign reassuring 0.85 confidence when OCR fails or extracts no text.
        """
        if not template_id or str(template_id).upper() == "UNKNOWN" or template_id not in CANONICAL_TEMPLATE_LAYOUTS:
            return []

        orig_w, orig_h = pil_image.size
        tpl_meta = CANONICAL_TEMPLATE_LAYOUTS[template_id]
        fields_dict = tpl_meta.get("fields", {})

        ocr_results = []
        for f_name, f_data in fields_dict.items():
            rx, ry, rw, rh = f_data["norm_bbox"]
            x1 = max(0, int(rx * orig_w))
            y1 = max(0, int(ry * orig_h))
            x2 = min(orig_w, int((rx + rw) * orig_w))
            y2 = min(orig_h, int((ry + rh) * orig_h))

            crop = pil_image.crop((x1, y1, x2, y2)).convert("RGB")
            cw, ch = crop.size
            if ch < 48:
                scale = 48.0 / max(ch, 1)
                crop = crop.resize((int(cw * scale), 48), resample=Image.Resampling.LANCZOS)
            enhancer = ImageEnhance.Contrast(crop)
            crop_enhanced = enhancer.enhance(1.25)

            raw_text = ""
            conf = 0.0
            text_detected = False
            ocr_failed = False
            if self.ocr_reader is None:
                ocr_failed = True
            else:
                try:
                    res = self.ocr_reader.readtext(np.array(crop_enhanced), detail=1)
                    if res:
                        raw_text = " ".join([r[1] for r in res])
                        confs = [float(r[2]) for r in res if len(r) > 2]
                        conf = float(np.mean(confs)) if confs else 0.0
                        text_detected = bool(raw_text.strip())
                except Exception:
                    raw_text = ""
                    conf = 0.0
                    text_detected = False
                    ocr_failed = True

            clean_text = re.sub(r'[^\w\s\-\/\.]', '', raw_text.strip())
            if not clean_text:
                conf = 0.0
                text_detected = False

            f_type = f_data.get("type", "text")
            is_anomaly = False
            if text_detected and len(clean_text) > 0:
                if f_type == "date":
                    if not re.match(r'^\d{1,4}[\-\/\.]\d{1,2}[\-\/\.]\d{2,4}$', clean_text):
                        is_anomaly = True
                elif f_type == "numeric":
                    if not any(c.isdigit() for c in clean_text):
                        is_anomaly = True

            ocr_results.append({
                "field_name": f_name,
                "field_type": f_type,
                "text": clean_text,
                "confidence": round(conf, 4) if text_detected else None,
                "text_detected": text_detected,
                "ocr_failed": ocr_failed,
                "is_anomaly": is_anomaly
            })

        return ocr_results

    def fuse_evidence(
        self,
        p_global: float,
        p_patch: Optional[float],
        forensics: Dict[str, float],
        ocr_conf: Optional[float],
        format_anomaly: Optional[int]
    ) -> Tuple[float, float]:
        """
        Executes calibrated multi-modal evidence fusion.
        Missing signals (p_patch=None, ocr_conf=None, format_anomaly=None) are mapped to
        neutral standardized values (0.0) so they do NOT falsely bias the model toward
        either authenticity or forgery.
        Returns: (raw_probability, calibrated_probability)
        """
        fp = self.fusion_params
        feat_order = fp["feature_order"]

        # Standardize features safely
        logit = float(fp["intercept"])
        for feat in feat_order:
            coef = fp["feature_weights"][feat]
            mean = fp["scaler_mean"][feat]
            scale = fp["scaler_scale"][feat]

            if feat == "p_global_fake":
                std_val = (p_global - mean) / max(scale, 1e-6)
            elif feat == "p_patch_fake":
                if p_patch is not None:
                    std_val = (p_patch - mean) / max(scale, 1e-6)
                else:
                    std_val = 0.0  # Neutral evidence: no patch prior available
            elif feat == "ocr_confidence":
                if ocr_conf is not None:
                    std_val = (ocr_conf - mean) / max(scale, 1e-6)
                else:
                    std_val = 0.0  # Neutral evidence: missing OCR is NOT evidence of authenticity
            elif feat == "format_anomaly":
                if format_anomaly is not None:
                    std_val = (float(format_anomaly) - mean) / max(scale, 1e-6)
                else:
                    std_val = 0.0  # Neutral evidence
            elif feat in forensics:
                val = forensics[feat]
                std_val = (val - mean) / max(scale, 1e-6)
            else:
                std_val = 0.0

            logit += coef * std_val

        p_raw = float(1.0 / (1.0 + np.exp(-logit)))

        # Apply Isotonic Calibrator if loaded
        if self.calibrator is not None:
            try:
                p_calib = float(self.calibrator.predict(np.array([p_raw]))[0])
            except Exception:
                p_calib = p_raw
        else:
            p_calib = p_raw

        return round(p_raw, 4), round(p_calib, 4)

    def verify_document(
        self,
        image_input: Any,
        filename_hint: str = "",
        template_override: Optional[str] = None,
        operational_mode: str = "balanced"
    ) -> Dict[str, Any]:
        """
        Executes complete production-grade multi-modal verification with resilient guards.
        """
        # 1. Input Validation and Resilient Ingestion
        if image_input is None:
            raise ValueError("No input image provided for verification.")

        if isinstance(image_input, (str, Path)):
            pil_image = Image.open(image_input).convert("RGB")
        elif isinstance(image_input, Image.Image):
            pil_image = image_input.convert("RGB")
        else:
            raise TypeError("Unsupported image input format.")

        # Dimension checks: enforce minimum and maximum safe bounds
        min_dim = min(pil_image.width, pil_image.height)
        max_dim = max(pil_image.width, pil_image.height)
        if min_dim < 50:
            raise ValueError(
                f"Image dimensions ({pil_image.width} × {pil_image.height} px) are too small for verification. "
                "Minimum required resolution is 50 × 50 pixels."
            )
        if max_dim > 8000:
            raise ValueError(
                f"Image dimensions ({pil_image.width} × {pil_image.height} px) exceed maximum allowed limit of 8000 × 8000 pixels."
            )

        # Safe pixel-count handling: Cap oversized uploads (>3500px) to prevent OOM
        if max_dim > 3500:
            scale_factor = 3500.0 / max_dim
            new_w = int(pil_image.width * scale_factor)
            new_h = int(pil_image.height * scale_factor)
            pil_image = pil_image.resize((new_w, new_h), resample=Image.Resampling.LANCZOS)

        orig_w, orig_h = pil_image.size

        # 2. Template Identification & Support Check
        is_known = False
        if template_override and str(template_override).strip().lower() != "auto":
            if template_override in CANONICAL_TEMPLATE_LAYOUTS:
                template_id = template_override
                tpl_conf = 1.0
                tpl_method = "MANUAL_USER_OVERRIDE"
                is_known = True
            else:
                template_id = "UNKNOWN"
                tpl_conf = 0.0
                tpl_method = "UNSUPPORTED_OVERRIDE"
                is_known = False
        else:
            tpl_match = identify_document_template(pil_image, filename_hint=None)
            raw_id = tpl_match.get("template_id", "unknown")
            if raw_id in CANONICAL_TEMPLATE_LAYOUTS and str(raw_id).upper() != "UNKNOWN":
                template_id = raw_id
                tpl_conf = tpl_match.get("template_confidence", tpl_match.get("confidence", 0.0))
                tpl_method = tpl_match.get("identification_method", "GEOMETRIC_ASPECT_RATIO")
                is_known = True
            else:
                template_id = "UNKNOWN"
                tpl_conf = tpl_match.get("template_confidence", tpl_match.get("confidence", 0.0))
                tpl_method = tpl_match.get("identification_method", "UNKNOWN_LOW_CONFIDENCE")
                is_known = False

        # 3. Global CNN Prediction
        g_tensor = self.eval_transform(pil_image).unsqueeze(0).to(self.device)
        with torch.inference_mode():
            g_logits = self.global_model(g_tensor)
            g_probs = torch.softmax(g_logits, dim=1).cpu().numpy()[0]
            p_global_fake = float(g_probs[1])

        # 4. Explainability Heatmaps
        heatmaps = self.compute_gradcam(g_tensor, orig_w, orig_h, target_class=1)

        # 5. Patch Inspection on Canonical Layout Fields (Skipped for unknown templates)
        if is_known and template_id in CANONICAL_TEMPLATE_LAYOUTS:
            patch_findings = self.run_patch_inspection(pil_image, template_id)
            patch_probs = [p["patch_prob_fake"] for p in patch_findings]
            p_patch_fake = float(np.mean(patch_probs)) if patch_probs else None
        else:
            patch_findings = []
            p_patch_fake = None

        # 6. Forensic Consistency Features
        forensics = self.compute_forensics(pil_image)

        # 7. OCR Field Inspection (Skipped for unknown templates; explicit state tracking)
        if is_known and template_id in CANONICAL_TEMPLATE_LAYOUTS:
            ocr_findings = self.extract_ocr_fields(pil_image, template_id)
            total_fields = len(ocr_findings)
            failed_fields = sum(1 for f in ocr_findings if f.get("ocr_failed"))
            succeeded_fields = total_fields - failed_fields
            detected_confs = [
                f["confidence"] for f in ocr_findings
                if f.get("text_detected") and f.get("confidence") is not None
            ]
            ocr_text_detected = bool(detected_confs)
            format_anomalies = sum(1 for f in ocr_findings if f.get("text_detected") and f.get("is_anomaly"))

            if self.ocr_reader is None or (total_fields > 0 and failed_fields == total_fields):
                ocr_status = "SERVICE_UNAVAILABLE_OR_FAILED"
                ocr_available = False
                mean_ocr_conf = None
                format_anomaly_arg = None
            elif failed_fields > 0 and succeeded_fields > 0:
                ocr_status = "PARTIAL_FAILURE"
                ocr_available = False
                mean_ocr_conf = float(np.mean(detected_confs)) if detected_confs else None
                format_anomaly_arg = 1 if format_anomalies > 0 else None
            elif not ocr_text_detected:
                ocr_status = "NO_TEXT_DETECTED"
                ocr_available = True
                mean_ocr_conf = None
                format_anomaly_arg = None
            else:
                ocr_status = "DETECTED"
                ocr_available = True
                mean_ocr_conf = float(np.mean(detected_confs))
                format_anomaly_arg = 1 if format_anomalies > 0 else 0
        else:
            ocr_findings = []
            ocr_status = "SKIPPED_UNSUPPORTED_TEMPLATE"
            ocr_available = False
            ocr_text_detected = False
            mean_ocr_conf = None
            format_anomalies = 0
            format_anomaly_arg = None

        # 8. Multi-Modal Evidence Fusion & Calibration
        raw_prob, calib_prob = self.fuse_evidence(
            p_global=p_global_fake,
            p_patch=p_patch_fake,
            forensics=forensics,
            ocr_conf=mean_ocr_conf,
            format_anomaly=format_anomaly_arg
        )

        # 9. Operational Threshold & Risk Verdict
        if operational_mode == "strict":
            threshold = self.thresholds.get("strict", 0.8000)
            policy_desc = "Strict Anti-Fraud (Low False Alarm Policy)"
        elif operational_mode == "conservative":
            threshold = self.thresholds.get("conservative", 0.5000)
            policy_desc = "Conservative KYC (High Recall Policy)"
        else:
            threshold = self.thresholds.get("balanced", 0.7200)
            policy_desc = "Balanced Risk Policy (Youden's J Optimal)"

        is_forgery = calib_prob >= threshold

        # Risk band categorization with explicit handling of unknown templates and unverified text
        if not is_known or template_id == "UNKNOWN":
            verdict = "TEMPLATE UNSUPPORTED / MANUAL REVIEW REQUIRED"
            risk_level = "MEDIUM RISK"
        else:
            if is_forgery:
                verdict = "POTENTIALLY FORGED / SUSPICIOUS"
                risk_level = "HIGH RISK"
            elif ocr_status in ("SERVICE_UNAVAILABLE_OR_FAILED", "PARTIAL_FAILURE", "NO_TEXT_DETECTED"):
                # OCR service failed, partially failed, or detected no text for a supported document
                verdict = "INCONCLUSIVE / REVIEW REQUIRED (UNVERIFIED TEXT)"
                risk_level = "MEDIUM RISK"
            elif calib_prob >= max(threshold - 0.15, 0.0):
                verdict = "INCONCLUSIVE / REVIEW REQUIRED"
                risk_level = "MEDIUM RISK"
            else:
                verdict = "VERIFIED GENUINE / AUTHENTIC"
                risk_level = "LOW RISK"

        # Proportional risk score: avoids clamping all high-risk documents to flat 100.0%
        if calib_prob >= 0.999:
            norm_raw = (raw_prob - 0.707) / max(0.999 - 0.707, 1e-4)
            norm_raw = min(max(norm_raw, 0.0), 1.0)
            computed_risk = 72.0 + norm_raw * 27.5
            if raw_prob >= 0.999:
                computed_risk = 100.0
        elif calib_prob <= 0.001:
            norm_raw = raw_prob / 0.1948
            computed_risk = min(max(norm_raw, 0.0), 1.0) * 5.0
        else:
            computed_risk = calib_prob * 100.0

        risk_score_display = round(computed_risk, 1)

        return {
            "verdict": verdict,
            "risk_level": risk_level,
            "risk_score": risk_score_display,
            "raw_forgery_probability": raw_prob,
            "calibrated_forgery_probability": calib_prob,
            "threshold_applied": threshold,
            "operational_policy": policy_desc,
            "template_id": template_id,
            "template_confidence": tpl_conf,
            "template_method": tpl_method,
            "is_known_template": is_known,
            "template_supported": is_known,
            "document_display_name": get_template_display_name(template_id),
            "evidence": {
                "p_global_fake": round(p_global_fake, 4),
                "p_patch_fake": round(p_patch_fake, 4) if p_patch_fake is not None else None,
                "forensic_cues": forensics,
                "ocr_confidence": round(mean_ocr_conf, 4) if mean_ocr_conf is not None else None,
                "ocr_available": ocr_available,
                "ocr_text_detected": ocr_text_detected,
                "ocr_status": ocr_status,
                "format_anomalies_detected": format_anomalies
            },
            "patch_findings": patch_findings,
            "ocr_findings": ocr_findings,
            "heatmaps": heatmaps,
            "pil_image": pil_image,
            "device": str(self.device)
        }

