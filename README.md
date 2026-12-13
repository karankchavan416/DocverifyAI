# DocVerify: AI-Assisted Document Screening & Forgery Detection

DocVerify is an academic research prototype for multi-modal identity document screening. It assists human reviewers in identifying potential tampering, splices, character inpainting, and micro-text anomalies across passports, national identity cards, and internal passports.

Conventional image classifiers often resize full document scans to `224×224` pixels, which collapses single-character edits and subtle local manipulations into sub-pixel noise. DocVerify addresses this **micro-forgery downsampling bottleneck** by combining global visual classification, native-resolution field-patch inspection, pixel-level forensic cues, and OCR format validation through a calibrated evidence-fusion pipeline and an interactive Streamlit screening interface.

---

## Key Capabilities

- **Multi-Modal Evidence Collection:** Combines global CNN classification (`EfficientNet-B0`), native-scale field-crop CNN inspection, pixel forensics (ELA, noise residuals, edge variance), and EasyOCR field syntax checks.
- **Template-Aware Safety:** Geometrically matches uploads against 10 canonical document layouts (with optional manual override) and routes unrecognized layouts (`UNKNOWN`) to manual review without guessing a template.
- **Transparent OCR State Handling:** Distinguishes `DETECTED`, `NO_TEXT_DETECTED`, `PARTIAL_FAILURE`, `SERVICE_UNAVAILABLE_OR_FAILED`, and `SKIPPED_UNSUPPORTED_TEMPLATE` so missing text is never treated as `0%` confidence or clean format evidence.
- **Configurable Risk Policies:** Supports **Balanced** (`τ = 0.7200`), **Conservative** (`τ = 0.5000`), and **High-Specificity** (`τ = 0.8000`) operating thresholds.
- **Explainable Review & Reporting:** Provides Grad-CAM visual attribution, per-field patch and OCR tables, fusion breakdowns, and optional ReportLab PDF screening report export.

---

## System Architecture

