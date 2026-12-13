# DocVerify AI
### AI-Assisted Document Screening & Forgery Detection

DocVerify AI is a multimodal academic research prototype designed to assist human reviewers in identifying suspicious alterations in identity documents. It combines global visual classification, native-scale field-patch inspection, OCR format validation, and image forensics to flag potential tampering and generate structured screening reports.

---

## Key Features

- **Global Visual Analysis:** Evaluates full-document visual consistency using an `EfficientNet-B0` classifier.
- **Local Patch Inspection:** Inspects canonical document fields at native sensor resolution to detect localized character or region edits.
- **OCR & Field-Format Validation:** Extracts text with `EasyOCR`, validates field syntax with regular expressions, and tracks explicit OCR execution states.
- **Image Forensic Analysis:** Computes Error Level Analysis (`ELA`), noise residual inconsistency, and edge variance cues.
- **Evidence Fusion & Risk Screening:** Combines multimodal signals through a feature scaler, logistic fusion model, and isotonic calibrator against configurable risk policies.
- **Visual Explainability:** Overlays `Grad-CAM` / `HiRes-CAM` attribution heatmaps onto the uploaded document.
- **Interactive Screening UI:** Summarizes verdicts, field-level findings, text integrity, and fusion breakdowns in a Streamlit interface.
- **PDF Forensic Report Export:** Generates downloadable decision-support reports with `ReportLab`.

---

## System Architecture

```mermaid
flowchart LR
    S1["1. Document Upload<br/>& Validation"] --> S2["2. Template<br/>Identification"]

    subgraph S3["3. Parallel Evidence Collection"]
        direction TB
        A["Global Visual Analysis<br/>(EfficientNet-B0)"]
        B["Image Forensic Analysis<br/>(ELA, Noise, Edge Variance)"]
        C["Local Patch Inspection<br/>(Field-Crop CNN)"]
        D["OCR & Field Validation<br/>(EasyOCR + Regex)"]
        E["Unknown Template Fallback<br/>(Skip Patch & OCR)"]
    end

    S2 --> A
    S2 --> B
    S2 -->|"Recognized"| C
    S2 -->|"Recognized"| D
    S2 -->|"Unknown"| E

    A --> S4["4. Evidence Fusion<br/>& Calibration"]
    B --> S4
    C --> S4
    D --> S4
    E --> S4

    S4 --> S5{"5. Risk-Based<br/>Decision Logic"}
    S5 --> S6["6. Screening Results<br/>& PDF Report"]

    classDef stage fill:#f8fafc,stroke:#334155,stroke-width:1.5px,color:#0f172a;
    classDef stream fill:#f0f9ff,stroke:#0369a1,stroke-width:1.5px,color:#0f172a;
    classDef fallback fill:#fffbeb,stroke:#b45309,stroke-width:1.5px,color:#0f172a;
    classDef decision fill:#f1f5f9,stroke:#1e293b,stroke-width:1.5px,color:#0f172a;

    class S1,S2,S4,S6 stage;
    class A,B,C,D stream;
    class E fallback;
    class S5 decision;

    style S3 fill:#ffffff,stroke:#cbd5e1,stroke-width:1.5px,color:#0f172a
```

---

## How DocVerify AI Works

1. **Image Preprocessing:** Validates uploaded files (`JPG`, `JPEG`, `PNG`, `WEBP`, `BMP`) up to `25 MB` and `50–8000 px`, converts them safely to RGB, and caps inference resolution at `3500 px` on the longest edge.
2. **Template Identification:** Matches image geometry against 10 canonical layouts (or uses a manual override). Unrecognized or ambiguous geometries are labeled `UNKNOWN` instead of falling back silently to a default template.
3. **Global CNN Analysis:** Runs a frozen `EfficientNet-B0` classifier on the full document image and computes `Grad-CAM` / `HiRes-CAM` visual attribution maps.
4. **Local Patch Analysis:** For recognized templates, crops canonical field regions at native resolution and scores each patch with a dedicated patch CNN. Skipped for `UNKNOWN` templates.
5. **OCR & Text Validation:** For recognized templates, runs `EasyOCR` on field crops and checks syntax with regex patterns, tracking `DETECTED`, `NO_TEXT_DETECTED`, `PARTIAL_FAILURE`, `SERVICE_UNAVAILABLE_OR_FAILED`, and `SKIPPED_UNSUPPORTED_TEMPLATE` distinctly.
6. **Forensic Feature Extraction:** Measures `ELA` quadrant inconsistency, median-filter noise residual inconsistency, and Laplacian edge variance across the document image.
7. **Evidence Fusion:** Standardizes the 7-feature vector (`fusion_scaler.joblib`), computes a fused score (`fusion_model.joblib`), and applies isotonic calibration (`fusion_calibrator.joblib`). Missing signals are substituted neutrally rather than treated as `0%` confidence or clean format checks.
8. **Risk-Based Decision:** Evaluates the fusion screening score against the selected policy threshold (`Balanced: 0.7200`, `Conservative: 0.5000`, `High-Specificity: 0.8000`), routing `UNKNOWN` templates and unverified-text cases to manual review.
9. **Report Generation:** Displays five interactive evidence tabs in Streamlit and optionally exports a `ReportLab` PDF screening report (image embedding is unchecked by default).

---

## Technology Stack

