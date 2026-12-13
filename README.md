# DocVerify: AI-Based Document Verification and Forgery Detection System

DocVerify is a research-grade, multi-modal AI system engineered to detect manipulations, splices, character inpainting, and micro-text tampering in national identity documents (passports, national ID cards, driver licenses) across diverse jurisdictions.

---

## 🌟 System Architecture & Research Innovations

The system resolves the fundamental **micro-forgery downsampling bottleneck** (where downsampling high-resolution identity cards to standard 224×224 CNN resolution collapses single-character manipulations to sub-pixel noise) through multi-modal evidence fusion:

```
                      Uploaded Document Image (JPG / JPEG / PNG / WEBP / BMP)
                                             │
                                             ▼
                             [Step 1: Image Standardization]
                             • Pillow safe RGB conversion (strips CMYK shortcut)
                             • Resource checks: min 50x50, max 8000x8000 (auto-scaled to 3500px)
                             • Upload size guard: max 25 MB
                                             │
                                             ▼
                          [Step 2: Template Identification]
                          • Geometric aspect ratio matching against 10 canonical templates
                          • Explicit unsupported template detection (no silent fallback to alb_id)
                                             │
                   ┌─────────────────────────┴─────────────────────────┐
                   ▼                                                   ▼
     [Branch A: Macro Visual Stream]                    [Branch B: Micro Local Stream]
     • Resize (256) -> CenterCrop (224)                 • Canonical layout prior crops (x2.5 window)
     • EfficientNet-B0 Global Classifier                • Dedicated Patch Classifier (Phase 8)
     • Grad-CAM & HiRes-CAM Heatmaps                    • Native sensor scale texture analysis
     • Signal: P_global (forgery prob)                  • Skipped safely if template is UNKNOWN
                   │                                                   │
                   └─────────────────────────┬─────────────────────────┘
                                             │
                   ┌─────────────────────────┴─────────────────────────┐
                   ▼                                                   ▼
     [Branch C: Forensic Anomaly Stream]                [Branch D: Semantic OCR Stream]
     • Error Level Analysis (ELA, Q=90)                 • Contrast enhancement & upscale (h >= 48px)
     • Spatial quadrant inconsistency                   • EasyOCR text extraction per canonical zone
     • Median filter noise residual variance            • Alphanumeric & date syntactic regex audit
     • Laplacian high-pass edge energy                  • Signals: OCR confidence & Format anomaly
     • Signals: ELA incon, Noise incon, Edge var        • Missing OCR handled as neutral evidence (conf=0.0)
                   │                                                   │
                   └─────────────────────────┬─────────────────────────┘
                                             │
                                             ▼
                       [Step 3: Calibrated Multi-Modal Evidence Fusion]
                       • 7-dimensional feature vector:
                         [P_global, P_patch, ELA_incon, Noise_incon, Edge_var, OCR_conf, Anomaly]
                       • Standardized via empirical validation-derived scaler
                       • Regularized logistic regression combination (w_1 ... w_7)
                       • Neutral substitution for missing features (population mean)
                                             │
                                             ▼
                    [Step 4: Operational Decision Logic]
                    • Evaluates calibrated score against operational thresholds:
                      - Balanced Risk Policy (Default, tau = 0.7200)
                      - Conservative Screening Policy (tau = 0.5000)
                      - High-Specificity Screening Policy (tau = 0.8000)
                    • Boundary convention: P_calib >= tau flags potential tampering
                    • Multi-tiered risk mapping:
                      - Unknown Template -> TEMPLATE UNSUPPORTED / MANUAL REVIEW REQUIRED
                      - Supported template with missing/partial/empty OCR -> INCONCLUSIVE / REVIEW REQUIRED
                      - P_calib >= tau -> POTENTIALLY FORGED / SUSPICIOUS (High Risk)
                      - (tau - 0.15) <= P_calib < tau -> INCONCLUSIVE / REVIEW REQUIRED (Medium Risk)
                      - P_calib < (tau - 0.15) and OCR verified -> VERIFIED GENUINE / AUTHENTIC (Low Risk)
                                             │
                                             ▼
                      [Step 5: Explainability & Decision Support Export]
                      • Grad-CAM / HiRes-CAM attention overlay backprojected to native scan
                      • Field-by-field OCR & patch score ledger
                      • ReportLab automated PDF decision-support screening report export
```

---

## 📋 Supported Document Types

DocVerify provides canonical geometric and layout priors for **10 verified document types**:

1. `alb_id`: Republic of Albania National Identity Card
2. `aze_passport`: Republic of Azerbaijan Passport
3. `esp_id`: Kingdom of Spain National Identity Document (DNI)
4. `est_id`: Republic of Estonia Identity Card
5. `fin_id`: Republic of Finland Identity Card
6. `grc_passport`: Hellenic Republic (Greece) Passport
7. `lva_passport`: Republic of Latvia Passport
8. `rus_internalpassport`: Russian Federation Internal Passport
9. `srb_passport`: Republic of Serbia Passport
10. `svk_id`: Slovak Republic National Identity Card

