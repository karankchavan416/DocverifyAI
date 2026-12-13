# DocVerify: AI-Assisted Document Screening & Forgery Detection

DocVerify is an academic research prototype and multi-modal AI screening system designed to help human reviewers detect tampering, splices, character inpainting, and micro-text anomalies in identity documents (passports, national ID cards, and internal passports).

---

## System Architecture

DocVerify combines global visual analysis, native-scale field patch inspection, pixel-level forensics, and OCR format checks to address the **micro-forgery downsampling bottleneck**, where resizing high-resolution scans to `224×224` can obscure single-character edits.

```mermaid
flowchart TD
    A["1. Image Upload & Validation<br/>JPG, JPEG, PNG, WEBP, BMP · ≤ 25 MB · 50–8000 px"] --> B["2. Template Identification<br/>10 canonical layouts or manual override"]

    B --> C1["Global Visual Analysis<br/>EfficientNet-B0 + Grad-CAM"]
    B --> C2["Forensic Cues<br/>ELA, noise residual, edge variance"]

    B -->|Recognized template| C3["Local Patch Inspection<br/>Field-crop CNN at native scale"]
    B -->|Recognized template| C4["OCR & Format Checks<br/>EasyOCR + field regex validation"]

    B -->|UNKNOWN template| D1["Skip template-dependent<br/>patch & OCR checks"]

    C1 --> E["4. Evidence Fusion & Calibration<br/>7-feature scaler + logistic fusion + isotonic calibrator"]
    C2 --> E
    C3 --> E
    C4 -->|Detected / No text / Partial / Unavailable| E
    D1 -->|Neutral missing-signal handling| E

    E --> F{"Decision Logic<br/>Policy threshold τ"}
    F -->|UNKNOWN template| G1["Template Unsupported<br/>Manual Review Required"]
    F -->|Score ≥ τ| G2["Potentially Forged<br/>Suspicious"]
    F -->|Supported + OCR missing/empty/partial| G3["Inconclusive<br/>Review Required (Unverified Text)"]
    F -->|τ − 0.15 ≤ Score < τ| G4["Inconclusive<br/>Review Required"]
    F -->|Score < τ − 0.15 & OCR verified| G5["Consistent with Authentic<br/>Baseline (Low Risk)"]

    G1 --> H["5. Screening UI & PDF Report<br/>5 evidence tabs + optional ReportLab PDF export"]
    G2 --> H
    G3 --> H
    G4 --> H
    G5 --> H
```

### Pipeline Stages

1. **Image Upload & Validation:** Validates file format, `25 MB` size limit, and `50×50` to `8000×8000` px dimensions, normalizing images safely to RGB and capping inference resolution at `3500 px` on the longest edge.
2. **Template Identification:** Matches image geometry against 10 canonical templates (or uses a user-selected manual override). Unrecognized or ambiguous dimensions resolve explicitly to `UNKNOWN` rather than falling back silently to a default template.
3. **Multi-Modal Evidence Collection:**
   - **Global Visual & Forensic Cues** always run on valid uploads.
   - **Local Patch & OCR Checks** run only on recognized templates and are skipped when the template is `UNKNOWN`.
   - **Distinct OCR States:** Tracks `DETECTED`, `NO_TEXT_DETECTED`, `PARTIAL_FAILURE`, `SERVICE_UNAVAILABLE_OR_FAILED`, and `SKIPPED_UNSUPPORTED_TEMPLATE` separately. Missing or empty OCR is passed neutrally to fusion rather than as `0%` confidence or a clean format check.
4. **Evidence Fusion & Decision Logic:** Combines all available signals via a standardized 7-feature logistic fusion model and isotonic calibrator, then evaluates the score against the selected risk policy:
   - **Balanced (Default):** `τ = 0.7200`
   - **Conservative:** `τ = 0.5000`
   - **High-Specificity (Strict):** `τ = 0.8000`
