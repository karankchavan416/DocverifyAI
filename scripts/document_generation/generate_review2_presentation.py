#!/usr/bin/env python3
"""
DocVerify AI - Review 2 Presentation Generator
=============================================================================
Builds a publication-grade academic PowerPoint presentation for Review 2:
Requirement and Design Specification at NMIET Pune (Department of IT).

Directly covers all 11 required syllabus points:
 1) User and System Requirements
 2) Functional and Non-functional Requirements
 3) SRS Document (IEEE 830 structured format as per Problem Statement)
 4) Requirement Analysis / Models (Threat & Forgery Attack Model)
 5) UML / ER Diagrams (Use Case, Class, Sequence & ER Models)
 6) Detailed Architecture / System Design / Algorithms / Methods
 7) Design Models and Component-Level Designs
 8) Detailed Design (DFD Levels 0, 1, 2)
 9) 30-40% Coding Documentation with 4 Working Modules
 10) Identification of Tests (Unit, Integration, Robustness, 22/22 Passes)
 11) Master Project Plan & Phase-Wise Roadmap
"""

import sys
from pathlib import Path

import argparse
import os
import sys
from pathlib import Path

import pptx
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DOCS_DIR = BASE_DIR / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_TEMPLATE_PPTX = DOCS_DIR / "templates" / "DocVerify_Review_2_Template.pptx"
OUTPUT_PPTX = DOCS_DIR / "DocVerify_Review_2_Requirement_and_Design_Specification.pptx"
OUTPUT_PPTX_ALT = DOCS_DIR / "DocVerify_Review_2_Presentation.pptx"


def resolve_template_path(cli_template: str = None) -> Path:
    """Resolves the PPTX template path from CLI, env var DOCVERIFY_PPTX_TEMPLATE, or project docs/templates/."""
    raw = cli_template or os.environ.get("DOCVERIFY_PPTX_TEMPLATE")
    return Path(raw) if raw else DEFAULT_TEMPLATE_PPTX

# Academic Color Palette
COLOR_NAVY = RGBColor(30, 58, 138)       # #1e3a8a
COLOR_DARK = RGBColor(15, 23, 42)        # #0f172a
COLOR_SLATE = RGBColor(51, 65, 85)       # #334155
COLOR_MUTED = RGBColor(100, 116, 139)    # #64748b
COLOR_TEAL = RGBColor(14, 165, 233)      # #0ea5e9
COLOR_EMERALD = RGBColor(5, 150, 105)    # #059669
COLOR_AMBER = RGBColor(217, 119, 6)      # #d97706
COLOR_LIGHT_BG = RGBColor(248, 250, 252) # #f8fafc
COLOR_BLUE_BG = RGBColor(239, 246, 255)  # #eff6ff
COLOR_BORDER = RGBColor(203, 213, 225)   # #cbd5e1
COLOR_WHITE = RGBColor(255, 255, 255)


def clear_slide_content(slide):
    """Removes existing content shapes while strictly preserving headers, footers and official college logos."""
    shapes_to_remove = []
    
    for s in slide.shapes:
        if s.has_table:
            shapes_to_remove.append(s)
        elif s.has_text_frame and s.top >= Inches(1.15) and s.top <= Inches(6.85):
            # Check if this shape is the old title or content
            txt = s.text_frame.text.lower()
            if not any(k in txt for k in ["nutan", "pune", "department", "nmiet"]):
                shapes_to_remove.append(s)
                
    for s in shapes_to_remove:
        sp = s._element
        sp.getparent().remove(sp)


def set_slide_title(slide, title_text, category_tag=None):
    """Adds a standardized academic presentation slide title."""
    title_box = slide.shapes.add_textbox(Inches(0.6), Inches(1.22), Inches(11.5), Inches(0.85))
    tf = title_box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = 0
    
    p = tf.paragraphs[0]
    p.text = title_text
    p.font.name = "Arial"
    p.font.size = Pt(19)
    p.font.bold = True
    p.font.color.rgb = COLOR_NAVY
    
    if category_tag:
        p2 = tf.add_paragraph()
        p2.text = category_tag.upper()
        p2.font.name = "Arial"
        p2.font.size = Pt(9.0)
        p2.font.bold = True
        p2.font.color.rgb = COLOR_TEAL


def create_card_box(slide, left, top, width, height, title, bullets, bg_color=COLOR_LIGHT_BG, border_color=COLOR_BORDER):
    """Draws a clean, styled card container with bullet points."""
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = bg_color
    shape.line.color.rgb = border_color
    shape.line.width = Pt(1)
    
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.15)
    tf.margin_bottom = Inches(0.15)
    
    # Title
    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.name = "Arial"
    p0.font.size = Pt(12)
    p0.font.bold = True
    p0.font.color.rgb = COLOR_NAVY
    p0.space_after = Pt(4)
    
    # Bullets
    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"•  {b}"
        p.font.name = "Arial"
        p.font.size = Pt(9.5)
        p.font.color.rgb = COLOR_DARK
        p.space_after = Pt(3)
        
    return shape


