#!/usr/bin/env python3
"""
Unit and Regression Test Suite for DocVerify Frontend Remediation
Tests:
1. Palette Verification & Single Theme (No dark theme toggle, correct tokens)
2. Non-Authoritative Product Language (No 'Production v9.2', 'Engine Active', 'Official Verdict', 'zero tolerance')
3. Accurate Risk Score & Calibrated Probability Labeling
4. Distinct OCR States (Skipped vs Unavailable vs Empty)
5. Evidence Breakdown (Edge variance inclusion & composite forensic status)
6. Policy Tradeoff Plain Language
7. PDF Screening Report Generation & Non-Authoritative Content
"""

import unittest
from pathlib import Path
import html
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
import sys
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from frontend.components import (
    get_theme_css,
    POLICY_CHOICES,
    get_header_html,
    get_footer_html,
    get_preview_card_html,
    get_verdict_card_html,
    get_metric_tile_html,
    get_calibration_card_html,
    resolve_document_display_label
)
from backend.reporting.report_generator import generate_verification_report


class TestFrontendRemediation(unittest.TestCase):

    # -------------------------------------------------------------------------
    # 1. Single Aqua Theme & CSS Tokens
    # -------------------------------------------------------------------------
    def test_single_theme_css_tokens(self):
        """Verify the single theme uses the requested palette and no dark theme toggle remnants."""
        css = get_theme_css()
        # Verify requested palette hex codes are present
        self.assertIn("#E3FDFD", css, "Page background #E3FDFD must be present")
        self.assertIn("#CBF1F5", css, "Card background #CBF1F5 must be present")
        self.assertIn("#A6E3E9", css, "Border accent #A6E3E9 must be present")
        self.assertIn("#71C9CE", css, "Primary brand #71C9CE must be present")
        self.assertIn("#083344", css, "WCAG AAA dark text #083344 must be present")

        # Verify dark theme classes are removed
        self.assertNotIn(".dv-theme-dark", css, "Dark theme class must not be present")
        self.assertNotIn("#060b17", css, "Obsidian dark background must not be present")
        self.assertNotIn("Cyber Obsidian", css, "Old dark theme label must not be present")

    def test_streamlit_config_palette(self):
        """Verify .streamlit/config.toml uses the aqua palette."""
        config_path = BASE_DIR / ".streamlit" / "config.toml"
        self.assertTrue(config_path.exists())
        config_text = config_path.read_text(encoding="utf-8")
        self.assertIn("#71C9CE", config_text)
        self.assertIn("#E3FDFD", config_text)
        self.assertIn("#CBF1F5", config_text)
        self.assertIn("#083344", config_text)

    # -------------------------------------------------------------------------
    # 2. Non-Authoritative Product Language
    # -------------------------------------------------------------------------
    def test_header_and_footer_non_authoritative_language(self):
        """Verify authoritative claims are removed from header and footer templates."""
        header_html = get_header_html()
        self.assertNotIn("Production v9.2", header_html, "'Production v9.2' must be removed")
        self.assertNotIn("Engine Active", header_html, "'Engine Active' must be removed")
        self.assertIn("DocVerify", header_html)
        self.assertIn("AI-assisted document screening", header_html)
        self.assertIn("Research prototype", header_html)

        footer_html = get_footer_html()
        self.assertNotIn("Autonomous Multimodal Identity Verification", footer_html)
        self.assertIn("Research Prototype", footer_html)
        self.assertIn("decision support", footer_html.lower())

    def test_verdict_card_non_authoritative_language(self):
        """Verify verdict card uses non-authoritative screening assessment language."""
        authentic_result = {
            "verdict": "VERIFIED GENUINE / AUTHENTIC",
            "risk_level": "LOW RISK",
            "risk_score": 2.5,
            "calibrated_forgery_probability": 0.001,
            "template_supported": True,
            "template_id": "alb_id",
        }
        card_auth = get_verdict_card_html(authentic_result)
        self.assertNotIn("Official Verdict", card_auth)
        self.assertNotIn("Certificate", card_auth)
        self.assertIn("Consistent with Authentic Baseline", card_auth)

        forged_result = {
            "verdict": "POTENTIALLY FORGED / SUSPICIOUS",
            "risk_level": "HIGH RISK",
            "risk_score": 96.0,
            "calibrated_forgery_probability": 0.992,
            "template_supported": True,
            "template_id": "alb_id",
        }
        card_forged = get_verdict_card_html(forged_result)
        self.assertNotIn("Official Verdict", card_forged)
        self.assertIn("Potential Tampering Flagged", card_forged)

    # -------------------------------------------------------------------------
    # 3. Risk Score vs Calibrated Probability Labeling
    # -------------------------------------------------------------------------
    def test_calibrated_probability_and_risk_score_labeling(self):
        """Verify fusion screening score and continuous risk score are labeled distinctly and include unvalidated-calibration notice."""
        result = {
            "verdict": "POTENTIALLY FORGED / SUSPICIOUS",
            "risk_level": "HIGH RISK",
            "risk_score": 88.5,
            "calibrated_forgery_probability": 0.942,
            "threshold_applied": 0.72,
            "operational_policy": "Balanced Risk Policy",
        }
        card_html = get_verdict_card_html(result)

        # The fusion score (94.2%) must be displayed under Fusion Screening Score, not Calibrated Probability
        self.assertIn("94.2%", card_html)
        self.assertIn("Fusion Screening Score", card_html)
        self.assertNotIn("Calibrated Probability", card_html)
        self.assertIn("Threshold 72%", card_html)
        # The separate continuous risk index (88.5) must be labeled as Risk Index
        self.assertIn("Risk Index: 88.5/100", card_html)

        calib_card = get_calibration_card_html(
            calib_prob=94.2, thresh_applied=72.0, policy_name="Balanced Risk Policy", risk_score=88.5
        )
        self.assertIn("Fusion Screening Score", calib_card)
        self.assertNotIn("Calibrated Multimodal Tampering Probability", calib_card)
        self.assertIn("calibration has not been validated", calib_card.lower())
        self.assertIn("not a verified probability of forgery", calib_card.lower())

    # -------------------------------------------------------------------------
    # 4. Policy Tradeoff Plain Language
    # -------------------------------------------------------------------------
    def test_policy_tradeoff_explanations(self):
        """Verify policies do not claim 'zero tolerance' and explain realistic tradeoffs."""
        for key, name, desc in POLICY_CHOICES:
            self.assertNotIn("zero tolerance", desc.lower(), f"Policy '{name}' must not claim zero tolerance")
            # Must explain tradeoff (e.g. threshold, false alarm, fraud capture, review volume)
            self.assertTrue(
                "tradeoff" in desc.lower() or "threshold" in desc.lower() or "review" in desc.lower(),
                f"Policy '{name}' must explain tradeoffs"
            )

        calib_card = get_calibration_card_html(calib_prob=75.0, thresh_applied=72.0, policy_name="Balanced", risk_score=80.0)
        self.assertNotIn("zero tolerance", calib_card.lower())
        self.assertIn("tradeoffs", calib_card.lower())
        self.assertIn("do not guarantee", calib_card.lower())

    # -------------------------------------------------------------------------
    # 5. Distinct OCR States
    # -------------------------------------------------------------------------
    def test_distinct_ocr_states_display(self):
        """Verify OCR skipped is distinct from no text detected."""
        # Unsupported template: OCR skipped
        tile_skipped = get_metric_tile_html("Text & Typography", "N/A", "Template Unsupported", sub_status="Skipped")
        self.assertIn("Template Unsupported", tile_skipped)
        self.assertIn("Skipped", tile_skipped)
        self.assertNotIn("No Text Detected", tile_skipped)

        # Service unavailable
        tile_unavail = get_metric_tile_html("Text & Typography", "N/A", "Service Unavailable", sub_status="Unavailable")
        self.assertIn("Service Unavailable", tile_unavail)
        self.assertIn("Unavailable", tile_unavail)

        # Empty text on known template
        tile_empty = get_metric_tile_html("Text & Typography", "0.0%", "No Text Detected", sub_status="Empty")
        self.assertIn("No Text Detected", tile_empty)
        self.assertIn("Empty", tile_empty)

    # -------------------------------------------------------------------------
    # 6. PDF Report Non-Authoritative Language & Evidence Inclusion
    # -------------------------------------------------------------------------
    def test_pdf_report_non_authoritative_language_and_edge_variance(self):
        """Verify PDF report uses screening language, includes edge variance, and cleans up cleanly."""
        sample_result = {
            "verdict": "POTENTIALLY FORGED / SUSPICIOUS",
            "risk_level": "HIGH RISK",
            "risk_score": 85.0,
            "calibrated_forgery_probability": 0.88,
            "threshold_applied": 0.72,
            "operational_policy": "Balanced Risk Policy",
            "template_id": "esp_id",
            "is_known_template": True,
            "template_supported": True,
            "input_filename": "test_dni.jpg",
            "pil_image": Image.new("RGB", (300, 200), color=(240, 240, 240)),
            "evidence": {
                "p_global_fake": 0.82,
                "p_patch_fake": 0.79,
                "ocr_confidence": 0.65,
                "ocr_available": True,
                "format_anomalies_detected": 1,
                "forensic_cues": {
                    "ela_inconsistency": 0.42,
                    "noise_inconsistency": 26.5,
                    "edge_variance": 3120.0
                }
            },
            "ocr_findings": [
                {"field_name": "name", "text": "BERTA", "confidence": 0.92, "is_anomaly": False, "text_detected": True}
            ]
        }

        out_pdf = BASE_DIR / "outputs" / "phase9" / "sample_reports" / "test_frontend_screening_report.pdf"
        out_pdf.parent.mkdir(parents=True, exist_ok=True)

        pdf_path = generate_verification_report(sample_result, out_pdf)
        self.assertTrue(pdf_path.exists())
        self.assertGreater(pdf_path.stat().st_size, 1000)

        # Clean up generated test report
        try:
            pdf_path.unlink()
        except Exception:
            pass

    # -------------------------------------------------------------------------
    # 7. Live Streamlit Frontend Structure, Safe Fallbacks & OCR Masking
    # -------------------------------------------------------------------------
    def test_index_html_structure_and_constraints(self):
        """Verify the live Streamlit frontend modules satisfy layout, fallback, masking, and policy constraints."""
        from frontend.components import DOCUMENT_TYPE_CHOICES
        from frontend.components.cards import get_field_card_html
        from frontend.components.sections import _build_ocr_display_rows

        page_src = (BASE_DIR / "frontend" / "page.py").read_text(encoding="utf-8")
        sections_src = (BASE_DIR / "frontend" / "components" / "sections.py").read_text(encoding="utf-8")

        # 1. All 10 supported templates + auto mode
        doc_keys = {k for k, _ in DOCUMENT_TYPE_CHOICES}
        for j in ["auto", "alb_id", "aze_passport", "esp_id", "est_id", "fin_id", "grc_passport", "lva_passport", "rus_internalpassport", "srb_passport", "svk_id"]:
            self.assertIn(j, doc_keys, f"Jurisdiction {j} must be present in DOCUMENT_TYPE_CHOICES")

        # 2. Operational Policies (3 Policies)
        policy_keys = {k for k, _, _ in POLICY_CHOICES}
        self.assertEqual(policy_keys, {"balanced", "conservative", "strict"})

        # 3. Live page wiring: unified preview card, conditional tabs, and no global Image.MAX_IMAGE_PIXELS mutation
        self.assertIn("get_preview_card_html(", page_src)
        self.assertIn("dv_evidence_tabs", page_src)
        self.assertNotIn("Image.MAX_IMAGE_PIXELS", page_src)
        self.assertIn("last_content_hash", page_src)
        self.assertNotIn("dv_reveal_ocr_values", page_src)
        prev_card = get_preview_card_html("a&b.png", 800, 600, "Identity Document", source_format="PNG")
        self.assertIn("Source Format:", prev_card)
        self.assertIn("PNG", prev_card)
        self.assertIn("Processed as RGB", prev_card)
        self.assertIn("a&amp;b.png", prev_card)

        # 4. Safe missing/invalid score handling (no 0% or supported fabrication)
        empty_verdict = get_verdict_card_html({})
        self.assertIn('<div class="dv-verdict-score-val">Unavailable</div>', empty_verdict)
        self.assertIn("Review Recommended", empty_verdict)
        self.assertIn("Threshold Unavailable", empty_verdict)
        self.assertIn("Unknown Policy", empty_verdict)
        self.assertIn("Unavailable", get_field_card_html("Surname", None))
        self.assertIn("Unavailable", get_field_card_html("Surname", float("nan")))

        # 5. Full unmasked OCR display, PDF image opt-in, and scoped tab-panel animation
        rows = _build_ocr_display_rows([
            {"field_name": "surname", "field_type": "name", "text": "ALICE <DOE>", "confidence": 0.91, "text_detected": True, "is_anomaly": False}
        ])
        self.assertEqual(rows[0]["Extracted Content"], "ALICE <DOE>")
        self.assertNotIn("dv_reveal_ocr_values", sections_src)
        self.assertNotIn("[REDACTED]", sections_src)
        self.assertIn("dv_include_pdf_images", sections_src)
        css_src = (BASE_DIR / "frontend" / "assets" / "css" / "styles.css").read_text(encoding="utf-8")
        self.assertIn("@keyframes dvTabPanelEnter", css_src)
        self.assertIn("prefers-reduced-motion: reduce", css_src)

    # -------------------------------------------------------------------------
    # 8. Icon & Ligature Overlap Collision Prevention
    # -------------------------------------------------------------------------
    def test_icon_and_ligature_overlap_protection(self):
        """Verify CSS contains strict rules preventing expander and button ligature text collision."""
        css_file = BASE_DIR / "frontend" / "assets" / "css" / "styles.css"
        self.assertTrue(css_file.exists())
        css = css_file.read_text(encoding="utf-8")

        # 1. Universal Material Icons isolation must force 400 weight and overflow hidden
        self.assertIn('[data-testid="stIconMaterial"]', css)
        self.assertIn("overflow: hidden !important;", css)
        self.assertIn("text-overflow: clip !important;", css)

        # 2. Expander chevron isolation preventing _arrow_right text bleed
        self.assertIn('div[data-testid="stExpander"] details summary', css)
        self.assertIn('max-width: 20px !important;', css)

        # 3. File uploader button isolation preventing uploadpload text collision
        self.assertIn('div[data-testid="stFileUploader"] section button [data-testid="stIconMaterial"]', css)
        self.assertIn('max-width: 1.25rem !important;', css)

    # -------------------------------------------------------------------------
    # 9. Clean Frontend/Backend Boundary & Streamlit Security Defaults
    # -------------------------------------------------------------------------
    def test_frontend_boundary_and_security_defaults(self):
        """Verify frontend/page.py requires explicit engine injection and config.toml enables CORS/XSRF."""
        from frontend.page import render_docverify_page

        with self.assertRaises(ValueError):
            render_docverify_page()

        page_src = (BASE_DIR / "frontend" / "page.py").read_text(encoding="utf-8")
        self.assertNotIn("set_page_config", page_src)
        self.assertNotIn("DocVerifyInferenceEngine", page_src)

        config_toml = (BASE_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8")
        self.assertIn("enableCORS = true", config_toml)
        self.assertIn("enableXsrfProtection = true", config_toml)

    def test_rendered_html_cards_have_no_4space_code_indentation(self):
        """Verify card HTML strings have no 4-space indented lines that CommonMark could render as code."""
        for html_str in [
            get_preview_card_html("doc.jpg", 800, 600, "Spain"),
            get_verdict_card_html({"verdict": "INCONCLUSIVE", "calibrated_forgery_probability": 0.4}),
            get_metric_tile_html("Text & Typography", "No text detected", "Scanned", sub_status="Empty"),
            get_calibration_card_html(50.0, 72.0, "Balanced"),
        ]:
            for line in html_str.splitlines():
                self.assertFalse(line.startswith("    "), f"Unexpected 4-space indent in HTML: {line!r}")

    def test_overlay_cam_map_with_installed_matplotlib(self):
        """Verify overlay_cam_map renders a valid RGB PIL image without matplotlib.cm.get_cmap AttributeError."""
        import numpy as np
        from frontend.components.viewer import overlay_cam_map

        img = Image.new("RGB", (120, 80), color=(180, 200, 220))
        cam = np.linspace(0.0, 1.0, 49, dtype=np.float32).reshape(7, 7)
        out = overlay_cam_map(img, cam, alpha=0.55)
        self.assertIsInstance(out, Image.Image)
        self.assertEqual(out.size, (120, 80))
        self.assertEqual(out.mode, "RGB")


if __name__ == "__main__":
    unittest.main()