5. **Results & PDF Report Generation:** Displays the screening verdict, evidence summary tiles, and 5 interactive review tabs (**Visual Attribution**, **Field-Level Inspection**, **Text & Typography**, **Evidence Fusion**, and **Report Export**) with optional ReportLab PDF generation (document/heatmap image embedding is unchecked by default to protect sensitive text).

---

## Supported Document Types

DocVerify includes canonical geometric and layout priors for **10 identity document templates**:

| Template ID | Document Type |
| :--- | :--- |
| `alb_id` | Albania — National Identity Card |
| `aze_passport` | Azerbaijan — International Passport |
| `esp_id` | Spain — National Identity Card (DNI) |
| `est_id` | Estonia — National Identity Card |
| `fin_id` | Finland — National Identity Card |
| `grc_passport` | Greece — International Passport |
| `lva_passport` | Latvia — International Passport |
| `rus_internalpassport` | Russia — Internal Passport |
| `srb_passport` | Serbia — International Passport |
| `svk_id` | Slovakia — National Identity Card |

> **Template Safety:** Documents that do not match one of the 10 canonical templates are flagged as `UNKNOWN`. Layout-dependent patch and OCR checks are skipped, and the document is routed to manual review.

---

## Reconciled Frozen Test Benchmark (`N = 320`)

The metrics below are recomputed directly from [`outputs/phase8/fusion/phase8_fusion_predictions_test.csv`](outputs/phase8/fusion/phase8_fusion_predictions_test.csv) (`N = 320`: 151 genuine, 169 forged) using the `>= τ` decision boundary implemented in [`backend/inference/engine.py`](backend/inference/engine.py).

| Metric | Phase 2 Baseline (`p_global_fake >= 0.50`) | Balanced (`>= 0.7200`) | High-Specificity (`>= 0.8000`) | Conservative (`>= 0.5000`) |
| :--- | :---: | :---: | :---: | :---: |
| **Accuracy** | 79.69% | **91.25%** (292/320) | **92.50%** (296/320) | 90.31% (289/320) |
| **Precision** | 82.91% | **91.23%** (156/171) | **98.01%** (148/151) | 87.50% (161/184) |
| **Recall (Tampering)** | 77.51% | **92.31%** (156/169) | **87.57%** (148/169) | 95.27% (161/169) |
| **F1-Score** | 80.12% | **91.76%** | **92.50%** | 91.22% |
| **ROC-AUC** | 0.9112 | **0.9677** (raw fusion: `0.9799`) | **0.9677** | **0.9677** |
| **Confusion Matrix `[[TN, FP], [FN, TP]]`** | — | `[[136, 15], [13, 156]]` | `[[148, 3], [21, 148]]` | `[[128, 23], [8, 161]]` |

> **Calibration & Legacy-Metric Notes:**
> - **Isotonic Score Saturation:** [`models/phase8/fusion_calibrator.joblib`](models/phase8/fusion_calibrator.joblib) is a 14-knot `IsotonicRegression` fitted on the 337-sample validation split. On the 320-row test artifact, **254 of 320** calibrated scores saturate at exact `0.0` (103) or `1.0` (151), and **20** sit at `0.72`. Probability calibration is not validated for fine-grained risk estimation; the UI and PDF reports present this output as a **Fusion Screening Score** rather than a verified probability.
> - **Legacy Figures:** Earlier figures (`91.88%` accuracy, `95.54%` precision, `88.76%` recall, `92.02%` F1, `0.9780` ROC-AUC) appear in historical artifacts (`prototypes/standalone_ui/index.html`, `scripts/document_generation/*.py`, and older `docs/*.pdf`) and cannot be reproduced from `phase8_fusion_predictions_test.csv`.

---

## Quick Start

### 1. Environment Setup

Compatible with **Python 3.10–3.13** (pinned dependencies in [`requirements.txt`](requirements.txt) were verified on Python 3.13.15, Windows 11 x64, CPU-only PyTorch `2.15.0`).