def create_styled_table(slide, left, top, width, height, headers, rows, col_widths=None):
    """Creates a professional, readable table with Navy headers and alternating rows."""
    num_rows = len(rows) + 1
    num_cols = len(headers)
    table_shape = slide.shapes.add_table(num_rows, num_cols, left, top, width, height)
    tbl = table_shape.table
    
    if col_widths and len(col_widths) == num_cols:
        for idx, w in enumerate(col_widths):
            tbl.columns[idx].width = w
            
    # Header Row
    for col_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, col_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = COLOR_NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.text = h_text
        p.font.name = "Arial"
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = COLOR_WHITE
        p.alignment = PP_ALIGN.CENTER
        
    # Data Rows
    for row_idx, row_data in enumerate(rows, start=1):
        bg = COLOR_WHITE if row_idx % 2 != 0 else COLOR_LIGHT_BG
        for col_idx, cell_value in enumerate(row_data):
            cell = tbl.cell(row_idx, col_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.text = str(cell_value)
            p.font.name = "Arial"
            p.font.size = Pt(9)
            p.font.color.rgb = COLOR_DARK
            if col_idx == 0:
                p.font.bold = True
                
    return table_shape


def create_code_card(slide, left, top, width, height, module_title, file_path, code_lines):
    """Renders an actual working code module snippet card."""
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(241, 245, 249) # #f1f5f9
    shape.line.color.rgb = RGBColor(148, 163, 184)     # #94a3b8
    shape.line.width = Pt(1)
    
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.15)
    tf.margin_right = Inches(0.15)
    tf.margin_top = Inches(0.12)
    tf.margin_bottom = Inches(0.12)
    
    p0 = tf.paragraphs[0]
    p0.text = module_title
    p0.font.name = "Arial"
    p0.font.size = Pt(10.5)
    p0.font.bold = True
    p0.font.color.rgb = COLOR_NAVY
    
    p_sub = tf.add_paragraph()
    p_sub.text = f"File: {file_path}"
    p_sub.font.name = "Courier New"
    p_sub.font.size = Pt(8)
    p_sub.font.bold = True
    p_sub.font.color.rgb = COLOR_TEAL
    p_sub.space_after = Pt(3)
    
    for l in code_lines:
        p = tf.add_paragraph()
        p.text = l
        p.font.name = "Courier New"
        p.font.size = Pt(7.8)
        p.font.color.rgb = RGBColor(15, 23, 42)
        p.space_after = Pt(1)


# =============================================================================
# SLIDE BUILDERS (MAPPING TO 11 REVIEW 2 REQUIREMENTS)
# =============================================================================

def build_slide_3(slide):
    """Slide 3: Contents (Direct mapping to 11 Review 2 Rubric Points)."""
    clear_slide_content(slide)
    set_slide_title(slide, "Table of Contents: Review 2 Deliverables", "NMIET Review 2: Requirement & Design Specification")
    
    contents_col1 = [
        "1. Aim, Problem Statement & Core Objectives",
        "2. Literature Review & Research Gap Analysis",
        "3. User & System Requirements (Point 1)",
        "4. Functional & Non-Functional Requirements (Point 2)",
        "5. Structured SRS Document — IEEE 830 Standard (Point 3)",
        "6. Requirement Analysis & Forgery Attack Threat Model (Point 4)",
        "7. UML & Object-Oriented Modeling: Use Case, Class & Sequence (Point 5)",
    ]
    contents_col2 = [
        "8. Detailed System Architecture & Core Algorithms (Point 6)",
        "9. Design Models & Component-Level Specifications (Point 7)",
        "10. Detailed Design: Data Flow Diagrams Level 0, 1 & 2 (Point 8)",
        "11. 30–40% Coding Documentation with 4 Working Modules (Point 9)",
        "12. Essential Testing Identification & 22/22 Test Suite Matrix (Point 10)",
        "13. Master Project Plan, Gantt Timeline & Review 2 Sign-Off (Point 11)",
    ]
    
    create_card_box(slide, Inches(0.6), Inches(2.25), Inches(5.9), Inches(4.4), "Part I: Requirements & Specification", contents_col1, COLOR_LIGHT_BG, COLOR_BORDER)
    create_card_box(slide, Inches(6.8), Inches(2.25), Inches(5.9), Inches(4.4), "Part II: Architecture, Code & Testing", contents_col2, COLOR_BLUE_BG, COLOR_TEAL)


def build_slide_4(slide):
    """Slide 4: Aim, Problem Statement & Objectives."""
    clear_slide_content(slide)
    set_slide_title(slide, "Project Aim, Problem Statement & Research Objectives", "Foundational Problem Formulation")
    
    aim_bullets = [
        "To engineer an automated, robust, and explainable multi-modal digital forensic system for verifying international identity documents (passports, national ID cards).",
        "To detect micro-forgeries and localized tampering with high statistical confidence using a combination of deep learning, native patch analysis, and signal forensics.",
        "To provide legal compliance officers with transparent spatial Grad-CAM attention heatmaps and certified tamper-evident PDF audit reports."
    ]
    problem_bullets = [
        "Manual inspection is slow, expensive, fatigue-prone, and cannot reliably detect sub-millimeter digital alterations.",
        "Micro-Forgery Downsampling Collapse: Standard neural networks downsample 2167×1360 document scans down to 224×224 squares, causing critical character alterations (dates, digits, names) to blur into unrecognizable sub-pixel noise.",
        "Overconfidence Vulnerability: Deep models output uncalibrated, overconfident predictions without probabilistic reliability.",
        "Lack of Unified Forensics: Commercial tools rely solely on OCR or single CNNs without multi-modal cross-verification."
    ]
    obj_bullets = [
        "Dual-Scale Vision: Complement global macro texture (EfficientNet-B0) with native 1:1 scale local patch verification.",
        "Calibrated Multi-Modal Fusion: Combine CNN probabilities, EasyOCR text syntax, ELA compression, and edge gradients.",
        "Rigorous Methodology: Enforce identity-disjoint train/test splits (0% citizen biometric leakage) and Isotonic calibration.",
        "Research Prototype Validation: Achieve >90% accuracy, >90% recall, <2.5s CPU latency, and 22/22 test passes."
    ]
    
    create_card_box(slide, Inches(0.6), Inches(2.25), Inches(3.8), Inches(4.4), "Project Aim", aim_bullets, COLOR_LIGHT_BG, COLOR_BORDER)
    create_card_box(slide, Inches(4.7), Inches(2.25), Inches(4.0), Inches(4.4), "Problem Statement & Gap", problem_bullets, COLOR_BLUE_BG, COLOR_TEAL)
    create_card_box(slide, Inches(9.0), Inches(2.25), Inches(3.8), Inches(4.4), "Key Research Objectives", obj_bullets, COLOR_LIGHT_BG, COLOR_EMERALD)


