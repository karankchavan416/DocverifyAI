#!/usr/bin/env python3
"""
DocVerify — AI-Assisted Document Screening & Forgery Detection
Main Streamlit Application Entry Point

Connects:
  - backend.config: shared project paths, thresholds, and resource limits
  - backend.inference.engine: multi-modal CNN + Patch + Forensic + OCR inference
  - backend.reporting.report_generator: PDF screening report compiler
  - frontend.page: Streamlit UI layout, controls, and screening workflow
"""

import sys
from pathlib import Path
import streamlit as st

# Ensure project root is on sys.path for clean package imports
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import (
    PHASE2_MODEL_PATH,
    PATCH_MODEL_PATH,
    FUSION_WEIGHTS_PATH,
    OPERATIONAL_THRESHOLDS_PATH,
    FUSION_CALIBRATOR_PATH,
    SAMPLE_REPORTS_DIR,
    setup_logger,
)
from backend.inference.engine import DocVerifyInferenceEngine
from backend.reporting.report_generator import generate_verification_report
from frontend.page import render_docverify_page

logger = setup_logger("DocVerify.App")


@st.cache_resource(show_spinner="Initializing DocVerify multi-modal inference engine...")
def load_backend_engine() -> DocVerifyInferenceEngine:
    """Loads and caches the trained Global CNN, Patch CNN, Fusion Calibrator, and OCR reader."""
    return DocVerifyInferenceEngine(
        global_model_path=PHASE2_MODEL_PATH,
        patch_model_path=PATCH_MODEL_PATH,
        fusion_weights_path=FUSION_WEIGHTS_PATH,
        thresholds_path=OPERATIONAL_THRESHOLDS_PATH,
        calibrator_path=FUSION_CALIBRATOR_PATH,
        enable_ocr=True,
    )


def main() -> None:
    """Configures the Streamlit page and launches the DocVerify screening UI."""
    try:
        st.set_page_config(
            page_title="DocVerify — Document Screening & Forgery Detection",
            page_icon="https://cdn-icons-png.flaticon.com/512/9422/9422896.png",
            layout="wide",
            initial_sidebar_state="collapsed",
        )
    except Exception as exc:
        logger.exception("Failed to configure Streamlit page: %s", exc)
        raise

    render_docverify_page(
        engine_loader=load_backend_engine,
        report_generator=generate_verification_report,
        reports_dir=SAMPLE_REPORTS_DIR,
    )


if __name__ == "__main__":
    main()