> **Note on Template Safety:** Documents not matching one of the 10 canonical templates (such as Slovak Passports or unrecognized credentials) are identified as `UNKNOWN`. In this event, DocVerify deliberately bypasses layout-dependent patch and OCR inspections and flags the document for manual review rather than erroneously applying an arbitrary layout.

---

## 📊 Reconciled Frozen Test Benchmark (N=320)

Recomputed directly from `outputs/phase8/fusion/phase8_fusion_predictions_test.csv` ($N=320$: 151 Genuine, 169 Forged) using the unified `>=` decision boundary (matching `pred_balanced = (calibrated_fusion_prob >= 0.72)` and `backend/inference/engine.py`):

| Evaluation Metric | Phase 2 Baseline (`p_global_fake >= 0.50`) | Phase 8 Calibrated Fusion (`>= 0.7200`) | Strict Operating Point (`>= 0.8000`) | Conservative Operating Point (`>= 0.5000`) |
| :--- | :---: | :---: | :---: | :---: |
| **Accuracy** | 79.69% | **91.25%** (292/320) | **92.50%** (296/320) | 90.31% (289/320) |
| **Precision** | 82.91% | **91.23%** (156/171) | **98.01%** (148/151) | 87.50% (161/184) |
| **Recall (Tampering)** | 77.51% | **92.31%** (156/169) | **87.57%** (148/169) | 95.27% (161/169) |
| **F1-Score** | 80.12% | **91.76%** | **92.50%** | 91.22% |
| **ROC-AUC** | 0.9112 | **0.9677** (raw fusion: 0.9799) | **0.9677** | **0.9677** |
| **Confusion Matrix `[[TN, FP], [FN, TP]]`** | — | `[[136, 15], [13, 156]]` | `[[148, 3], [21, 148]]` | `[[128, 23], [8, 161]]` |

> **Calibration & Stale-Claim Notes:**
> - **Isotonic Score Saturation:** `models/phase8/fusion_calibrator.joblib` is a 14-knot `IsotonicRegression` fitted on the 337-sample validation split (`outputs/phase8/fusion/validation_features.csv`). On the 320-row test artifact, **254 of 320** calibrated scores saturate at exact `0.0` (103) or `1.0` (151), and **20** samples sit at exact `0.72`. This step-function clamping lowers calibrated ROC-AUC from `0.9799` (raw fusion) to `0.9677` and means calibrated scores should be interpreted alongside the raw evidence signals rather than as smooth fine-grained probabilities.
> - **Unverified Legacy Figures:** Earlier figures (`91.88%` accuracy, `95.54%` precision, `88.76%` recall, `92.02%` F1, `0.9780` ROC-AUC) still appear in static/historical artifacts (`prototypes/standalone_ui/index.html`, `scripts/document_generation/*.py`, and pre-existing `docs/*.pdf`) and **cannot be reproduced** from `outputs/phase8/fusion/phase8_fusion_predictions_test.csv` under `>= 0.72` or `> 0.72`. Those legacy figures are treated as unverified and not representative of live app results.

---

## 🚀 Quick Start Guide

### 1. Requirements & Environment
The project is compatible with **Python 3.10 to 3.13** (validated in Python 3.13.15).

```bash
git clone https://github.com/DocVerify/DocVerify.git
cd DocVerify
pip install -r requirements.txt
```

### 2. Launch the Interactive Web Application
```bash
streamlit run app.py
```
Open `http://localhost:8501` in your browser.

### 3. Run the Automated Test Suite & Regression Checks
The regression test suites verify backend remediation (unknown template fallbacks, missing OCR handling, upload resource bounds, HTML filename sanitization, Slovak passport omission, stale result cache invalidation, fusion dimension guarantees) and frontend remediation (single aqua palette, non-authoritative wording, explicit PDF generation, and distinct OCR states):

```bash
# Run all unit and regression test suites (27 test methods)
python -m unittest discover tests
```

---

## 📁 Repository Structure