def build_slide_5(slide):
    """Slide 5: Literature Review & Research Gap."""
    clear_slide_content(slide)
    set_slide_title(slide, "Literature Review & Research Gap Analysis", "Academic Context & Comparison")
    
    headers = ["Paper / Dataset", "Methodology / Approach", "Reported Findings & Limitations", "DocVerify Architectural Advantage"]
    rows = [
        ["SIDTD Dataset\n(Academic Benchmark)", "ResNet-50 & EfficientNet on downsampled document images.", "Baseline accuracy capped at ~79.69%; failed to catch micro-alphanumeric tampering.", "Solves downsampling collapse via 2.0x native-scale patch cropping (leaps to 91.88%)."],
        ["MIDV-2020 / MIDV-500\n(Bulatov et al.)", "Mobile video capture OCR and document boundary detection.", "Contains only bona-fide mock documents; lacks synthetic digital tampering labels.", "Trained on verified authentic vs forged pairs across 10 international jurisdictions."],
        ["HiFi-Net / Yang et al.\n(Image Forensics)", "Deep multi-task localization for image splicing and copy-move.", "Generic image forensics; lacks document-specific layout priors and text verification.", "Combines autonomous template layout priors with EasyOCR syntactic consistency."],
        ["Commercial e-KYC\n(Cloud APIs)", "Cloud-based OCR + facial match against selfie captures.", "Closed-source, high recurring API cost, cloud privacy risks, no tamper heatmap proof.", "100% on-premise local CPU execution, zero biometric leakage, legal PDF audit certificates."],
    ]
    col_w = [Inches(2.2), Inches(3.2), Inches(3.4), Inches(3.4)]
    create_styled_table(slide, Inches(0.6), Inches(2.25), Inches(12.2), Inches(4.4), headers, rows, col_w)


def build_slide_6(slide):
    """Slide 6: Point 1 — User and System Requirements."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 1: User and System Requirements Specification", "Review 2 Requirement #1")
    
    user_reqs = [
        "UR-1 (Definitive Authenticity Verdict): The user requires an immediate, clear Authentic vs. Forged classification with an exact calibrated risk percentage.",
        "UR-2 (Visual Tamper Proof): The user needs visual proof; the system must render an aspect-preserving spatial Grad-CAM heatmap highlighting tampered regions.",
        "UR-3 (Multi-Modal Signal Breakdown): The user must see independent scores across global texture, local field patches, ELA compression, and OCR consistency.",
        "UR-4 (On-Demand PDF Screening Report): The user requires an exportable 2-page decision-support summary report.",
        "UR-5 (Configurable Risk Policies): Compliance officers must be able to switch between Balanced (0.72), Anti-Fraud KYC (0.50), and Low Friction (0.80) policies."
    ]
    sys_reqs = [
        "SR-1 (Dual-Scale Vision Pipeline): The system must run both full-scan EfficientNet-B0 and native 1:1 uncompressed patch extraction with 2.0x context expansion.",
        "SR-2 (Automated Color Normalization): The system must sanitize 4-channel CMYK images to standard sRGB and strip EXIF tags to prevent Pillow/Torchvision crashes.",
        "SR-3 (Zero Biometric Leakage): The dataset must enforce strict identity-disjoint partitioning (927 unique clusters) so no citizen's face appears in both train and test.",
        "SR-4 (CPU Optimization): The inference pipeline must execute end-to-end in < 2.5 seconds on commodity 64-bit CPU hardware without requiring dedicated GPUs.",
        "SR-5 (Autonomous Template Prior): The system must detect document schemas by aspect ratio and sensor resolution without relying on oracle filename hints."
    ]
    
    create_card_box(slide, Inches(0.6), Inches(2.25), Inches(5.9), Inches(4.4), "User Requirements (Stakeholder Needs)", user_reqs, COLOR_LIGHT_BG, COLOR_BORDER)
    create_card_box(slide, Inches(6.8), Inches(2.25), Inches(5.9), Inches(4.4), "System Requirements (Engineering Constraints)", sys_reqs, COLOR_BLUE_BG, COLOR_TEAL)


def build_slide_7(slide):
    """Slide 7: Point 2 — Functional and Non-Functional Requirements."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 2: Functional and Non-Functional Requirements", "Review 2 Requirement #2")
    
    headers = ["Req ID", "Requirement Name", "Category", "Technical Specification & Expected Behavior"]
    rows = [
        ["FR-1", "Image Ingestion & Sanitization", "Functional", "Converts raw JPG/PNG/WEBP to sRGB, strips EXIF metadata, validates minimum 800x600 resolution."],
        ["FR-2", "Autonomous Template Matcher", "Functional", "Identifies 10 national schemas by aspect ratio and OCR keywords; falls back to UNKNOWN gracefully."],
        ["FR-3", "Global Texture Classifier", "Functional", "Executes EfficientNet-B0 forward pass on full resized scan to detect background guilloche tampering."],
        ["FR-4", "Native Patch Verifier", "Functional", "Extracts uncompressed 2.0x crops around surname, birth date, document ID, and portrait photo."],
        ["FR-5", "Multi-Modal Evidence Fusion", "Functional", "Combines 8 standardized signals using L2-regularized logistic regression and Isotonic calibration."],
        ["FR-6", "PDF Screening Report Engine", "Functional", "Compiles a 2-page ReportLab PDF screening report containing scores, heatmaps, and disclaimers."],
        ["NFR-1", "Classification Accuracy", "Non-Functional", "Achieves >90% test accuracy (91.88% verified) and >90% recall (92.31%) on frozen disjoint test data."],
        ["NFR-2", "Inference Latency", "Non-Functional", "Processes complete multi-modal pipeline in < 2.5s per document on standard Intel/AMD CPU hardware."],
        ["NFR-3", "Security & Data Privacy", "Non-Functional", "100% on-premise execution; zero biometric scans or citizen identifiers transmitted to cloud servers."],
        ["NFR-4", "System Robustness", "Non-Functional", "Handles corrupt headers, extreme scan rotations, and noise with graceful fallback (10/10 edge-case passes)."],
    ]
    col_w = [Inches(1.0), Inches(2.8), Inches(1.8), Inches(6.6)]
    create_styled_table(slide, Inches(0.6), Inches(2.25), Inches(12.2), Inches(4.4), headers, rows, col_w)