```bash
git clone https://github.com/karankchavan416/DocverifyAI.git
cd DocverifyAI
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run the Live Streamlit Application

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

> **Live App vs. Standalone Prototype:**
> - **Live Application ([`app.py`](app.py)):** Full Streamlit web app backed by the PyTorch CNNs, EasyOCR, forensic analyzers, evidence fusion, and ReportLab PDF export.
> - **Standalone UI Prototype ([`prototypes/standalone_ui/index.html`](prototypes/standalone_ui/index.html)):** A static, client-side HTML/CSS/JS design mockup using simulated data without a Python backend. It is not served by `app.py`.

### 3. Run the Test Suite

```bash
python -m unittest discover tests
```

Verifies backend pipeline remediation and frontend behavior (`27` unit and regression tests across [`tests/test_remediated_pipeline.py`](tests/test_remediated_pipeline.py) and [`tests/test_frontend_remediation.py`](tests/test_frontend_remediation.py)).

---

## Repository Structure

```text
DocverifyAi/
├── app.py                          # Streamlit entry point wiring backend and frontend
├── requirements.txt                # Pinned Python dependencies
├── README.md                       # Project overview, architecture, and usage
├── .streamlit/
│   └── config.toml                 # Streamlit Aqua theme, 25 MB upload limit, CORS/XSRF
├── backend/
│   ├── config.py                   # Paths, thresholds, and upload/image resource limits
│   ├── dataset.py                  # SIDTD manifest loader and path validator
│   ├── inference/
│   │   ├── engine.py               # Global CNN, Patch CNN, Forensics, OCR & fusion engine
│   │   ├── matcher.py              # Conservative geometric template matcher
│   │   ├── layouts.py              # Canonical field layouts for 10 supported templates
│   │   ├── gradcam.py              # Spatial Grad-CAM / HiRes-CAM attribution
│   │   └── bbox.py                 # Bounding-box parsing and normalization
│   └── reporting/
│       └── report_generator.py     # ReportLab PDF screening report generator
├── frontend/
│   ├── page.py                     # Intake, validation, configuration & screening flow
│   ├── components/                 # Modular UI cards, sections, styles & heatmap viewer
│   └── assets/                     # CSS stylesheet and HTML header/footer/progress templates
├── models/
│   ├── phase2/best_model.pth       # Frozen EfficientNet-B0 global classifier
│   └── phase8/                     # Patch classifier, fusion scaler, model & calibrator
├── Dataset/
│   ├── split_normal/               # Upstream SIDTD split CSVs (3,139 total manifest rows)
│   ├── template/                   # Template Images/ (2,222) and Annotations/
│   ├── train/                      # Local train split (1,565: 703 genuine, 862 forged)
│   ├── val/                        # Local val split (337: 146 genuine, 191 forged)
│   └── test/                       # Local test split (320: 151 genuine, 169 forged)
├── outputs/
│   ├── diagnostics/                # Baseline audit scripts/outputs
│   ├── phase8/fusion/              # Fusion weights, thresholds & test/val prediction CSVs
│   └── phase9/sample_reports/      # Generated PDF screening reports
├── prototypes/
│   ├── README.md                   # Prototype notes
│   └── standalone_ui/index.html    # Offline client-side UI mockup (simulated data)
├── scripts/
│   ├── diagnostics/                # Evaluation and baseline audit scripts
│   └── document_generation/        # Presentation and report generation scripts
├── src/                            # Backward-compatibility shims forwarding to backend/frontend
├── tests/
│   ├── test_remediated_pipeline.py # Backend inference, matcher, OCR & PDF tests
│   └── test_frontend_remediation.py# Frontend wording, states, and UI tests
└── docs/                           # Project documentation, UI templates & phase reports
```

---

## Legal & Research Disclaimer

DocVerify is an academic research prototype for AI-assisted document screening. Outputs are decision-support indicators intended for review by a human analyst and do not constitute a legally binding certification of identity document authenticity or production-grade verification.