| Component | Technology | Role in DocVerify AI |
| :--- | :--- | :--- |
| Language | Python (`3.10–3.13`) | Core runtime and pipeline orchestration |
| Deep Learning | PyTorch | Model execution for global and patch CNNs |
| Global Backbone | EfficientNet-B0 (`torchvision`) | Full-document visual forgery classification |
| Image Processing | OpenCV (`opencv-python-headless`) | Heatmap overlays and image transformations |
| Text Extraction | EasyOCR | Field-level optical character recognition |
| Web Interface | Streamlit | Interactive screening UI and workflow state |
| PDF Reporting | ReportLab | Automated decision-support PDF generation |
| Numerical & Tabular | NumPy, Pandas | Array operations and feature/benchmark handling |
| Fusion & Calibration | Scikit-learn | Feature scaling, logistic fusion, and isotonic calibration |

---

## Supported Documents

DocVerify AI includes canonical geometric and field-layout definitions for **10 identity document templates** (`frontend/components/constants.py` and `backend/inference/layouts.py`):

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

---

## Benchmark Results

Evaluated on the frozen SIDTD test benchmark (`N = 320`: `151` genuine documents, `169` forged documents) from `outputs/phase8/fusion/phase8_fusion_predictions_test.csv` using the `>= τ` decision rule.

| Metric | Phase 2 Baseline | Balanced | High-Specificity | Conservative |
| :--- | :---: | :---: | :---: | :---: |
| **Accuracy** | 79.69% | 91.25% | 92.50% | 90.31% |
| **Precision** | 82.91% | 91.23% | 98.01% | 87.50% |
| **Recall (Tampering)** | 77.51% | 92.31% | 87.57% | 95.27% |
| **F1-Score** | 80.12% | 91.76% | 92.50% | 91.22% |
| **ROC-AUC** | 0.9112 | 0.9677 | 0.9677 | 0.9677 |

- **Balanced (`τ = 0.7200`):** Default screening policy balancing tampering detection and false alarms.
- **High-Specificity (`τ = 0.8000`):** Prioritizes precision to reduce false alarms on genuine documents.
- **Conservative (`τ = 0.5000`):** Prioritizes tampering recall to flag more borderline cases for review.

> These metrics are specific to the frozen SIDTD test benchmark and do not guarantee real-world performance. In addition, the active `IsotonicRegression` calibrator saturates most test scores at `0` or `1`, so the UI reports the output as a **Fusion Screening Score** rather than a validated probability.

---

## Installation and Running Instructions

All model checkpoints and fusion artifacts required for inference are included in `models/` and `outputs/phase8/fusion/`. The pinned dependencies in `requirements.txt` were verified on **Python 3.13.15 (Windows 11 x64, CPU-only PyTorch `2.15.0`)**; a GPU is not required. On first run, `EasyOCR` downloads its English recognition weights automatically if not already cached.

**1. Clone the repository**

```bash
git clone https://github.com/karankchavan416/DocverifyAI.git
cd DocverifyAI
```

**2. Create a virtual environment**

```powershell
python -m venv .venv
```

**3. Activate the environment**

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, allow it for the current session only and retry activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

*(On Linux/macOS, run `source .venv/bin/activate`.)*

**4. Install dependencies**

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

**5. Run the application**

```powershell
streamlit run app.py
```

**6. Open in the browser**

```text
http://localhost:8501
```

*(Note: `prototypes/standalone_ui/index.html` is a separate static HTML/CSS/JS design mockup using simulated data and is not connected to the Python backend.)*

---

## Running Tests

```bash
python -m unittest discover tests
```

Runs `27` unit and regression tests in `tests/test_remediated_pipeline.py` and `tests/test_frontend_remediation.py`, covering template matching safety, distinct OCR states, upload limits, evidence fusion, PDF report generation, and non-authoritative UI wording.

---

## Repository Structure

```text
DocverifyAI/
├── app.py              # Main Streamlit application entry point
├── backend/            # Configuration, dataset loader, inference engine, and PDF reporting
├── frontend/           # Streamlit UI pages, components, styles, and HTML templates
├── models/             # Trained Global CNN, Patch CNN, scaler, fusion model, and calibrator
├── Dataset/            # SIDTD split CSVs, canonical templates, and train/val/test splits
├── outputs/            # Fusion weights, thresholds, prediction CSVs, and sample PDF reports
├── prototypes/         # Standalone offline HTML/CSS/JS UI mockup (simulated data)
├── scripts/            # Diagnostic audit and document/presentation generation scripts
├── tests/              # Automated backend and frontend regression test suites
├── docs/               # Project documentation, UI templates, and phase reports
├── requirements.txt    # Pinned Python dependencies
└── README.md           # Project overview and usage documentation
```

---

## Limitations and Research Disclaimer

- **Academic Research Prototype:** Built for research and educational evaluation; not a legally authoritative identity verification service.
- **No Real-World Guarantee:** Frozen SIDTD benchmark metrics do not guarantee accuracy on unseen document types, capture conditions, or production traffic.
- **Human Review Required:** Screening scores and visual heatmaps are decision-support indicators that require verification by a human reviewer.
- **Unsupported Templates:** Documents outside the 10 canonical templates skip patch and OCR inspection and are routed to manual review.
- **Input Sensitivity:** Low resolution, glare, heavy compression, or motion blur can degrade OCR extraction and forensic cues.

---

## Future Improvements

- Expand canonical layout coverage beyond the current 10 identity document templates.
- Re-fit and validate probability calibration on an independent calibration split using cross-fitted predictions.
- Evaluate generalization across broader capture devices, lighting conditions, and synthetic forgery techniques.

authoe : karan