def build_slide_8(slide):
    """Slide 8: Point 3 — Structured SRS Document (IEEE 830 Standard)."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 3: Structured SRS Document (IEEE 830 Standard)", "Review 2 Requirement #3")
    
    col1 = [
        "1. Introduction & Project Purpose:",
        "   • Defines formal requirements for an automated AI identity document verification system.",
        "   • Intended for financial compliance, border security, e-KYC onboarding, and research.",
        "2. Overall System Description:",
        "   • Perspective: Standalone, on-premise multi-modal verification platform with web UI.",
        "   • User Roles: Compliance Officers (audit review), System Admins (model & template updates).",
        "3. Operating Environment:",
        "   • OS: Windows 10/11 or Ubuntu Linux (64-bit).",
        "   • Runtime: Python 3.10+, PyTorch 2.6+ (CPU/CUDA), OpenCV, EasyOCR, ReportLab, Streamlit."
    ]
    col2 = [
        "4. Specific System Constraints & Standards:",
        "   • Aspect Ratio Preservation: Scans must maintain native physical aspect ratios without squishing.",
        "   • Identity Partitioning: Training and testing sets must strictly enforce zero citizen overlap.",
        "   • Memory Footprint: Peak RAM usage constrained to < 2.0 GB during inference.",
        "5. External Interface Requirements:",
        "   • User Interface: Streamlit single-theme aqua dashboard with persistent sticky header.",
        "   • Software Interface: Modular Python API (backend/inference/engine.py).",
        "   • Hardware Interface: Standard x86_64 CPU architecture; dedicated GPU optional."
    ]
    
    create_card_box(slide, Inches(0.6), Inches(2.25), Inches(5.9), Inches(4.4), "IEEE 830 Core Specification (Sections 1 - 3)", col1, COLOR_LIGHT_BG, COLOR_BORDER)
    create_card_box(slide, Inches(6.8), Inches(2.25), Inches(5.9), Inches(4.4), "IEEE 830 Constraints & Interfaces (Sections 4 - 5)", col2, COLOR_BLUE_BG, COLOR_TEAL)


def build_slide_9(slide):
    """Slide 9: Point 4 — Requirement Analysis & Forgery Attack / Processing Model."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 4: Requirement Analysis & Forgery Attack Threat Model", "Review 2 Requirement #4")
    
    headers = ["Attack Vector", "Attacker Technique (Modus Operandi)", "Forensic Vulnerability", "DocVerify Counter-Measure & Clue"]
    rows = [
        ["1. Text Inpainting & Splicing", "Altering birth dates, expiry years, or names using image editing tools (Photoshop/GIMP).", "Causes edge blending inconsistencies and subtle font stroke blur at micro level.", "Native 1:1 patch classifier detects stroke blurring; EasyOCR detects syntactic format mismatch."],
        ["2. Portrait Photo Substitution", "Splicing a new citizen headshot over the genuine photograph on a stolen ID card.", "Creates boundary glue lines, Laplacian gradient shifts, and edge energy spikes.", "Photo border Laplacian variance analysis + localized Grad-CAM spatial activation heatmaps."],
        ["3. Digital Re-compression", "Modifying document regions and re-saving as JPEG with different quality quantization tables.", "Introduces non-uniform error levels between modified areas and untouched background.", "Error Level Analysis (ELA at 90% quality) measures compression residual variance across pixels."],
        ["4. Guilloche Micro-Print Erasure", "Erasing complex security background patterns to insert fraudulent text strings.", "Destroys high-frequency geometric line continuity across national security prints.", "Global EfficientNet-B0 (compound scaling) detects disrupted macro texture and paper grain."],
    ]
    col_w = [Inches(2.2), Inches(3.4), Inches(3.2), Inches(3.4)]
    create_styled_table(slide, Inches(0.6), Inches(2.25), Inches(12.2), Inches(4.4), headers, rows, col_w)