```mermaid
flowchart TD
    S1["<b>Stage 1: Image Upload &amp; Validation</b><br/>JPG, JPEG, PNG, WEBP, BMP · Max 25 MB · 50–8000 px"]
    S2["<b>Stage 2: Template Identification</b><br/>10 Canonical Layouts · Manual Override Option"]

    S1 --> S2

    subgraph S3["Stage 3: Parallel Analysis &amp; Validation"]
        direction LR

        subgraph S3_BASE["Always Executed"]
            direction TB
            A["<b>A. Global Visual Analysis</b><br/>EfficientNet-B0 · Grad-CAM"]
            B["<b>B. Forensic Cues</b><br/>ELA · Noise Residual · Edge Variance"]
        end

        subgraph S3_REC["Recognized Template"]
            direction TB
            C["<b>C. Local Patch Inspection</b><br/>Field-Crop CNN · Native Scale"]
            D["<b>D. OCR &amp; Format Checks</b><br/>EasyOCR · Regex Validation<br/>Detected / No Text / Partial / Unavailable"]
        end

        subgraph S3_UNK["Unknown Template"]
            direction TB
            E["<b>E. Unknown Template Handling</b><br/>Skip Patch Analysis<br/>Skip OCR Checks<br/>Neutral Missing-Signal Handling"]
        end
    end

    S2 --> S3_BASE
    S2 -->|"Recognized"| S3_REC
    S2 -->|"Unknown"| S3_UNK

    S4["<b>Stage 4: Evidence Fusion &amp; Calibration</b><br/>7-Feature Scaler · Logistic Fusion · Isotonic Calibrator"]

    S3_BASE --> S4
    S3_REC --> S4
    S3_UNK --> S4

    S5{"<b>Stage 5: Decision Logic /</b><br/><b>Policy Threshold (τ)</b>"}

    S4 --> S5

    O1["<b>1. Unknown Template</b><br/>Template Unsupported<br/>Manual Review Required"]
    O2["<b>2. Score ≥ τ</b><br/>Potentially Forged<br/>Suspicious"]
    O3["<b>3. Supported + OCR<br/>Missing / Empty / Partial</b><br/>Inconclusive · Review Required<br/>Unverified Text"]
    O4["<b>4. τ − 0.15 ≤ Score &lt; τ</b><br/>Inconclusive<br/>Review Required"]
    O5["<b>5. Score &lt; τ − 0.15<br/>AND OCR Verified</b><br/>Consistent with Authentic<br/>Baseline · Low Risk"]

    S5 --> O1
    S5 --> O2
    S5 --> O3
    S5 --> O4
    S5 --> O5

    S6["<b>Stage 6: Screening UI &amp; PDF Report</b><br/>Screening UI · 5 Evidence Tabs · Optional ReportLab PDF Export"]

    O1 --> S6
    O2 --> S6
    O3 --> S6
    O4 --> S6
    O5 --> S6

    classDef stageBox fill:#f8fafc,stroke:#334155,stroke-width:1.5px,color:#0f172a;
    classDef analysisBox fill:#f0f9ff,stroke:#0369a1,stroke-width:1.5px,color:#0f172a;
    classDef unknownBox fill:#fffbeb,stroke:#b45309,stroke-width:1.5px,color:#0f172a;
    classDef decisionBox fill:#f1f5f9,stroke:#1e293b,stroke-width:2px,color:#0f172a;
    classDef reviewBox fill:#fffbeb,stroke:#b45309,stroke-width:1.5px,color:#0f172a;
    classDef forgedBox fill:#fef2f2,stroke:#b91c1c,stroke-width:1.5px,color:#0f172a;
    classDef authBox fill:#f0fdf4,stroke:#15803d,stroke-width:1.5px,color:#0f172a;

    class S1,S2,S4,S6 stageBox;
    class A,B,C,D analysisBox;
    class E unknownBox;
    class S5 decisionBox;
    class O1,O3,O4 reviewBox;
    class O2 forgedBox;
    class O5 authBox;

    style S3 fill:#ffffff,stroke:#94a3b8,stroke-width:1.5px,color:#0f172a
    style S3_BASE fill:#f8fafc,stroke:#cbd5e1,stroke-width:1px,color:#334155
    style S3_REC fill:#f8fafc,stroke:#cbd5e1,stroke-width:1px,color:#334155
    style S3_UNK fill:#fffbeb,stroke:#fde68a,stroke-width:1px,color:#92400e
```

---

## Pipeline Stages

### 1. Image Upload & Validation
Validates incoming document scans before inference to enforce resource bounds and format consistency:
- **Accepted formats:** `JPG`, `JPEG`, `PNG`, `WEBP`, `BMP`
- **Size & dimension limits:** Maximum `25 MB`; image dimensions between `50×50` and `8000×8000` px
- **Normalization:** Safe RGB conversion (avoiding CMYK/alpha issues) and longest-edge downscaling capped at `3500 px` for inference

### 2. Template Identification
Determines whether the uploaded document matches a known canonical layout:
- **Geometric matcher:** Compares aspect ratio and dimensions against **10 canonical templates** ([`backend/inference/matcher.py`](backend/inference/matcher.py)), with a manual override option in the UI.
- **Explicit unknown handling:** Unrecognized or geometrically ambiguous images resolve to `UNKNOWN` rather than falling back silently to an arbitrary template.

### 3. Multi-Modal Evidence Collection
Collects complementary visual, forensic, and textual signals in parallel:
- **Global Visual Analysis (Always Run):** `EfficientNet-B0` global forgery classifier paired with spatial `Grad-CAM` / `HiRes-CAM` attribution maps.
- **Forensic Cues (Always Run):** Error Level Analysis (`ELA`), median-filter noise residual inconsistency, and Laplacian edge variance.
- **Local Patch Inspection (Recognized Templates Only):** Crops canonical document fields at native sensor scale using [`backend/inference/layouts.py`](backend/inference/layouts.py) and evaluates them with the dedicated patch CNN.
- **OCR & Format Checks (Recognized Templates Only):** Runs `EasyOCR` and field regex validation, tracking five explicit states: `DETECTED`, `NO_TEXT_DETECTED`, `PARTIAL_FAILURE`, `SERVICE_UNAVAILABLE_OR_FAILED`, and `SKIPPED_UNSUPPORTED_TEMPLATE`. Missing or skipped OCR signals are passed neutrally to fusion rather than as `0%` confidence or a clean format check.