```
DocverifyAi/
├── app.py                                 # Concise application entry point connecting backend & frontend
├── requirements.txt                       # Python dependency specifications
├── README.md                              # Project overview, architecture, and run instructions
├── .streamlit/
│   └── config.toml                        # Aqua theme, 25 MB upload limit, CORS & XSRF enabled
├── backend/                               # Core backend services, config, inference & reporting
│   ├── __init__.py
│   ├── config.py                          # Shared project-root paths, thresholds & resource limits
│   ├── dataset.py                         # Safe SIDTD manifest loader & path existence validator
│   ├── inference/                         # Model loading, inference, Grad-CAM, matching & bbox
│   │   ├── __init__.py
│   │   ├── engine.py                      # Multi-modal CNN + Patch + Forensic + OCR inference engine
│   │   ├── matcher.py                     # Deterministic geometric & keyword template matcher
│   │   ├── layouts.py                     # Canonical layout proportions for 10 document types
│   │   ├── gradcam.py                     # Mathematically corrected spatial Grad-CAM / HiRes-CAM
│   │   └── bbox.py                        # Bounding box parser and coordinate normalizer
│   └── reporting/                         # Forensic PDF screening report generation
│       ├── __init__.py
│       └── report_generator.py            # ReportLab automated PDF decision-support report compiler
├── frontend/                              # Streamlit UI orchestration, components & assets
│   ├── __init__.py
│   ├── page.py                            # Main page intake, validation & screening flow
│   ├── components/                        # Modular UI cards, constants, styles, sections & viewer
│   │   ├── __init__.py
│   │   ├── cards.py                       # Verdict, preview, metric, field & calibration HTML cards
│   │   ├── constants.py                   # Supported document labels & policy choices
│   │   ├── layout.py                      # Header, footer & analysis progress HTML loaders
│   │   ├── sections.py                    # Metric strip, evidence tabs & technical details UI
│   │   ├── styles.py                      # Single aqua stylesheet loader
│   │   └── viewer.py                      # Grad-CAM heatmap overlay helper
│   └── assets/                            # Single source of truth for CSS & HTML templates
│       ├── css/styles.css                 # Accessible single-theme Aqua design system
│       └── templates/                     # Header, footer, and analysis progress HTML templates
├── models/                                # Trained model checkpoints and calibrators only
│   ├── phase2/best_model.pth              # Frozen EfficientNet-B0 global baseline checkpoint
│   └── phase8/
│       ├── dedicated_patch_model.pth      # Dedicated native-resolution local patch classifier
│       ├── fusion_calibrator.joblib       # Isotonic probability calibrator
│       ├── fusion_model.joblib            # Logistic regression fusion model
│       └── fusion_scaler.joblib           # Feature standardizer for fusion inputs
├── Dataset/                               # Dataset splits, templates, annotations & manifests
│   ├── split_normal/                      # Upstream SIDTD split CSVs (train/val/test)
│   ├── template/                          # Template images & VIA annotations (Images/, Annotations/)
│   ├── train/                             # Local training split (genuine/, forged/)
│   ├── val/                               # Local validation split (genuine/, forged/)
│   └── test/                              # Local test split (genuine/, forged/)
├── outputs/                               # Fusion artifacts & generated screening reports
│   ├── phase8/fusion/                     # fusion_weights.json, operational_thresholds.json, CSVs
│   └── phase9/sample_reports/             # Generated PDF screening reports
├── prototypes/                            # Standalone offline demonstration UI
│   ├── README.md                          # Prototype usage notes
│   └── standalone_ui/index.html           # Client-side HTML5/Tailwind demonstration UI
├── scripts/
│   └── document_generation/               # PDF and presentation report generation scripts
├── src/                                   # Thin backward-compatibility shims forwarding to backend/frontend
├── tests/                                 # Automated unit and regression test suite
│   ├── test_remediated_pipeline.py        # Pipeline remediation and regression tests
│   └── test_frontend_remediation.py       # Frontend palette, wording, and UI behavior tests
└── docs/                                  # Project documentation, handbook, slides & phase reports
```

### Dataset & Manifest Layout Notes
- **Trained Model Artifacts (`models/` & `outputs/phase8/fusion/`)**: Loaded dynamically via `backend/config.py` (`PHASE2_MODEL_PATH`, `PATCH_MODEL_PATH`, `FUSION_CALIBRATOR_PATH`, `FUSION_WEIGHTS_PATH`, `OPERATIONAL_THRESHOLDS_PATH`).
- **Dataset Layout (`Dataset/`)**: Local split folders contain **2,222** images total: `Dataset/train/` (**1,565**: 703 genuine, 862 forged), `Dataset/val/` (**337**: 146 genuine, 191 forged), and `Dataset/test/` (**320**: 151 genuine, 169 forged). `Dataset/template/Images/` also holds **2,222** images (`1,000` reals, `1,222` fakes) alongside `Dataset/template/Annotations/`.
- **Upstream SIDTD Manifests (`Dataset/split_normal/`)**: `train_split_SIDTD.csv` (2,511 rows), `val_split_SIDTD.csv` (313 rows), and `test_split_SIDTD.csv` (315 rows) total **3,139** rows using the upstream SIDTD prefix `templates/Images/{reals,fakes}/...` (plural `templates/`). With upstream-prefix mapping (`templates/` → `template/`), **1,000** rows resolve locally (811 train, 96 val, 93 test) and **2,139** are missing (1,700 train, 217 val, 222 test). Note that the local `Dataset/test/` folder (320 images) is distinct from the upstream `test_split_SIDTD.csv` manifest (315 rows). Original CSVs and dataset images are preserved unmodified, and `backend/dataset.py` reports missing paths explicitly.

---

## ⚖️ Legal & Compliance Disclaimer

DocVerify is an academic research prototype and AI-assisted screening system. It is designed to assist human compliance analysts and document examiners by flagging anomalies and calculating risk scores. It does not constitute a legally binding certification of identity document authenticity.