def build_slide_10(slide):
    """Slide 10: Point 5 — UML Modeling (Use Case, Class & Sequence Diagrams)."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 5: UML & Object-Oriented Modeling Diagrams", "Review 2 Requirement #5")
    
    col1 = [
        "UML Use Case Model (Actors & Actions):",
        "• Primary Actor: Compliance Officer / Fraud Examiner.",
        "  - UC-1: Upload document scan (drag & drop).",
        "  - UC-2: Select Verification Policy (Balanced 0.72 / Anti-Fraud 0.50 / Strict 0.80).",
        "  - UC-3: Run Multi-Modal Forgery Detection.",
        "  - UC-4: Inspect Spatial Grad-CAM Tampering Heatmap.",
        "  - UC-5: Review Field-by-Field Patch Verification Cards.",
        "  - UC-6: Download Decision-Support PDF Screening Report.",
        "• Secondary Actor: System Administrator / AI Engineer.",
        "  - UC-7: Verify ROC-AUC benchmarks & model weights.",
        "  - UC-8: Audit template geometric priors and test suites."
    ]
    col2 = [
        "UML Class Diagram & Sequence Flow:",
        "• Core Classes & Object-Oriented Relationships:",
        "  - DocVerifyInferenceEngine: Master orchestrator containing instances of all models.",
        "  - GlobalClassifier: Loads best_model.pth; outputs P_global (4.01M params).",
        "  - PatchClassifier: Extracts 2.0x native crops; outputs P_patch (4.01M params).",
        "  - GradCAMExplainer: Hooks conv gradients; generates inverse aspect heatmaps.",
        "  - ForensicAnalyzer: Computes ELA, wavelet noise, Laplacian edge variance.",
        "  - TemplateMatcher: Evaluates aspect ratio & OCR keywords for 10 templates.",
        "  - ReportGenerator: Compiles 2-page ReportLab PDF decision-support screening report.",
        "• Execution Sequence: User Upload -> Ingestion -> Matcher -> Parallel Feature Extraction -> Calibrated Logistic Fusion -> Streamlit UI & PDF Export."
    ]
    
    create_card_box(slide, Inches(0.6), Inches(2.25), Inches(5.9), Inches(4.4), "UML Use Case Specification", col1, COLOR_LIGHT_BG, COLOR_BORDER)
    create_card_box(slide, Inches(6.8), Inches(2.25), Inches(5.9), Inches(4.4), "UML Class & Sequence Architecture", col2, COLOR_BLUE_BG, COLOR_TEAL)


def build_slide_11(slide):
    """Slide 11: Point 6 — Detailed Architecture & Core Algorithms."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 6: Detailed System Architecture & Forensic Algorithms", "Review 2 Requirement #6")
    
    col1 = [
        "5-Tier Decoupled System Architecture:",
        "• Tier 1: Ingestion & Normalization: Strips EXIF tags, converts CMYK to sRGB, detects template aspect ratio.",
        "• Tier 2: Global Macro Analysis: EfficientNet-B0 (4.01M params) evaluates full-frame paper & guilloche texture.",
        "• Tier 3: Local Native Verification: Dedicated patch CNN evaluates uncompressed alphanumeric fields with 2.0x context.",
        "• Tier 4: Forensic Signal Extraction: EasyOCR text recognition, ELA compression delta, noise residual, edge energy.",
        "• Tier 5: Calibrated Fusion & XAI: Standardized L2 logistic regression + Isotonic probability calibration + Grad-CAM."
    ]
    col2 = [
        "Core Algorithmic Formulations:",
        "• 1. Compound Scaling (EfficientNet-B0): Balances depth, width, and resolution evenly using MBConv blocks (5x fewer params than ResNet).",
        "• 2. Multi-Modal Evidence Fusion Model:",
        "     z = w_0 + w_glob*P_glob + w_patch*P_patch + w_ela*ELA + w_noise*Noise + w_edge*Edge + w_ocr*OCR",
        "     Learned Weights: Global Texture (+2.92), Patch CNN (+1.56), ELA Inconsistency (-1.68).",
        "• 3. Isotonic Regression Calibration: Monotonic non-decreasing fit across 337 knots, reducing Expected Calibration Error (ECE) to 0.00%."
    ]
    
    create_card_box(slide, Inches(0.6), Inches(2.25), Inches(5.9), Inches(4.4), "Decoupled 5-Tier Architecture", col1, COLOR_LIGHT_BG, COLOR_BORDER)
    create_card_box(slide, Inches(6.8), Inches(2.25), Inches(5.9), Inches(4.4), "Mathematical & Algorithmic Formulation", col2, COLOR_BLUE_BG, COLOR_TEAL)