### 4. Evidence Fusion & Decision Logic
Combines available signals and applies the selected screening policy:
- **Fusion & Calibration:** Standardizes the 7-feature vector via `fusion_scaler.joblib`, scores it with `fusion_model.joblib` (logistic regression), and maps it through `fusion_calibrator.joblib` (`IsotonicRegression`). Missing features are substituted neutrally at the scaler mean.
- **Operating Policies (`>= τ` flags potential tampering):**
  - **Balanced (Default):** `τ = 0.7200`
  - **Conservative:** `τ = 0.5000`
  - **High-Specificity:** `τ = 0.8000`

### 5. Results & PDF Report Generation
Presents screening results for human review without automated approval or rejection actions:
- **Five Evidence Tabs:** **Visual Attribution**, **Field-Level Inspection**, **Text & Typography**, **Evidence Fusion**, and **Report Export**.
- **Optional PDF Export:** Compiles a structured decision-support report via [`backend/reporting/report_generator.py`](backend/reporting/report_generator.py). Embedding the document and heatmap images is **unchecked by default** to reduce accidental exposure of personal document details.

---

## Supported Document Types

DocVerify provides canonical geometric and field-layout priors for **10 identity document templates** defined in [`frontend/components/constants.py`](frontend/components/constants.py) and [`backend/inference/layouts.py`](backend/inference/layouts.py):

| # | Template ID | Jurisdiction | Document Type |
| :-: | :--- | :--- | :--- |
| 1 | `alb_id` | Albania | National Identity Card |
| 2 | `aze_passport` | Azerbaijan | International Passport |
| 3 | `esp_id` | Spain | National Identity Card (DNI) |
| 4 | `est_id` | Estonia | National Identity Card |
| 5 | `fin_id` | Finland | National Identity Card |
| 6 | `grc_passport` | Greece | International Passport |
| 7 | `lva_passport` | Latvia | International Passport |
| 8 | `rus_internalpassport` | Russia | Internal Passport |
| 9 | `srb_passport` | Serbia | International Passport |
| 10 | `svk_id` | Slovakia | National Identity Card |

> **Template Safety:** Documents that do not match one of the 10 templates above are classified as `UNKNOWN`. Template-dependent patch and OCR checks are skipped, and the case is routed to manual review.

---

## Reconciled Frozen Test Benchmark (N = 320)

The metrics below are recomputed directly from [`outputs/phase8/fusion/phase8_fusion_predictions_test.csv`](outputs/phase8/fusion/phase8_fusion_predictions_test.csv).

- **Test dataset:** `320` total samples (`151` Genuine, `169` Forged)
- **Decision boundary:** `>= τ` (implemented in [`backend/inference/engine.py`](backend/inference/engine.py))

> **Scope Note:** These figures measure performance on the frozen 320-sample test split only and do not represent guaranteed real-world performance across all identity documents.

### A. Performance Metrics Comparison

