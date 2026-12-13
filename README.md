# DocVerify: AI-Assisted Document Screening & Forgery Detection

DocVerify is an academic research prototype and multi-modal AI screening system designed to help human reviewers detect tampering, splices, character inpainting, and micro-text anomalies in identity documents (passports, national ID cards, and internal passports).

---

## System Architecture

DocVerify combines global visual analysis, native-scale field patch inspection, pixel-level forensics, and OCR format checks to address the **micro-forgery downsampling bottleneck**, where resizing high-resolution scans to `224×224` can obscure single-character edits.

```mermaid
flowchart TD
    S1["<b>Stage 1: Image Upload &amp; Validation</b><br/>JPG, JPEG, PNG, WEBP, BMP<br/>Max size: 25 MB · Dimensions: 50–8000 px"]

    S2["<b>Stage 2: Template Identification</b><br/>10 canonical layouts · Manual override option"]

    S1 --> S2

    subgraph S3["Stage 3: Parallel Analysis &amp; Validation"]
        direction LR

        subgraph S3_BASE["Always Executed"]
            direction TB
            A["<b>A. Global Visual Analysis</b><br/>• EfficientNet-B0<br/>• Grad-CAM"]
            B["<b>B. Forensic Cues</b><br/>• ELA<br/>• Noise residual<br/>• Edge variance"]
        end

        subgraph S3_REC["Recognized Template Branch"]
            direction TB
            C["<b>C. Local Patch Inspection</b><br/>• Field-crop CNN<br/>• Native-scale inspection"]
            D["<b>D. OCR &amp; Format Checks</b><br/>• EasyOCR &amp; field regex validation<br/>• Status: Detected / No text / Partial / Unavailable"]
        end

        subgraph S3_UNK["Unknown Template Branch"]
            direction TB
            E["<b>E. Unknown Template Handling</b><br/>• Skip template-dependent patch analysis<br/>• Skip template-dependent OCR checks<br/>• Neutral missing-signal handling"]
        end
    end

    S2 --> S3_BASE
    S2 -->|"Recognized Template"| S3_REC
    S2 -->|"Unknown Template"| S3_UNK

    S4["<b>Stage 4: Evidence Fusion &amp; Calibration</b><br/>7-feature scaler · Logistic fusion · Isotonic calibrator"]

    S3_BASE --> S4
    S3_REC --> S4
    S3_UNK --> S4

    S5{"<b>Stage 5: Decision Logic / Policy Threshold</b><br/>Threshold τ"}

    S4 --> S5

    O1["<b>Template Unsupported</b><br/>Manual Review Required"]
    O2["<b>Potentially Forged</b><br/>Suspicious"]
    O3["<b>Inconclusive</b><br/>Review Required<br/>Unverified Text"]
    O4["<b>Inconclusive</b><br/>Review Required"]
    O5["<b>Consistent with Authentic Baseline</b><br/>Low Risk"]

    S5 -->|"Unknown Template"| O1
    S5 -->|"Score ≥ τ"| O2
    S5 -->|"Supported + OCR Missing / Empty / Partial"| O3
    S5 -->|"τ − 0.15 ≤ Score &lt; τ"| O4
    S5 -->|"Score &lt; τ − 0.15 AND OCR Verified"| O5

    S6["<b>Stage 6: Screening UI &amp; PDF Report</b><br/>Screening UI · 5 evidence tabs<br/>PDF Report · Optional ReportLab PDF export"]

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

## Reconciled Frozen Test Benchmark (N = 320)

The metrics below are recomputed directly from [`outputs/phase8/fusion/phase8_fusion_predictions_test.csv`](outputs/phase8/fusion/phase8_fusion_predictions_test.csv).

- **Test dataset:** 320 total samples (`151` Genuine, `169` Forged)
- **Decision boundary:** `>= τ` (implemented in [`backend/inference/engine.py`](backend/inference/engine.py))

> **Scope Note:** These figures reflect evaluation on the frozen 320-sample test split and do not represent guaranteed real-world performance across all identity documents.

### Performance Metrics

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

### Confusion Matrix (`[[TN, FP], [FN, TP]]`)

| Configuration | Confusion Matrix (`[[TN, FP], [FN, TP]]`) | TN (Genuine) | FP (False Alarm) | FN (Missed Forgery) | TP (Detected Forgery) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Phase 2 Baseline** (`p_global_fake >= 0.50`) | Not available (—) | — | — | — | — |
| **Balanced** (`>= 0.7200`) | `[[136, 15], [13, 156]]` | 136 | 15 | 13 | 156 |
| **High-Specificity** (`>= 0.8000`) | `[[148, 3], [21, 148]]` | 148 | 3 | 21 | 148 |
| **Conservative** (`>= 0.5000`) | `[[128, 23], [8, 161]]` | 128 | 23 | 8 | 161 |

### Calibration & Legacy-Metric Notes

#### A. Isotonic Score Saturation

- **Calibration file:** [`models/phase8/fusion_calibrator.joblib`](models/phase8/fusion_calibrator.joblib)
- **Calibration method:** `IsotonicRegression` (14 knots)
- **Fitting split:** 337-sample validation split
- **Test-set saturation:** On the 320-row test artifact, **254 of 320** calibrated scores saturate at exact `0` (`103`) or `1` (`151`), and **20** sit at `0.72`.
- **Interpretation:** Probability calibration is not validated for fine-grained risk estimation. The UI and PDF reports present this output as a **Fusion Screening Score** rather than a verified probability.

#### B. Legacy Figures (Historical Artifacts Only)

The following earlier figures appear only in historical artifacts and **cannot be reproduced** from [`outputs/phase8/fusion/phase8_fusion_predictions_test.csv`](outputs/phase8/fusion/phase8_fusion_predictions_test.csv). They are kept separate from the reconciled frozen test benchmark above:

| Historical Metric | Legacy Figure |
| :--- | :---: |
| **Accuracy** | 91.88% |
| **Precision** | 95.54% |
| **Recall** | 88.76% |
| **F1-Score** | 92.02% |
| **ROC-AUC** | 0.9780 |

- **Historical artifact locations:** `prototypes/standalone_ui/index.html`, `scripts/document_generation/*.py`, and older `docs/*.pdf`.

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
