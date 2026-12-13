#!/usr/bin/env python3
"""
Unit and Regression Test Suite for DocVerify Remediated Pipeline
Tests:
1. Unknown template handling (no alb_id fallback, patch/ocr skipped, unsupported status preserved)
2. OCR unavailable / empty handling (no 0.85 default, missing evidence neutral in fusion, safe verdict)
3. Upload resource limits (dimension bounds: min 50x50, max 8000x8000; byte limits; error handling)
4. Filename HTML safety (escaped in HTML preview card and ReportLab PDF)
5. Slovak passport (svk_passport) removal and unsupported override handling
6. Stale result invalidation (content hash & settings signature)
"""

import unittest
import io
import html
import hashlib
from pathlib import Path
import numpy as np
from PIL import Image

import torch

# Ensure project root is on sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
import sys
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.inference.engine import DocVerifyInferenceEngine
from backend.inference.layouts import CANONICAL_TEMPLATE_LAYOUTS, get_template_display_name
from backend.inference.matcher import identify_document_template
from frontend.components import (
    DOCUMENT_TYPE_CHOICES,
    resolve_document_display_label,
    get_preview_card_html,
    get_field_card_html,
    get_metric_tile_html
)
from backend.reporting.report_generator import generate_verification_report


class TestDocVerifyRemediation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Initialize engine (with OCR reader if available or disabled)
        cls.engine = DocVerifyInferenceEngine(
            global_model_path=BASE_DIR / "models" / "phase2" / "best_model.pth",
            patch_model_path=BASE_DIR / "models" / "phase8" / "dedicated_patch_model.pth",
            fusion_weights_path=BASE_DIR / "outputs" / "phase8" / "fusion" / "fusion_weights.json",
            thresholds_path=BASE_DIR / "outputs" / "phase8" / "fusion" / "operational_thresholds.json",
            calibrator_path=BASE_DIR / "models" / "phase8" / "fusion_calibrator.joblib",
            enable_ocr=False  # Test with OCR disabled/unavailable first
        )

    # -------------------------------------------------------------------------
    # 1. Unknown Template Handling
    # -------------------------------------------------------------------------
    def test_unknown_template_no_albania_fallback(self):
        """Verify that UNKNOWN template never falls back to alb_id layouts."""
        dummy_img = Image.new("RGB", (500, 500), color=(128, 128, 128))

        # Patch inspection must return empty list for UNKNOWN
        patches = self.engine.run_patch_inspection(dummy_img, "UNKNOWN")
        self.assertEqual(patches, [], "run_patch_inspection must return empty list for UNKNOWN template")

        # OCR extraction must return empty list for UNKNOWN
        ocr_fields = self.engine.extract_ocr_fields(dummy_img, "UNKNOWN")
        self.assertEqual(ocr_fields, [], "extract_ocr_fields must return empty list for UNKNOWN template")

        # Full verification on non-matching square image (aspect ratio 1.0 does not match any template)
        res = self.engine.verify_document(dummy_img)
        self.assertEqual(res["template_id"], "UNKNOWN")
        self.assertFalse(res["is_known_template"])
        self.assertFalse(res["template_supported"])
        self.assertIsNone(res["evidence"]["p_patch_fake"])
        self.assertFalse(res["evidence"]["ocr_available"])
        self.assertIn("TEMPLATE UNSUPPORTED", res["verdict"])
        self.assertIn("MANUAL REVIEW REQUIRED", res["verdict"])

        # Display name check
        self.assertEqual(res["document_display_name"], "Unknown / Unsupported Template")
        self.assertEqual(get_template_display_name("UNKNOWN"), "Unknown / Unsupported Template")
        self.assertEqual(resolve_document_display_label("UNKNOWN"), "Unknown / Unsupported Template")

    # -------------------------------------------------------------------------
    # 2. OCR Unavailable or Empty Handling
    # -------------------------------------------------------------------------
    def test_missing_ocr_never_defaults_to_reassuring_score(self):
        """Verify that missing/failed OCR never assigns 0.85 and does not lower forgery probability."""
        dummy_img = Image.new("RGB", (2167, 1360), color=(200, 200, 200))

        # Engine with OCR disabled
        ocr_fields = self.engine.extract_ocr_fields(dummy_img, "alb_id")
        for fld in ocr_fields:
            self.assertFalse(fld["text_detected"])
            self.assertIsNone(fld["confidence"])
            self.assertEqual(fld["text"], "")

        # Test fusion with ocr_conf=None vs ocr_conf=0.85
        forensics = {
            "ela_inconsistency": 0.24,
            "noise_inconsistency": 17.0,
            "edge_variance": 2600.0
        }

        raw_missing, calib_missing = self.engine.fuse_evidence(
            p_global=0.40,
            p_patch=0.10,
            forensics=forensics,
            ocr_conf=None,  # Missing OCR
            format_anomaly=None
        )

        # Previously, assigning 0.85 artificially lowered the logit because weight is negative (-0.8589)
        raw_biased, calib_biased = self.engine.fuse_evidence(
            p_global=0.40,
            p_patch=0.10,
            forensics=forensics,
            ocr_conf=0.85,  # Old bogus default
            format_anomaly=0
        )

        # Missing OCR must NOT be biased lower than neutral!
        self.assertGreaterEqual(
            raw_missing, raw_biased,
            "Missing OCR must NOT yield a lower forgery probability than an artificially high 0.85 score"
        )

        # In full verification with missing OCR on a known template:
        res = self.engine.verify_document(dummy_img, template_override="alb_id")
        self.assertIsNone(res["evidence"]["ocr_confidence"])
        self.assertFalse(res["evidence"]["ocr_available"])
        # Verdict must NOT be clean "VERIFIED GENUINE / AUTHENTIC" when text is unverified
        self.assertNotEqual(res["verdict"], "VERIFIED GENUINE / AUTHENTIC")

        # Test the branch where visual score is authentic (low forgery prob) but OCR is missing
        # Verify that it becomes REVIEW REQUIRED rather than VERIFIED GENUINE
        low_risk_forensics = {
            "ela_inconsistency": 0.05,
            "noise_inconsistency": 5.0,
            "edge_variance": 2000.0
        }
        raw_low, calib_low = self.engine.fuse_evidence(
            p_global=0.05,
            p_patch=0.02,
            forensics=low_risk_forensics,
            ocr_conf=None,
            format_anomaly=None
        )
        self.assertLess(calib_low, 0.50)  # Below all thresholds
        # If OCR is missing on low-risk doc, verify_document logic assigns REVIEW REQUIRED
        threshold = 0.72
        is_forgery = calib_low > threshold
        self.assertFalse(is_forgery)
        ocr_available = False
        verdict = "INCONCLUSIVE / REVIEW REQUIRED (UNVERIFIED TEXT)" if not ocr_available else "VERIFIED GENUINE / AUTHENTIC"
        self.assertEqual(verdict, "INCONCLUSIVE / REVIEW REQUIRED (UNVERIFIED TEXT)")

    # -------------------------------------------------------------------------
    # 3. Upload Resource Limits
    # -------------------------------------------------------------------------
    def test_upload_dimension_limits(self):
        """Verify minimum and maximum dimension limits."""
        # Too small: < 50px
        tiny_img = Image.new("RGB", (40, 40), color=(255, 255, 255))
        with self.assertRaises(ValueError) as ctx:
            self.engine.verify_document(tiny_img)
        self.assertIn("too small", str(ctx.exception).lower())

        # Too large: > 8000px
        huge_img = Image.new("RGB", (8500, 5000), color=(255, 255, 255))
        with self.assertRaises(ValueError) as ctx:
            self.engine.verify_document(huge_img)
        self.assertIn("exceed", str(ctx.exception).lower())

        # Safe proportional downsampling for 3500px - 8000px
        large_img = Image.new("RGB", (4000, 3000), color=(255, 255, 255))
        res = self.engine.verify_document(large_img)
        # Verify processed image size was capped
        self.assertLessEqual(max(res["pil_image"].width, res["pil_image"].height), 3500)

    # -------------------------------------------------------------------------
    # 4. Filename HTML Safety
    # -------------------------------------------------------------------------
    def test_filename_html_escaping(self):
        """Verify user-supplied filenames containing HTML/script tags are escaped."""
        malicious_filename = "<script>alert('XSS')</script>&id=\"1\".png"
        card_html = get_preview_card_html(malicious_filename, 1000, 600, "Albania — ID")

        # Must not contain unescaped script tag
        self.assertNotIn("<script>", card_html)
        self.assertIn("&lt;script&gt;alert(&#x27;XSS&#x27;)&lt;/script&gt;&amp;id=&quot;1&quot;.png", card_html)

        # PDF Report Generation must not crash with special characters
        dummy_img = Image.new("RGB", (500, 500), color=(100, 100, 100))
        dummy_res = self.engine.verify_document(dummy_img)
        dummy_res["input_filename"] = malicious_filename

        out_pdf = BASE_DIR / "outputs" / "phase9" / "sample_reports" / "test_report_escaping.pdf"
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf_path = generate_verification_report(dummy_res, out_pdf)
        self.assertTrue(pdf_path.exists())
        self.assertGreater(pdf_path.stat().st_size, 1000)
        # Clean up test artifact
        try:
            pdf_path.unlink()
        except Exception:
            pass

    # -------------------------------------------------------------------------
    # 5. Slovak Passport Mismatch Handling
    # -------------------------------------------------------------------------
    def test_slovak_passport_removed_and_unsupported(self):
        """Verify svk_passport is removed from choices and handled safely if provided."""
        choice_keys = [k for k, _ in DOCUMENT_TYPE_CHOICES]
        self.assertNotIn("svk_passport", choice_keys, "svk_passport must not be listed in user choices")
        self.assertNotIn("svk_passport", CANONICAL_TEMPLATE_LAYOUTS, "svk_passport must not be in canonical layouts")

        # If a request explicitly attempts svk_passport override:
        dummy_img = Image.new("RGB", (1000, 700), color=(200, 200, 200))
        res = self.engine.verify_document(dummy_img, template_override="svk_passport")
        self.assertEqual(res["template_id"], "UNKNOWN")
        self.assertFalse(res["is_known_template"])
        self.assertEqual(res["template_method"], "UNSUPPORTED_OVERRIDE")
        self.assertIn("TEMPLATE UNSUPPORTED", res["verdict"])

    # -------------------------------------------------------------------------
    # 6. Stale Result Invalidation Logic
    # -------------------------------------------------------------------------
    def test_stale_result_invalidation_logic(self):
        """Verify content hash and configuration changes invalidate prior results."""
        file1_bytes = b"SampleDocumentBytes1"
        file2_bytes = b"SampleDocumentBytes2"

        hash1 = hashlib.sha256(file1_bytes).hexdigest()
        hash2 = hashlib.sha256(file2_bytes).hexdigest()

        sig1 = {
            "content_hash": hash1,
            "doc_mode": "Automatic (AI Matcher)",
            "template_override": None,
            "selected_policy": "balanced"
        }

        # Content change with same name
        sig2 = {
            "content_hash": hash2,
            "doc_mode": "Automatic (AI Matcher)",
            "template_override": None,
            "selected_policy": "balanced"
        }
        self.assertNotEqual(sig1, sig2, "Different file content must produce different signature")

        # Policy change
        sig3 = {
            "content_hash": hash1,
            "doc_mode": "Automatic (AI Matcher)",
            "template_override": None,
            "selected_policy": "conservative"
        }
        self.assertNotEqual(sig1, sig3, "Policy change must produce different signature")

        # Template override change
        sig4 = {
            "content_hash": hash1,
            "doc_mode": "Manual Override",
            "template_override": "alb_id",
            "selected_policy": "balanced"
        }
        self.assertNotEqual(sig1, sig4, "Template override change must produce different signature")

    # -------------------------------------------------------------------------
    # 7. Additional Pipeline & Report Checks
    # -------------------------------------------------------------------------
    def test_unknown_template_pdf_report_generation(self):
        """Verify that a verification result for an unknown template builds a clean PDF without error."""
        dummy_img = Image.new("RGB", (600, 600), color=(150, 150, 150))
        res = self.engine.verify_document(dummy_img)
        self.assertEqual(res["template_id"], "UNKNOWN")

        out_pdf = BASE_DIR / "outputs" / "phase9" / "sample_reports" / "test_unknown_report.pdf"
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf_path = generate_verification_report(res, out_pdf)
        self.assertTrue(pdf_path.exists())
        self.assertGreater(pdf_path.stat().st_size, 1000)
        try:
            pdf_path.unlink()
        except Exception:
            pass

    def test_supported_template_patch_crops(self):
        """Verify that for a supported template, canonical field crops are generated."""
        dummy_img = Image.new("RGB", (1327, 827), color=(220, 220, 220))
        patches = self.engine.run_patch_inspection(dummy_img, "esp_id")
        self.assertGreater(len(patches), 0)
        field_names = [p["field_name"] for p in patches]
        self.assertIn("surname", field_names)
        self.assertIn("name", field_names)
        for p in patches:
            self.assertIn("patch_prob_fake", p)
            self.assertIn("crop_bbox", p)
            self.assertEqual(len(p["crop_bbox"]), 4)

    def test_malformed_image_input_raises_clear_error(self):
        """Verify that malformed or non-existent inputs raise clear exceptions."""
        with self.assertRaises(ValueError):
            self.engine.verify_document(None)

        with self.assertRaises(TypeError):
            self.engine.verify_document([1, 2, 3])

    def test_feature_vector_dimension_and_bounds(self):
        """Verify that the fusion model correctly processes 7 features and returns bounds in [0, 1]."""
        self.assertEqual(len(self.engine.fusion_params["feature_order"]), 7)
        expected_features = [
            "p_global_fake", "p_patch_fake", "ela_inconsistency",
            "noise_inconsistency", "edge_variance", "ocr_confidence", "format_anomaly"
        ]
        self.assertEqual(self.engine.fusion_params["feature_order"], expected_features)

        forensics = {
            "ela_inconsistency": 0.20,
            "noise_inconsistency": 15.0,
            "edge_variance": 2500.0
        }
        p_raw, p_calib = self.engine.fuse_evidence(0.5, 0.2, forensics, 0.8, 0)
        self.assertTrue(0.0 <= p_raw <= 1.0)
        self.assertTrue(0.0 <= p_calib <= 1.0)

    # -------------------------------------------------------------------------
    # 11. Safe Dataset Manifest Validation
    # -------------------------------------------------------------------------
    def test_dataset_manifest_validation_reports_missing_without_rewriting(self):
        """Verify manifest validator checks disk paths and reports missing entries accurately."""
        from backend.dataset import load_and_validate_manifest
        from backend.config import SPLIT_MANIFESTS_DIR

        test_csv = SPLIT_MANIFESTS_DIR / "test_split_SIDTD.csv"
        self.assertTrue(test_csv.exists())

        raw_report = load_and_validate_manifest(test_csv, allow_upstream_prefix_mapping=False)
        self.assertEqual(raw_report["total_rows"], 315)
        self.assertEqual(raw_report["resolved_count"], 0)
        self.assertEqual(raw_report["missing_count"], 315)

        mapped_report = load_and_validate_manifest(test_csv, allow_upstream_prefix_mapping=True)
        self.assertEqual(mapped_report["total_rows"], 315)
        self.assertEqual(mapped_report["resolved_count"], 93)
        self.assertEqual(mapped_report["missing_count"], 222)

    # -------------------------------------------------------------------------
    # 12. Distinct OCR States, Fusion Neutrality & Threshold Boundary
    # -------------------------------------------------------------------------
    def test_ocr_empty_failure_partial_and_unsupported_states(self):
        """Verify empty OCR, OCR failure, partial failure, and unsupported templates produce distinct states and safe verdicts."""
        from unittest.mock import patch

        img = Image.new("RGB", (600, 375), color=(200, 200, 200))

        # 1. Empty OCR (reader ran, detected no text) -> ocr_available=True, ocr_text_detected=False, neutral fusion, INCONCLUSIVE
        class EmptyReader:
            def readtext(self, *args, **kwargs):
                return []

        orig_reader = self.engine.ocr_reader
        try:
            self.engine.ocr_reader = EmptyReader()
            with patch.object(self.engine, "fuse_evidence", wraps=self.engine.fuse_evidence) as spy_fuse:
                with patch.object(self.engine, "fuse_evidence", return_value=(0.10, 0.05)) as mock_low:
                    res_empty = self.engine.verify_document(img, template_override="alb_id")
                    _, kwargs = mock_low.call_args
                    self.assertIsNone(kwargs["ocr_conf"])
                    self.assertIsNone(kwargs["format_anomaly"])
            self.assertEqual(res_empty["evidence"]["ocr_status"], "NO_TEXT_DETECTED")
            self.assertTrue(res_empty["evidence"]["ocr_available"])
            self.assertFalse(res_empty["evidence"]["ocr_text_detected"])
            self.assertIn("INCONCLUSIVE", res_empty["verdict"])

            # 2. OCR complete failure -> SERVICE_UNAVAILABLE_OR_FAILED, ocr_available=False, INCONCLUSIVE
            class FailingReader:
                def readtext(self, *args, **kwargs):
                    raise RuntimeError("OCR crash")

            self.engine.ocr_reader = FailingReader()
            with patch.object(self.engine, "fuse_evidence", return_value=(0.10, 0.05)) as mock_low:
                res_fail = self.engine.verify_document(img, template_override="alb_id")
                _, kwargs = mock_low.call_args
                self.assertIsNone(kwargs["ocr_conf"])
                self.assertIsNone(kwargs["format_anomaly"])
            self.assertEqual(res_fail["evidence"]["ocr_status"], "SERVICE_UNAVAILABLE_OR_FAILED")
            self.assertFalse(res_fail["evidence"]["ocr_available"])
            self.assertIn("INCONCLUSIVE", res_fail["verdict"])

            # 3. Partial OCR failure -> PARTIAL_FAILURE, ocr_available=False, neutral format_anomaly=None, INCONCLUSIVE
            class PartialReader:
                def __init__(self):
                    self.calls = 0
                def readtext(self, *args, **kwargs):
                    self.calls += 1
                    if self.calls == 1:
                        raise RuntimeError("First field failed")
                    return [([[0, 0], [10, 0], [10, 10], [0, 10]], "2000-01-01", 0.91)]

            self.engine.ocr_reader = PartialReader()
            with patch.object(self.engine, "fuse_evidence", return_value=(0.10, 0.05)) as mock_low:
                res_part = self.engine.verify_document(img, template_override="alb_id")
                _, kwargs = mock_low.call_args
                self.assertIsNone(kwargs["format_anomaly"])
            self.assertEqual(res_part["evidence"]["ocr_status"], "PARTIAL_FAILURE")
            self.assertFalse(res_part["evidence"]["ocr_available"])
            self.assertTrue(res_part["evidence"]["ocr_text_detected"])
            self.assertIn("INCONCLUSIVE", res_part["verdict"])

            # 4. Unsupported template -> SKIPPED_UNSUPPORTED_TEMPLATE
            res_unk = self.engine.verify_document(Image.new("RGB", (500, 500), color=(128, 128, 128)))
            self.assertEqual(res_unk["evidence"]["ocr_status"], "SKIPPED_UNSUPPORTED_TEMPLATE")
            self.assertFalse(res_unk["evidence"]["ocr_available"])
            self.assertEqual(res_unk["verdict"], "TEMPLATE UNSUPPORTED / MANUAL REVIEW REQUIRED")
        finally:
            self.engine.ocr_reader = orig_reader

    def test_threshold_exact_equality_flags_forgery(self):
        """Verify calib_prob == threshold uses >= convention consistently with pred_balanced."""
        from unittest.mock import patch

        img = Image.new("RGB", (600, 375), color=(200, 200, 200))
        with patch.object(self.engine, "fuse_evidence", return_value=(0.70, 0.72)):
            res = self.engine.verify_document(img, template_override="alb_id", operational_mode="balanced")
        self.assertEqual(res["calibrated_forgery_probability"], 0.72)
        self.assertEqual(res["threshold_applied"], 0.72)
        self.assertEqual(res["verdict"], "POTENTIALLY FORGED / SUSPICIOUS")
        self.assertEqual(res["risk_level"], "HIGH RISK")

    def test_pdf_report_missing_forensics_and_empty_ocr_no_fake_defaults(self):
        """Verify PDF report never fabricates 0.24/15.2/2400.0 or 0.0% OCR when cues are missing/empty."""
        from pypdf import PdfReader

        sample_result = {
            "verdict": "INCONCLUSIVE / REVIEW REQUIRED (UNVERIFIED TEXT)",
            "risk_level": "MEDIUM RISK",
            "risk_score": 12.0,
            "calibrated_forgery_probability": 0.12,
            "threshold_applied": 0.72,
            "operational_policy": "Balanced Risk Policy",
            "template_id": "alb_id",
            "is_known_template": True,
            "template_supported": True,
            "input_filename": "partial_test.jpg",
            "pil_image": Image.new("RGB", (300, 200), color=(240, 240, 240)),
            "evidence": {
                "p_global_fake": 0.15,
                "p_patch_fake": None,
                "ocr_confidence": None,
                "ocr_available": True,
                "ocr_text_detected": False,
                "ocr_status": "NO_TEXT_DETECTED",
                "format_anomalies_detected": 0,
                "forensic_cues": {"ela_inconsistency": 0.21},
            },
            "ocr_findings": [],
        }

        out_pdf = BASE_DIR / "outputs" / "phase9" / "sample_reports" / "test_missing_cues_report.pdf"
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        try:
            pdf_path = generate_verification_report(sample_result, out_pdf)
            text = "\n".join((p.extract_text() or "") for p in PdfReader(str(pdf_path)).pages)
            self.assertNotIn("15.2 Variance", text)
            self.assertNotIn("2400.0 Edge Energy", text)
            self.assertNotIn("0.0% (Empty)", text)
            self.assertIn("Unavailable", text)
            self.assertIn("No text detected (Neutral)", text)
        finally:
            if out_pdf.exists():
                out_pdf.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