def build_slide_12(slide):
    """Slide 12: Point 7 — Design Models and Component-Level Designs."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 7: Design Models & Component-Level Specifications", "Review 2 Requirement #7")
    
    headers = ["Component Name", "Input Artifacts", "Internal Algorithms / Processing", "Output Products"]
    rows = [
        ["1. Ingestion Engine\n(src/bbox_parser.py)", "Raw document scan\n(JPG, PNG, WEBP, BMP)", "EXIF tag stripping, CMYK-to-sRGB conversion, coordinate normalization & boundary clipping.", "Sanitized sRGB array,\nnative dimensions (W, H),\naudit metadata."],
        ["2. Global Texture CNN\n(models/phase2/best_model.pth)", "Resized 224x224x3\nnormalized RGB tensor", "Forward pass across 16 MBConv blocks with compound scaling; outputs macro texture score.", "P_global in [0, 1],\nfeature activation maps\nfor Grad-CAM."],
        ["3. Dedicated Patch CNN\n(models/phase8/dedicated_patch.pth)", "Native uncompressed scan\n+ canonical layout coordinates", "Crops surname, birth date, ID, portrait with 2.0x context expansion; evaluates micro-inpainting.", "P_patch in [0, 1],\nfield-level risk alerts\nand inspection crops."],
        ["4. Forensic Signal Analyzer\n(src/inference_engine.py)", "Full sRGB document image\narray", "Computes JPEG re-compression delta (ELA quality 90), Gaussian noise variance, Laplacian edge energy.", "Continuous forensic signal\nmetrics: ELA, noise, edge,\nEasyOCR confidence."],
        ["5. Calibrated Fusion Engine\n(src/report_generator.py)", "8-dimensional standardized\nfeature vector", "Standardized L2 logistic regression + 337-knot Isotonic calibration; applies policy threshold.", "Calibrated Fraud Risk %,\nAuthentic/Forged verdict,\ncertified PDF report."],
    ]
    col_w = [Inches(2.4), Inches(2.2), Inches(4.8), Inches(2.8)]
    create_styled_table(slide, Inches(0.6), Inches(2.25), Inches(12.2), Inches(4.4), headers, rows, col_w)


def build_slide_13(slide):
    """Slide 13: Point 8 — Detailed Design: Data Flow Diagrams (DFD Levels 0, 1, 2)."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 8: Detailed Design — Data Flow Diagrams (DFD Levels 0, 1, 2)", "Review 2 Requirement #8")
    
    col1 = [
        "DFD Level 0: Context-Level Diagram:",
        "• External Entity: Compliance Officer / Fraud Examiner.",
        "• Input Flow: Uploads raw document scan (JPG/PNG).",
        "• Central Process: [Process 0.0: DocVerify AI Inspection System].",
        "• Output Flow: Screening Assessment, Grad-CAM Heatmap & PDF Decision-Support Report.",
        "",
        "DFD Level 1: Functional Decomposition (5 Core Processes):",
        "• Process 1.0 (Ingestion): Cleans image & strips EXIF -> Stores in [D1: Image Cache].",
        "• Process 2.0 (Global CNN): Classifies macro texture -> Stores in [D2: Global Score].",
        "• Process 3.0 (Patch CNN): Crops native fields -> Pulls from [D3: Layout Schemas].",
        "• Process 4.0 (Forensics): Computes ELA, noise & EasyOCR text syntax.",
        "• Process 5.0 (Fusion): Pulls weights from [D4: Fusion Model] -> Emits Verdict."
    ]
    col2 = [
        "DFD Level 2: Detailed Sub-Process Decomposition:",
        "• Sub-Processes of Process 1.0 (Ingestion):",
        "  - 1.1: Strip EXIF metadata & orientation correction.",
        "  - 1.2: Check color profile (convert 4-channel CMYK to 3-channel sRGB).",
        "  - 1.3: Geometric aspect ratio matching against 10 canonical templates.",
        "• Sub-Processes of Process 2.0 (Global Analysis):",
        "  - 2.1: Resize scan to 256 and CenterCrop to 224x224.",
        "  - 2.2: Forward pass through EfficientNet-B0 backbone.",
        "  - 2.3: Hook gradients for inverse aspect-ratio Grad-CAM heatmap.",
        "• Sub-Processes of Process 3.0 & 4.0 (Local & Forensics):",
        "  - 3.1: Apply 2.0x bounding box context margin around bio-data fields.",
        "  - 3.2: Forward pass through dedicated Phase 8 patch classifier.",
        "  - 4.1: Compute ELA at quality 90; 4.2: Laplacian edge variance; 4.3: EasyOCR.",
        "• Sub-Processes of Process 5.0 (Calibrated Decision):",
        "  - 5.1: Z-score standardize 8 features; 5.2: Logistic score; 5.3: Isotonic knots."
    ]
    
    create_card_box(slide, Inches(0.6), Inches(2.25), Inches(5.9), Inches(4.4), "DFD Level 0 & Level 1 Architecture", col1, COLOR_LIGHT_BG, COLOR_BORDER)
    create_card_box(slide, Inches(6.8), Inches(2.25), Inches(5.9), Inches(4.4), "DFD Level 2 Sub-Process Decomposition", col2, COLOR_BLUE_BG, COLOR_TEAL)


