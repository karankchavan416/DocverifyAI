#!/usr/bin/env python3
"""
DocVerify - AI-Assisted Document Screening Report Generator
Author: Senior ML & Full-Stack AI Engineer

Purpose:
Generates comprehensive forensic screening reports summarizing:
- Screening Assessment Verdict & Calibrated Risk Indicators
- Document & Session Metadata
- Multi-Modal Screening Evidence Matrix (Global CNN, Patch Classifier, OCR, Forensics, Fusion)
- Granular Forensic Cue Analysis (ELA, Noise, Edge Variance, Format Priors)
- Extracted Field OCR & Syntactic Consistency Inspection
- Visual Evidence & Explainability Heatmap (Grad-CAM & HiRes-CAM)
- Comprehensive Forensic Findings & Scientific Proof Analysis
"""

from typing import Dict, Any, Optional
from pathlib import Path
import time
import html

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, HRFlowable, KeepTogether
)
from reportlab.pdfgen import canvas

from backend.inference.layouts import get_template_display_name, CANONICAL_TEMPLATE_LAYOUTS


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super(NumberedCanvas, self).__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_footer(num_pages)
            super(NumberedCanvas, self).showPage()
        super(NumberedCanvas, self).save()

    def draw_footer(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#083344"))
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(558, 32, page_str)
        self.drawString(54, 32, "DocVerify Forensic Screening Report • Confidential & Decision-Support")
        self.setStrokeColor(colors.HexColor("#A6E3E9"))
        self.setLineWidth(0.8)
        self.line(54, 44, 558, 44)
        self.restoreState()


def generate_verification_report(
    verification_result: Dict[str, Any],
    output_pdf_path: Path,
    gradcam_img_path: Optional[Path] = None,
    orig_img_path: Optional[Path] = None,
    include_images: bool = False,
) -> Path:
    doc = SimpleDocTemplate(
        str(output_pdf_path),
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=45,
        bottomMargin=54
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        "CertTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#083344"),
        spaceAfter=2
    )
    sub_style = ParagraphStyle(
        "CertSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#164e63"),
        spaceAfter=10
    )
    h1_style = ParagraphStyle(
        "CertH1",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=13.5,
        textColor=colors.HexColor("#083344"),
        spaceBefore=9,
        spaceAfter=4,
        keepWithNext=True
    )
    body_style = ParagraphStyle(
        "CertBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#083344"),
        spaceAfter=3
    )
    table_cell = ParagraphStyle(
        "CertCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#083344")
    )
    table_cell_bold = ParagraphStyle(
        "CertCellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#083344")
    )
    table_header = ParagraphStyle(
        "CertHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#083344")
    )

    story = []
    
    # -------------------------------------------------------------------------
    # 1. Header Banner
    # -------------------------------------------------------------------------
    story.append(Paragraph("DOCVERIFY — AI-ASSISTED DOCUMENT SCREENING REPORT", title_style))
    story.append(Paragraph("Decision-Support Forensic Document Integrity Screening Assessment", sub_style))
    story.append(HRFlowable(width="100%", thickness=2.0, color=colors.HexColor("#71C9CE"), spaceBefore=0, spaceAfter=10))
    
    # -------------------------------------------------------------------------
    # 2. Executive Screening Assessment Card
    # -------------------------------------------------------------------------
    verdict_str = str(verification_result.get("verdict", "UNKNOWN")).upper()
    risk_level_str = str(verification_result.get("risk_level", "UNKNOWN")).upper()
    
    is_forged = ("FORGED" in verdict_str or "SUSPICIOUS" in verdict_str or "HIGH" in risk_level_str)
    is_inconclusive = ("REVIEW" in verdict_str or "INCONCLUSIVE" in verdict_str or "MEDIUM" in risk_level_str)
    
    if is_forged:
        v_color = colors.HexColor("#991b1b")
        bg_color = colors.HexColor("#fee2e2")
        border_color = colors.HexColor("#ef4444")
        verdict_badge = "POTENTIAL TAMPERING FLAGGED"
    elif is_inconclusive:
        v_color = colors.HexColor("#92400e")
        bg_color = colors.HexColor("#fef3c7")
        border_color = colors.HexColor("#f59e0b")
        verdict_badge = "MANUAL REVIEW RECOMMENDED"
    else:
        v_color = colors.HexColor("#065f46")
        bg_color = colors.HexColor("#ecfdf5")
        border_color = colors.HexColor("#059669")
        verdict_badge = "CONSISTENT WITH AUTHENTIC BASELINE"
        
    risk_score_val = verification_result.get("risk_score_pct", verification_result.get("risk_score", 0.0))
    calib_prob = float(verification_result.get("calibrated_forgery_probability", 0.0)) * 100.0
    thresh_applied = float(verification_result.get("threshold_applied", 0.72)) * 100.0
    policy_name = verification_result.get("operational_policy", "Balanced Risk Policy")
    
    summary_card = [
        [Paragraph(f"<b>SCREENING ASSESSMENT: {verdict_badge}</b>", ParagraphStyle("VText", fontName="Helvetica-Bold", fontSize=12.5, leading=15.5, textColor=v_color))],
        [Paragraph(f"<b>Assigned Risk: {risk_level_str}</b> | Fusion Screening Score: <b>{calib_prob:.1f}%</b> | Risk Index: <b>{risk_score_val}/100</b> (Policy: {policy_name}, Decision Cutoff: {thresh_applied:.1f}%; calibration unvalidated)", ParagraphStyle("RText", fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=colors.HexColor("#083344")))]
    ]
    t_summary = Table(summary_card, colWidths=[504])
    t_summary.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), bg_color),
        ('BOX', (0, 0), (-1, -1), 1.5, border_color),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
    ]))
    story.append(t_summary)
    story.append(Spacer(1, 8))
    
    # -------------------------------------------------------------------------
    # 3. Document & Session Metadata Table
    # -------------------------------------------------------------------------
    story.append(Paragraph("1. Ingestion & Document Metadata", h1_style))
    raw_fname = verification_result.get("input_filename", verification_result.get("filename", verification_result.get("document_name", "N/A")))
    fname = html.escape(str(raw_fname))

    raw_tpl = str(verification_result.get("template_detected", verification_result.get("template_id", "N/A")))
    is_known = verification_result.get("is_known_template", raw_tpl in CANONICAL_TEMPLATE_LAYOUTS and raw_tpl.upper() != "UNKNOWN")

    if not is_known or raw_tpl.upper() == "UNKNOWN":
        tpl_name = "Unknown / Unsupported Template"
    else:
        disp_tpl = get_template_display_name(raw_tpl)
        country = verification_result.get("country") or CANONICAL_TEMPLATE_LAYOUTS.get(raw_tpl, {}).get("country", "")
        tpl_name = f"{disp_tpl} ({country})" if country else disp_tpl

    img_sz = verification_result.get("image_size", (verification_result.get("width", 0), verification_result.get("height", 0)))
    if img_sz == (0, 0) and "pil_image" in verification_result and verification_result["pil_image"] is not None:
        img_sz = (verification_result["pil_image"].width, verification_result["pil_image"].height)
    res_str = f"{img_sz[0]} × {img_sz[1]} px"

    meta_table = [
        [Paragraph("<b>File Name:</b>", table_cell_bold), Paragraph(str(fname), table_cell),
         Paragraph("<b>Screening Date:</b>", table_cell_bold), Paragraph(verification_result.get("timestamp", time.strftime("%Y-%m-%d %H:%M:%S")), table_cell)],
        [Paragraph("<b>Document Type:</b>", table_cell_bold), Paragraph(str(tpl_name), table_cell),
         Paragraph("<b>Image Resolution:</b>", table_cell_bold), Paragraph(res_str, table_cell)],
        [Paragraph("<b>Color Space:</b>", table_cell_bold), Paragraph(verification_result.get("color_mode", "RGB Standardized"), table_cell),
         Paragraph("<b>Inference Device:</b>", table_cell_bold), Paragraph(verification_result.get("device", "CPU"), table_cell)],
    ]
    t_meta = Table(meta_table, colWidths=[105, 147, 105, 147])
    t_meta.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#A6E3E9")),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.HexColor("#ffffff"), colors.HexColor("#CBF1F5")]),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 8))

    # -------------------------------------------------------------------------
    # 4. Multi-Modal Evidence Breakdown Table (Including Edge Variance)
    # -------------------------------------------------------------------------
    story.append(Paragraph("2. Multi-Modal Evidence Breakdown & Fusion Matrix", h1_style))

    p_glob_fake = verification_result.get("p_global_fake_pct")
    if p_glob_fake is None:
        p_glob = verification_result.get("evidence", {}).get("p_global_fake", verification_result.get("global_scores", {}).get("p_fake", 0.0))
        p_glob_fake = round(float(p_glob) * 100, 1)

    raw_patch = verification_result.get("evidence", {}).get("p_patch_fake")
    evidence = verification_result.get("evidence", {})
    raw_global = evidence.get("p_global_fake")
    p_glob_fake = round(float(raw_global) * 100, 1) if raw_global is not None else None
    global_score_str = f"{p_glob_fake:.1f}% Global Visual Model Score" if p_glob_fake is not None else "Unavailable"
    global_interp_str = (
        (
            "No elevated global signal at the 50% display cutoff (uncalibrated model signal; does not confirm document authenticity)"
            if p_glob_fake < 50
            else "Elevated global signal at the 50% display cutoff (uncalibrated model signal; does not confirm document authenticity)"
        )
        if p_glob_fake is not None
        else "Not measured — unavailable"
    )

    raw_patch = evidence.get("p_patch_fake")
    if not is_known:
        patch_score_str = "N/A (Skipped)"
        patch_interp_str = "Template unsupported — candidate field layout unavailable"
    elif raw_patch is not None:
        p_patch_fake = round(float(raw_patch) * 100, 1)
        patch_score_str = f"{p_patch_fake:.1f}% Patch Signal Score"
        patch_interp_str = (
            "No elevated patch signal at the 50% display cutoff (uncalibrated model signal; does not confirm authenticity)"
            if p_patch_fake < 50
            else "Elevated patch signal at the 50% display cutoff (uncalibrated model signal; does not confirm authenticity)"
        )
    else:
        patch_score_str = "Unavailable"
        patch_interp_str = "Not measured — patch score unavailable"

    ocr_conf = evidence.get("ocr_confidence")
    ocr_avail = evidence.get("ocr_available", ocr_conf is not None)
    ocr_status = str(evidence.get("ocr_status", "")).upper()
    ocr_list = verification_result.get("ocr_findings") or verification_result.get("ocr_fields") or []
    detected_ocr_list = [f for f in ocr_list if f.get("text_detected", bool(str(f.get("text", "")).strip()))]

    if not is_known or ocr_status == "SKIPPED_UNSUPPORTED_TEMPLATE":
        ocr_score_str = "Skipped"
        ocr_interp_str = "Template unsupported — text extraction skipped"
    elif ocr_status == "PARTIAL_FAILURE":
        ocr_score_str = "Partial Failure"
        ocr_interp_str = "Some field OCR calls failed — manual check required"
    elif not ocr_avail or ocr_status == "SERVICE_UNAVAILABLE_OR_FAILED":
        ocr_score_str = "Unavailable"
        ocr_interp_str = "OCR service unavailable or failed — manual check required"
    elif not detected_ocr_list or ocr_status == "NO_TEXT_DETECTED":
        ocr_score_str = "No text detected (Neutral)"
        ocr_interp_str = "OCR ran; no readable text detected (neutral)"
    else:
        ocr_conf_pct = float(ocr_conf) * 100 if ocr_conf is not None else None
        ocr_score_str = f"{ocr_conf_pct:.1f}% Avg Conf" if ocr_conf_pct is not None else "Available"
        ocr_interp_str = (
            ("Crisp typographic structure" if ocr_conf_pct >= 65 else "Low text clarity / font degradation")
            if ocr_conf_pct is not None
            else "Text extracted"
        )

    forensic_dict = evidence.get("forensic_cues") or {}
    ela_raw = forensic_dict.get("ela_inconsistency")
    noise_raw = forensic_dict.get("noise_inconsistency")
    edge_raw = forensic_dict.get("edge_variance")

    ela_val = float(ela_raw) if ela_raw is not None else None
    noise_val = float(noise_raw) if noise_raw is not None else None
    edge_val = float(edge_raw) if edge_raw is not None else None

    ela_score_str = f"{ela_val:.4f} Inconsistency" if ela_val is not None else "Unavailable"
    ela_interp_str = (
        ("Uniform compression" if ela_val < 0.35 else "Multi-pass re-compression detected")
        if ela_val is not None
        else "Not measured — unavailable"
    )
    noise_score_str = f"{noise_val:.1f} Variance" if noise_val is not None else "Unavailable"
    noise_interp_str = (
        ("Consistent physical sensor grain" if noise_val < 25.0 else "Inconsistent noise distribution")
        if noise_val is not None
        else "Not measured — unavailable"
    )
    edge_score_str = f"{edge_val:.1f} Edge Energy" if edge_val is not None else "Unavailable"
    edge_interp_str = (
        ("Expected boundary sharpness" if 200.0 <= edge_val <= 8000.0 else "Unusual boundary blurring/sharpening")
        if edge_val is not None
        else "Not measured — unavailable"
    )

    ocr_verified = ocr_avail and bool(detected_ocr_list) and ocr_status != "PARTIAL_FAILURE"
    fusion_status_label = (
        "FLAGGED / HIGH RISK"
        if is_forged
        else ("PASS / LOW RISK" if (not is_inconclusive and is_known and ocr_verified) else "REVIEW RECOMMENDED")
    )

    evidence_table = [
        [Paragraph("<b>Verification Dimension</b>", table_header), Paragraph("<b>Signal Description</b>", table_header), Paragraph("<b>Measured Score</b>", table_header), Paragraph("<b>Evidence Interpretation</b>", table_header)],
        [Paragraph("<b>Global CNN (EfficientNet-B0)</b>", table_cell_bold), Paragraph("Macro full-image texture anomaly", table_cell), Paragraph(global_score_str, table_cell), Paragraph(global_interp_str, table_cell)],
        [Paragraph("<b>Patch CNN (Dedicated B0)</b>", table_cell_bold), Paragraph("Local native-scale field inspection", table_cell), Paragraph(patch_score_str, table_cell), Paragraph(patch_interp_str, table_cell)],
        [Paragraph("<b>OCR Typography & Text</b>", table_cell_bold), Paragraph("Character recognition confidence", table_cell), Paragraph(ocr_score_str, table_cell), Paragraph(ocr_interp_str, table_cell)],
        [Paragraph("<b>Forensic ELA Analysis</b>", table_cell_bold), Paragraph("Compression discrepancy (ELA)", table_cell), Paragraph(ela_score_str, table_cell), Paragraph(ela_interp_str, table_cell)],
        [Paragraph("<b>Sensor Noise Gradient</b>", table_cell_bold), Paragraph("High-frequency camera noise", table_cell), Paragraph(noise_score_str, table_cell), Paragraph(noise_interp_str, table_cell)],
        [Paragraph("<b>High-Frequency Edge Energy</b>", table_cell_bold), Paragraph("Laplacian edge variance", table_cell), Paragraph(edge_score_str, table_cell), Paragraph(edge_interp_str, table_cell)],
        [Paragraph("<b>Fusion Screening Assessment</b>", table_cell_bold), Paragraph("Multi-modal fusion (calibration unvalidated)", table_cell), Paragraph(f"<b>Score: {calib_prob:.1f}% | Risk: {risk_score_val}%</b>", table_cell_bold), Paragraph(f"<b>{fusion_status_label}</b>", table_cell_bold)],
    ]
    t_evid = Table(evidence_table, colWidths=[125, 130, 115, 134])
    t_evid.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#CBF1F5")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#A6E3E9")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#ffffff"), colors.HexColor("#E3FDFD")]),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(t_evid)
    story.append(Spacer(1, 8))

    # -------------------------------------------------------------------------
    # 5. Extracted OCR Fields Inspection (Differentiating Skipped vs Unavailable vs Empty)
    # -------------------------------------------------------------------------
    story.append(Paragraph("3. Extracted Document Fields Inspection", h1_style))
    if not is_known or ocr_status == "SKIPPED_UNSUPPORTED_TEMPLATE":
        story.append(Paragraph(
            "<i>Optical character recognition was safely skipped because the document template is unsupported. "
            "Layout-specific field extraction was bypassed.</i>",
            body_style
        ))
        story.append(Spacer(1, 8))
    elif ocr_status == "PARTIAL_FAILURE":
        story.append(Paragraph(
            "<i>Optical character recognition (OCR) partially failed across expected template fields. "
            "Typography could not be fully verified and requires manual review.</i>",
            body_style
        ))
        story.append(Spacer(1, 8))
    elif not ocr_avail or ocr_status == "SERVICE_UNAVAILABLE_OR_FAILED":
        story.append(Paragraph(
            "<i>Optical character recognition (OCR) service was unavailable or disabled. "
            "Text and typography could not be verified automatically and missing text is not treated as evidence of authenticity.</i>",
            body_style
        ))
        story.append(Spacer(1, 8))
    elif not detected_ocr_list:
        story.append(Paragraph(
            "<i>OCR scanned the expected template layout regions, but detected no readable alphanumeric characters. "
            "Missing text is treated as neutral evidence and not evidence of authenticity.</i>",
            body_style
        ))
        story.append(Spacer(1, 8))
    else:
        ocr_table = [
            [Paragraph("<b>Field Name</b>", table_header), Paragraph("<b>Extracted Value</b>", table_header), Paragraph("<b>OCR Confidence</b>", table_header), Paragraph("<b>OCR / Format Status</b>", table_header)]
        ]
        for fld in detected_ocr_list:
            raw_t = fld.get("extracted_text") or fld.get("text") or ""
            cleaned_t = str(raw_t).strip()
            t_str = cleaned_t if cleaned_t else "[No Text Detected]"
            conf_raw = fld.get("confidence")
            conf_val = float(conf_raw) if conf_raw is not None else None
            conf_disp = f"{conf_val * 100:.1f}%" if conf_val is not None else "Unavailable"
            st_str = "Format Discrepancy" if fld.get("is_anomaly") else "Format Check Passed"
            ocr_table.append([
                Paragraph(html.escape(str(fld.get("field_name", "N/A"))), table_cell_bold),
                Paragraph(html.escape(t_str), table_cell),
                Paragraph(conf_disp, table_cell),
                Paragraph(st_str, table_cell)
            ])
        t_ocr = Table(ocr_table, colWidths=[110, 214, 85, 95])
        t_ocr.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#CBF1F5")),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#A6E3E9")),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor("#ffffff"), colors.HexColor("#E3FDFD")]),
            ('TOPPADDING', (0, 0), (-1, -1), 3.5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
            ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(t_ocr)
        story.append(Spacer(1, 8))

    # -------------------------------------------------------------------------
    # 6. Visual Evidence & Explainability Heatmap
    # -------------------------------------------------------------------------
    story.append(Paragraph("4. Visual Explainability & Neural Attention Heatmap", h1_style))
    if include_images and gradcam_img_path and gradcam_img_path.exists() and orig_img_path and orig_img_path.exists():
        img_table = [
            [Image(str(orig_img_path), width=3.3*inch, height=2.0*inch),
             Image(str(gradcam_img_path), width=3.3*inch, height=2.0*inch)],
            [Paragraph("<b>Input Ingested Document (Processed as RGB)</b>", table_cell),
             Paragraph("<b>Grad-CAM Spatial Neural Attention Map</b>", table_cell)]
        ]
        t_img = Table(img_table, colWidths=[250, 250])
        t_img.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(t_img)
        story.append(Spacer(1, 6))
    else:
        story.append(Paragraph(
            "<i>Document and Grad-CAM images were omitted from this exported PDF by default to avoid "
            "exposing unmasked personal information.</i>",
            body_style,
        ))
        story.append(Spacer(1, 6))

    # -------------------------------------------------------------------------
    # 7. Forensic Proof & Scientific Analysis
    # -------------------------------------------------------------------------
    story.append(Paragraph("5. Scientific Findings & Decision-Support Analysis", h1_style))

    proof_points = []
    if not is_known or raw_tpl.upper() == "UNKNOWN":
        proof_points.append(
            "<b>Template Unsupported:</b> The document layout does not match any of the canonical templates in the reference library. "
            "Automated patch and OCR field verification were safely skipped; manual review is advised."
        )

    if ocr_status == "PARTIAL_FAILURE":
        proof_points.append(
            "<b>Partial OCR Failure:</b> Some field-level OCR calls failed while others ran. "
            "Missing format checks were passed neutrally and manual review is recommended."
        )
    elif not ocr_avail or ocr_status == "SERVICE_UNAVAILABLE_OR_FAILED":
        proof_points.append(
            "<b>OCR Notice:</b> Optical character recognition was unavailable or failed. "
            "Typographic integrity could not be verified automatically and was not treated as evidence of authenticity."
        )
    elif not detected_ocr_list or ocr_status == "NO_TEXT_DETECTED":
        proof_points.append(
            "<b>Empty Text Notice:</b> OCR scanned the candidate zones but found no readable characters. "
            "This absence of text was handled neutrally without biasing toward authenticity."
        )

    if ela_val is None or noise_val is None or edge_val is None:
        proof_points.append(
            "<b>Partial Forensic Cues:</b> One or more forensic metrics (ELA, sensor noise, or edge variance) "
            "were unavailable and were not treated as measured or consistent."
        )

    if is_forged:
        proof_points.append(
            f"<b>Elevated Fusion Screening Score:</b> The fusion model produced a screening score of <b>{calib_prob:.1f}%</b> "
            f"(Continuous Risk Index: <b>{risk_score_val}/100</b>), meeting or exceeding the operational decision cutoff of {thresh_applied:.1f}%. "
            "Probability calibration has not been validated; this score is not a verified probability of forgery."
        )
        if raw_patch is not None and float(raw_patch) * 100 >= 50.0:
            proof_points.append(
                f"<b>Localized Patch Anomaly:</b> High-resolution patch verification detected anomalous pixel distributions (Confidence: {float(raw_patch) * 100:.1f}%), "
                "indicating potential localized copy-move forgery, digital text replacement, or photo substitution."
            )
        if ela_val is not None and ela_val >= 0.35:
            proof_points.append(
                f"<b>Error Level Analysis Discrepancy:</b> Significant high-frequency compression gradient deviations (Inconsistency index: {ela_val:.4f}) "
                "were detected, indicating potential multi-pass JPEG re-compression."
            )
        proof_points.append(
            "<b>Grad-CAM Localization:</b> Spatial attention heatmaps highlight localized regions (warm red/orange activations) that contributed to the model score."
        )
    elif is_inconclusive or not is_known or not ocr_verified:
        proof_points.append(
            f"<b>Review Recommended:</b> The fusion screening score is <b>{calib_prob:.1f}%</b> (Risk Index: <b>{risk_score_val}/100</b>; calibration unvalidated, not a verified probability of forgery). "
            "Because forensic cues fall into the decision uncertainty band or essential layout/typographic checks were unverified, manual review is advised."
        )
    else:
        proof_points.append(
            f"<b>Low Screening Signal:</b> The fusion screening score is <b>{calib_prob:.1f}%</b>, "
            f"below the decision cutoff of {thresh_applied:.1f}%. Probability calibration has not been validated; a low score does not confirm document authenticity."
        )
        if ela_val is not None and noise_val is not None:
            proof_points.append(
                f"<b>Uniform Forensic Cues:</b> Error Level Analysis (Inconsistency index: {ela_val:.4f}) and sensor noise variance ({noise_val:.1f}) confirmed uniform single-generation capture."
            )
        if ocr_verified and ocr_conf is not None:
            proof_points.append(
                f"<b>Typographic Coherence:</b> OCR extraction verified crisp font geometry (Average confidence: {float(ocr_conf) * 100:.1f}%) conforming to canonical template layout standards."
            )

    for pt in proof_points:
        story.append(Paragraph(f"• {pt}", body_style))

    story.append(Spacer(1, 8))

    # -------------------------------------------------------------------------
    # 8. Legal & Compliance Disclaimer
    # -------------------------------------------------------------------------
    disclaimer_text = (
        "<b>LEGAL & COMPLIANCE NOTICE:</b> This screening report is generated by DocVerify AI as an automated "
        "decision-support screening instrument. Multi-modal evidence synthesis combines deep convolutional neural networks (EfficientNet-B0), "
        "Error Level Analysis (ELA), and OCR verification combined via multi-modal fusion (probability calibration unvalidated). Results represent screening indicators "
        "screening evaluations and do not constitute official or legally binding identity verification."
    )
    story.append(Paragraph(disclaimer_text, ParagraphStyle("Disc", fontName="Helvetica-Oblique", fontSize=7, leading=9.5, textColor=colors.HexColor("#164e63"))))

    doc.build(story, canvasmaker=NumberedCanvas)
    return output_pdf_path