<table>
  <thead>
    <tr>
      <th rowspan="2" align="left">Metric</th>
      <th align="center">Baseline</th>
      <th colspan="3" align="center">Phase 8 Multi-Modal Fusion Policies</th>
    </tr>
    <tr>
      <th align="center">Phase 2 Baseline<br/>(<code>p_global_fake &gt;= 0.50</code>)</th>
      <th align="center">Balanced<br/>(<code>&gt;= 0.7200</code>)</th>
      <th align="center">High-Specificity<br/>(<code>&gt;= 0.8000</code>)</th>
      <th align="center">Conservative<br/>(<code>&gt;= 0.5000</code>)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Accuracy</strong></td>
      <td align="center">79.69%</td>
      <td align="center"><strong>91.25%</strong><br/>(292/320)</td>
      <td align="center"><strong>92.50%</strong><br/>(296/320)</td>
      <td align="center">90.31%<br/>(289/320)</td>
    </tr>
    <tr>
      <td><strong>Precision</strong></td>
      <td align="center">82.91%</td>
      <td align="center"><strong>91.23%</strong><br/>(156/171)</td>
      <td align="center"><strong>98.01%</strong><br/>(148/151)</td>
      <td align="center">87.50%<br/>(161/184)</td>
    </tr>
    <tr>
      <td><strong>Recall (Tampering)</strong></td>
      <td align="center">77.51%</td>
      <td align="center"><strong>92.31%</strong><br/>(156/169)</td>
      <td align="center">87.57%<br/>(148/169)</td>
      <td align="center"><strong>95.27%</strong><br/>(161/169)</td>
    </tr>
    <tr>
      <td><strong>F1-Score</strong></td>
      <td align="center">80.12%</td>
      <td align="center"><strong>91.76%</strong></td>
      <td align="center"><strong>92.50%</strong></td>
      <td align="center">91.22%</td>
    </tr>
    <tr>
      <td><strong>ROC-AUC</strong></td>
      <td align="center">0.9112</td>
      <td align="center"><strong>0.9677</strong><br/>(raw fusion: 0.9799)</td>
      <td align="center"><strong>0.9677</strong></td>
      <td align="center"><strong>0.9677</strong></td>
    </tr>
  </tbody>
</table>

### B. Confusion Matrix Comparison (`[[TN, FP], [FN, TP]]`)

| Configuration | Threshold | Matrix (`[[TN, FP], [FN, TP]]`) | TN (Genuine) | FP (False Alarm) | FN (Missed Forgery) | TP (Detected Forgery) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Phase 2 Baseline** | `p_global_fake >= 0.50` | Not available (—) | — | — | — | — |
| **Balanced** | `>= 0.7200` | `[[136, 15], [13, 156]]` | 136 | 15 | 13 | 156 |
| **High-Specificity** | `>= 0.8000` | `[[148, 3], [21, 148]]` | 148 | 3 | 21 | 148 |
| **Conservative** | `>= 0.5000` | `[[128, 23], [8, 161]]` | 128 | 23 | 8 | 161 |

---

## Calibration & Legacy-Metric Notes

### A. Isotonic Score Saturation

| Property | Observed Value |
| :--- | :--- |
| **Calibration Artifact** | [`models/phase8/fusion_calibrator.joblib`](models/phase8/fusion_calibrator.joblib) |
| **Calibration Method** | `IsotonicRegression` (14 knots) |
| **Fitting Split** | 337-sample validation split |
| **Test-Set Saturation** | `254 / 320` calibrated scores saturate at exact `0` (`103`) or `1` (`151`); `20` sit at `0.72` |
| **Display & Interpretation** | Probability calibration is not validated for fine-grained risk estimation; the UI and PDF report label this output as a **Fusion Screening Score** rather than a verified probability |

### B. Legacy Figures (Historical Artifacts Only)

The figures below appear in historical project artifacts and **cannot be reproduced** from [`outputs/phase8/fusion/phase8_fusion_predictions_test.csv`](outputs/phase8/fusion/phase8_fusion_predictions_test.csv). They are kept separate from the reconciled frozen test benchmark:

| Accuracy | Precision | Recall | F1-Score | ROC-AUC |
| :---: | :---: | :---: | :---: | :---: |
| 91.88% | 95.54% | 88.76% | 92.02% | 0.9780 |

- **Historical artifact locations:** [`prototypes/standalone_ui/index.html`](prototypes/standalone_ui/index.html), `scripts/document_generation/*.py`, and older `docs/*.pdf`.

---

## Quick Start

### Step 1: Environment Setup

Compatible with **Python 3.10–3.13**. The pinned dependencies in [`requirements.txt`](requirements.txt) were verified on Python `3.13.15` (Windows 11 x64, CPU-only PyTorch `2.15.0`).

```bash
git clone https://github.com/karankchavan416/DocverifyAI.git
cd DocverifyAI
python -m venv .venv
```

Activate the virtual environment and install dependencies:

- **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  ```
- **Linux / macOS:**
  ```bash
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

### Step 2: Run the Live Streamlit Application

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

> **Live Application vs. Standalone Prototype:**
> - **Live Application ([`app.py`](app.py)):** Full Streamlit web application backed by the PyTorch CNNs, EasyOCR, forensic analyzers, evidence fusion, and ReportLab PDF export.
> - **Standalone UI Prototype ([`prototypes/standalone_ui/index.html`](prototypes/standalone_ui/index.html)):** A static, client-side HTML/CSS/JavaScript mockup using simulated data without a Python backend. It is not served by `app.py`.

### Step 3: Run the Test Suite

```bash
python -m unittest discover tests
```

Runs `27` unit and regression tests across [`tests/test_remediated_pipeline.py`](tests/test_remediated_pipeline.py) and [`tests/test_frontend_remediation.py`](tests/test_frontend_remediation.py), verifying unknown-template safety, distinct OCR states, upload resource limits, fusion handling, PDF report generation, and non-authoritative UI wording.

---

## Repository Structure

```text
DocverifyAi/
├── app.py                              # Main Streamlit entry point connecting backend and frontend
├── requirements.txt                    # Exact pinned Python dependencies
├── README.md                           # Project documentation, architecture, and benchmarks
├── .streamlit/
│   └── config.toml                     # Aqua theme, 25 MB upload limit, CORS and XSRF settings
├── backend/
│   ├── config.py                       # Shared paths, operational thresholds, and resource limits
│   ├── dataset.py                      # SIDTD manifest loader and path validator
│   ├── inference/
│   │   ├── engine.py                   # Global CNN, Patch CNN, Forensics, OCR, and fusion engine
│   │   ├── matcher.py                  # Conservative geometric template matcher
│   │   ├── layouts.py                  # Canonical field proportions for 10 supported templates
│   │   ├── gradcam.py                  # Spatial Grad-CAM / HiRes-CAM attribution
│   │   └── bbox.py                     # Bounding-box parser and coordinate normalizer
│   └── reporting/
│       └── report_generator.py         # ReportLab PDF screening report compiler
├── frontend/
│   ├── page.py                         # Upload validation, configuration, and screening workflow
│   ├── components/                     # UI cards, constants, layout loaders, sections, and viewer
│   └── assets/                         # CSS stylesheet and HTML header/footer/progress templates
├── models/
│   ├── phase2/best_model.pth           # Frozen EfficientNet-B0 global classifier
│   └── phase8/                         # Dedicated patch CNN, fusion scaler, model, and calibrator
├── Dataset/
│   ├── split_normal/                   # Upstream SIDTD split CSVs (3,139 manifest rows)
│   ├── template/                       # Template Images/ (2,222) and Annotations/
│   ├── train/                          # Local train split (1,565: 703 genuine, 862 forged)
│   ├── val/                            # Local validation split (337: 146 genuine, 191 forged)
│   └── test/                           # Local test split (320: 151 genuine, 169 forged)
├── outputs/
│   ├── phase8/fusion/                  # Fusion weights, thresholds, and prediction/feature CSVs
│   └── phase9/sample_reports/          # Sample generated PDF screening reports
├── prototypes/
│   ├── README.md                       # Prototype usage notes
│   └── standalone_ui/index.html        # Offline client-side HTML/CSS/JS UI mockup (simulated data)
├── scripts/
│   ├── diagnostics/                    # Baseline audit and diagnostic evaluation scripts
│   └── document_generation/            # Presentation and report generation scripts
├── src/                                # Backward-compatibility shims forwarding to backend/frontend
├── tests/
│   ├── test_remediated_pipeline.py     # Backend inference, matcher, OCR, and PDF tests
│   └── test_frontend_remediation.py    # Frontend wording, state handling, and UI tests
└── docs/                               # Project documentation, UI templates, and phase reports
```

---

## Legal & Research Disclaimer

> DocVerify is an academic research prototype for AI-assisted document screening. Outputs are decision-support indicators intended for review by a human analyst and do not constitute a legally binding certification of identity document authenticity or production-grade verification.