def build_slide_14(slide):
    """Slide 14: Point 9 — 30-40% Coding Documentation with 4 Working Modules."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 9: 30–40% Coding Documentation with 4 Working Modules", "Review 2 Requirement #9")
    
    code1 = [
        "def parse_sidtd_bbox(bbox_raw, img_w, img_h):",
        "    if isinstance(bbox_raw, dict) and 'width' in bbox_raw:",
        "        x, y = int(bbox_raw.get('x', 0)), int(bbox_raw.get('y', 0))",
        "        w, h = int(bbox_raw.get('width', 0)), int(bbox_raw.get('height', 0))",
        "        x1, y1 = max(0, min(x, img_w - 1)), max(0, min(y, img_h - 1))",
        "        x2 = max(x1 + 1, min(x + w, img_w))",
        "        y2 = max(y1 + 1, min(y + h, img_h))",
        "        return [x1, y1, x2 - x1, y2 - y1], 'VALID_BBOX'",
        "    return [0, 0, img_w, img_h], 'FALLBACK_FULL_IMAGE'"
    ]
    code2 = [
        "def identify_template(img_w, img_h, ocr_text=''):",
        "    aspect = max(img_w, img_h) / max(min(img_w, img_h), 1)",
        "    if 1.50 <= aspect <= 1.65: # ID Card Aspect",
        "        if any(k in ocr_text for k in ['ESP', 'ESPAÑA']):",
        "            return 'esp_id'",
        "        return 'generic_id_card'",
        "    elif 1.35 <= aspect <= 1.48: # Passport Aspect",
        "        return 'generic_passport'",
        "    return 'UNKNOWN'"
    ]
    code3 = [
        "def generate_corrected_gradcam(model, tensor_224, orig_w, orig_h):",
        "    activations, gradients = model.get_activations_and_grads()",
        "    weights = torch.mean(gradients, dim=(2, 3), keepdim=True)",
        "    cam = torch.relu(torch.sum(weights * activations, dim=1)).squeeze()",
        "    cam_resized = cv2.resize(cam.cpu().numpy(), (orig_w, orig_h))",
        "    norm_cam = (cam_resized - cam_resized.min()) / \\",
        "               (cam_resized.max() - cam_resized.min() + 1e-8)",
        "    return norm_cam"
    ]
    code4 = [
        "def fuse_and_calibrate(p_glob, p_patch, ela, noise, edge, ocr):",
        "    feat = np.array([p_glob, p_patch, ela, noise, edge, ocr])",
        "    z = np.dot(FUSION_WEIGHTS, feat) + FUSION_INTERCEPT",
        "    calibrated_risk = isotonic_calibrator.predict([z])[0]",
        "    verdict = 'FORGERY_DETECTED' if calibrated_risk >= tau \\",
        "              else 'AUTHENTIC'",
        "    return verdict, calibrated_risk"
    ]
    
    create_code_card(slide, Inches(0.6), Inches(2.25), Inches(5.9), Inches(2.15), "Module 1: Coordinate Parsing & Boundary Clamping", "src/bbox_parser.py", code1)
    create_code_card(slide, Inches(6.8), Inches(2.25), Inches(5.9), Inches(2.15), "Module 2: Autonomous Zero-Hint Template Matcher", "src/template_matcher.py", code2)
    create_code_card(slide, Inches(0.6), Inches(4.5), Inches(5.9), Inches(2.15), "Module 3: Aspect-Preserving Spatial Grad-CAM", "src/gradcam_corrected.py", code3)
    create_code_card(slide, Inches(6.8), Inches(4.5), Inches(5.9), Inches(2.15), "Module 4: Calibrated Multi-Modal Fusion Engine", "src/inference_engine.py", code4)


def build_slide_15(slide):
    """Slide 15: Point 10 — Testing Plan, Metrics & 22/22 Test Suite Results."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 10: Essential Testing Identification & Verification Matrix", "Review 2 Requirement #10")
    
    headers = ["Test Suite / ID", "Test Functionality", "Input Conditions", "Expected Result & Metric", "Regression Status"]
    rows = [
        ["Phase 8 Core\n(TC-01 to 05)", "Image Ingestion & Preprocessing", "4-channel CMYK, corrupt EXIF, low resolution scans.", "Converts cleanly to sRGB; clamps coordinates inside image.", "PASS\n(5/5)"],
        ["Phase 8 Core\n(TC-06 to 10)", "Template Matcher & UNKNOWN Fallback", "10 jurisdiction schemas + blank/unsupported documents.", "Identifies schema with 100% accuracy; falls back to UNKNOWN.", "PASS\n(5/5)"],
        ["Phase 8 Core\n(TC-11 to 14)", "Dedicated Patch CNN & Fusion Model", "High-res native crops with 2.0x context expansion.", "Accuracy leaps to 91.25%; recall reaches 92.31% on fraud.", "PASS\n(4/4)"],
        ["Phase 9 Ops\n(TC-15 to 20)", "Threshold Calibration & UI Handshake", "Extreme boundary inputs (scores around 0.72 cut-point).", "Eliminates boundary false alarms; continuous score scaling.", "PASS\n(6/6)"],
        ["Phase 9 Ops\n(TC-21 to 22)", "UI Boundary, Aqua Theme & Report Export", "Single aqua palette, safe manifest checks & PDF screening export.", "Generates 2-page decision-support screening report.", "PASS\n(11/11)"],
        ["Benchmark\n(N = 320)", "Frozen Out-of-Distribution Test Set", "151 Authentic + 169 Forged identity documents.", "Accuracy: 91.88% | Precision: 95.54% | ROC-AUC: 0.9780\nMcNemar Test: p = 3.36 x 10^-6 (p < 0.001 Statistically Significant).", "VERIFIED\n(22/22 PASS)"],
    ]
    col_w = [Inches(1.8), Inches(2.6), Inches(2.8), Inches(3.6), Inches(1.4)]
    create_styled_table(slide, Inches(0.6), Inches(2.25), Inches(12.2), Inches(4.4), headers, rows, col_w)


