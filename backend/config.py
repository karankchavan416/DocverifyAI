#!/usr/bin/env python3
"""
DocVerify - Centralized Project Configuration & Path Manager
Author: Senior ML, Computer Vision & Full-Stack AI Research Engineer

Provides unified, dynamic path resolution, model checkpoints, threshold constants,
template parameters, and logging configurations across all modules.
Eliminates hardcoded filesystem paths.
"""

import os
from pathlib import Path
import logging

# Dynamically locate project root (2 levels up from backend/config.py)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Frontend and Asset Paths
FRONTEND_DIR = PROJECT_ROOT / "frontend"
ASSETS_DIR = FRONTEND_DIR / "assets"
CSS_PATH = ASSETS_DIR / "css" / "styles.css"
TEMPLATES_DIR = ASSETS_DIR / "templates"

# Dataset paths
DATASET_DIR = PROJECT_ROOT / "Dataset"
TEMPLATE_DIR = DATASET_DIR / "template"
IMAGES_DIR = TEMPLATE_DIR / "Images"
ANNOTATIONS_DIR = TEMPLATE_DIR / "Annotations"
SPLIT_MANIFESTS_DIR = DATASET_DIR / "split_normal"

# Outputs and reports paths
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
SAMPLE_REPORTS_DIR = OUTPUTS_DIR / "phase9" / "sample_reports"

# Phase directories
PHASE1_OUTPUTS = OUTPUTS_DIR / "dataset_audit"
PHASE2_OUTPUTS = OUTPUTS_DIR / "phase2"
PHASE3_OUTPUTS = OUTPUTS_DIR / "phase3"
PHASE4_OUTPUTS = OUTPUTS_DIR / "phase4"
PHASE5_OUTPUTS = OUTPUTS_DIR / "phase5"
PHASE6_OUTPUTS = OUTPUTS_DIR / "phase6"

# Model paths
MODELS_DIR = PROJECT_ROOT / "models"
PHASE2_MODEL_PATH = MODELS_DIR / "phase2" / "best_model.pth"
PHASE8_MODELS_DIR = MODELS_DIR / "phase8"
PATCH_MODEL_PATH = PHASE8_MODELS_DIR / "dedicated_patch_model.pth"
FUSION_CALIBRATOR_PATH = PHASE8_MODELS_DIR / "fusion_calibrator.joblib"
FUSION_MODEL_PATH = PHASE8_MODELS_DIR / "fusion_model.joblib"
FUSION_SCALER_PATH = PHASE8_MODELS_DIR / "fusion_scaler.joblib"

# Phase 8 Fusion Artifact Paths
PHASE8_OUTPUTS = OUTPUTS_DIR / "phase8"
PHASE8_FUSION_DIR = PHASE8_OUTPUTS / "fusion"
FUSION_WEIGHTS_PATH = PHASE8_FUSION_DIR / "fusion_weights.json"
OPERATIONAL_THRESHOLDS_PATH = PHASE8_FUSION_DIR / "operational_thresholds.json"
FUSION_CONFIG_PATH = PHASE8_FUSION_DIR / "fusion_config.json"

# Operational Threshold Constants
BALANCED_THRESHOLD = 0.7200
CONSERVATIVE_THRESHOLD = 0.5000
STRICT_THRESHOLD = 0.8000

# Upload & Dimension Resource Limits
MAX_UPLOAD_SIZE_MB = 25
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
MIN_IMAGE_DIM = 50
MAX_IMAGE_DIM = 8000
MAX_INFERENCE_PIXELS = 3500

# Random Seeds
RANDOM_SEED = 42

# Image Processing Standards
TARGET_IMAGE_SIZE = (224, 224)
HIGH_RES_SIZE = (384, 384)
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


# Logging Configuration
def setup_logger(name: str = "DocVerify", log_file: Path = None, level=logging.INFO) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(level)
        formatter = logging.Formatter(
            "[%(asctime)s] [%(name)s] [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        
        # Stream handler
        ch = logging.StreamHandler()
        ch.setFormatter(formatter)
        logger.addHandler(ch)
        
        # File handler if specified
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            fh = logging.FileHandler(str(log_file), encoding="utf-8")
            fh.setFormatter(formatter)
            logger.addHandler(fh)
            
    return logger