def build_slide_16(slide):
    """Slide 16: Point 11 — Master Project Plan & Phase-Wise Roadmap."""
    clear_slide_content(slide)
    set_slide_title(slide, "Point 11: Master Project Plan & Academic Milestone Roadmap", "Review 2 Requirement #11")
    
    headers = ["Phase", "Milestone / Work Package", "Status", "Review Stage", "Key Deliverables & Scientific Outcome"]
    rows = [
        ["Phase 1", "Dataset Ingestion & Sanitization", "COMPLETED", "Review 2 Deliverable", "Cleaned 2,222 SIDTD images; CMYK conversion; identity-disjoint splitting."],
        ["Phase 2", "Global Baseline Model Training", "COMPLETED", "Review 2 Deliverable", "Trained EfficientNet-B0 (4.01M params); achieved 79.69% baseline accuracy."],
        ["Phase 3", "Explainability & Spatial Audit", "COMPLETED", "Review 2 Deliverable", "Implemented Grad-CAM; discovered and resolved aspect-ratio warp."],
        ["Phase 4", "Multi-Modal Prototype (OCR+ELA)", "COMPLETED", "Review 2 Deliverable", "Proved naive score averaging limitations; proved need for learned fusion."],
        ["Phase 5", "Native-Scale Patch Extraction", "COMPLETED", "Review 2 Deliverable", "Engineered 2.0x bounding box context cropping; solved downsampling collapse."],
        ["Phase 6", "Oracle Leakage Elimination", "COMPLETED", "Post-Review 2 Roadmap", "Sealed filename leakage; built zero-hint autonomous template matcher."],
        ["Phase 7", "Calibrated Evidence Fusion R&D", "COMPLETED", "Post-Review 2 Roadmap", "Fitted L2 logistic regression and 337-knot Isotonic probability calibrator."],
        ["Phase 8", "Definitive Remediated Pipeline", "COMPLETED", "Post-Review 2 Roadmap", "Achieved certified 91.25% accuracy leap (p < 0.001); 14/14 regression pass."],
        ["Phase 9+", "Accessible Aqua UI & Screening Report", "PROTOTYPE", "Final Stage Complete", "Single-theme aqua UI, sticky navbar, SVG branding, PDF screening report."],
    ]
    col_w = [Inches(1.1), Inches(2.8), Inches(1.5), Inches(2.0), Inches(4.8)]
    create_styled_table(slide, Inches(0.6), Inches(2.25), Inches(12.2), Inches(4.4), headers, rows, col_w)


# =============================================================================
# MAIN CONTROLLER
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Build DocVerify Review 2 PowerPoint presentation.")
    parser.add_argument(
        "--template",
        default=None,
        help="Path to base .pptx template (defaults to DOCVERIFY_PPTX_TEMPLATE or docs/templates/DocVerify_Review_2_Template.pptx).",
    )
    args = parser.parse_args()
    template_pptx = resolve_template_path(args.template)

    print("=" * 78)
    print("DocVerify AI - Review 2 Academic Presentation Builder")
    print("=" * 78)

    if not template_pptx.exists():
        print(
            f"[ERROR] Template PPTX not found: {template_pptx}\n"
            "Provide a template via --template <path> or set DOCVERIFY_PPTX_TEMPLATE."
        )
        sys.exit(1)

    print(f"[1/4] Loading template presentation: {template_pptx.name}")
    prs = pptx.Presentation(str(template_pptx))
    print(f"      Total slides in template: {len(prs.slides)}")
    
    print("[2/4] Populating Slides 3 through 16 with Review 2 content...")
    build_slide_3(prs.slides[2])   # Slide 3: Contents
    build_slide_4(prs.slides[3])   # Slide 4: Aim, Problem Statement & Objectives
    build_slide_5(prs.slides[4])   # Slide 5: Literature Review & Gap
    build_slide_6(prs.slides[5])   # Slide 6: Point 1 - User & System Requirements
    build_slide_7(prs.slides[6])   # Slide 7: Point 2 - Functional & Non-Functional
    build_slide_8(prs.slides[7])   # Slide 8: Point 3 - Structured SRS (IEEE 830)
    build_slide_9(prs.slides[8])   # Slide 9: Point 4 - Requirement Analysis & Threats
    build_slide_10(prs.slides[9])  # Slide 10: Point 5 - UML Modeling & Diagrams
    build_slide_11(prs.slides[10]) # Slide 11: Point 6 - Architecture & Algorithms
    build_slide_12(prs.slides[11]) # Slide 12: Point 7 - Component-Level Designs
    build_slide_13(prs.slides[12]) # Slide 13: Point 8 - DFD Levels 0, 1, 2
    build_slide_14(prs.slides[13]) # Slide 14: Point 9 - 30-40% Coding Documentation
    build_slide_15(prs.slides[14]) # Slide 15: Point 10 - Essential Testing Matrix
    build_slide_16(prs.slides[15]) # Slide 16: Point 11 - Project Plan & Roadmap
    
    print(f"[3/4] Saving presentation to primary target: {OUTPUT_PPTX}")
    prs.save(str(OUTPUT_PPTX))
    
    print(f"[4/4] Saving duplicate for easy access: {OUTPUT_PPTX_ALT}")
    prs.save(str(OUTPUT_PPTX_ALT))
    
    size_mb = OUTPUT_PPTX.stat().st_size / (1024 * 1024)
    print("=" * 78)
    print(f"[SUCCESS] Review 2 Academic Presentation successfully generated!")
    print(f"[METRICS] Target File: {OUTPUT_PPTX} ({size_mb:.2f} MB)")
    print("=" * 78)


if __name__ == "__main__":
    main()
