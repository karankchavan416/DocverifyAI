#!/usr/bin/env python3
"""
DocVerify - Deterministic & Explainable Template Identification Engine
Author: Senior ML & Computer Vision Research Engineer

Combines geometric aspect ratio, native sensor scale, and OCR keyword anchors.
Explicit UNKNOWN state: Returns 'UNKNOWN' with safe generic fallback if distance > threshold.
"""

import re
from typing import Dict, Any, Optional, Tuple, List
from PIL import Image

from backend.inference.layouts import CANONICAL_TEMPLATE_LAYOUTS, get_template_display_name

TEMPLATE_SPECS: Dict[str, Dict[str, Any]] = {
    "alb_id": {
        "native_w": 2167, "native_h": 1360, "aspect_ratio": 1.5934,
        "doc_type": "Identity Card", "country": "Albania",
        "keywords": ["shqiperise", "leternjoftim", "republika", "albania", "alb", "shtetesia"]
    },
    "aze_passport": {
        "native_w": 2167, "native_h": 1525, "aspect_ratio": 1.4210,
        "doc_type": "Passport", "country": "Azerbaijan",
        "keywords": ["azerbaycan", "respublikasi", "pasport", "aze", "azerbaijan"]
    },
    "esp_id": {
        "native_w": 1327, "native_h": 827, "aspect_ratio": 1.6046,
        "doc_type": "Identity Card", "country": "Spain",
        "keywords": ["espana", "nacional", "identidad", "dni", "esp", "documento", "apellidos"]
    },
    "est_id": {
        "native_w": 929, "native_h": 580, "aspect_ratio": 1.6017,
        "doc_type": "Identity Card", "country": "Estonia",
        "keywords": ["eesti", "isikutunnistus", "estonia", "est", "kodakondsus", "synniaeg"]
    },
    "fin_id": {
        "native_w": 931, "native_h": 584, "aspect_ratio": 1.5942,
        "doc_type": "Identity Card", "country": "Finland",
        "keywords": ["suomi", "finland", "henkilokortti", "identitetskort", "fin", "syntymaaika"]
    },
    "grc_passport": {
        "native_w": 1136, "native_h": 803, "aspect_ratio": 1.4147,
        "doc_type": "Passport", "country": "Greece",
        "keywords": ["hellenic", "republic", "passport", "grc", "elliniki", "diamoni"]
    },
    "lva_passport": {
        "native_w": 2167, "native_h": 1521, "aspect_ratio": 1.4247,
        "doc_type": "Passport", "country": "Latvia",
        "keywords": ["latvijas", "republika", "pase", "passport", "lva", "pilsona"]
    },
    "rus_internalpassport": {
        "native_w": 1519, "native_h": 1069, "aspect_ratio": 1.4210,
        "doc_type": "Internal Passport", "country": "Russia",
        "keywords": ["паспорт", "россия", "российская", "федерация", "rus", "россии"]
    },
    "srb_passport": {
        "native_w": 2163, "native_h": 1488, "aspect_ratio": 1.4536,
        "doc_type": "Passport", "country": "Serbia",
        "keywords": ["srbija", "pasos", "passport", "srb", "република", "србија", "пасош"]
    },
    "svk_id": {
        "native_w": 1134, "native_h": 716, "aspect_ratio": 1.5838,
        "doc_type": "Identity Card", "country": "Slovakia",
        "keywords": ["slovenska", "republika", "obciansky", "preukaz", "svk", "slovakia"]
    }
}


def identify_document_template(
    img: Image.Image,
    ocr_text: Optional[str] = None,
    filename_hint: Optional[str] = None,
    max_distance_threshold: float = 0.25
) -> Dict[str, Any]:
    """
    Identifies document template using geometric aspect ratio, native sensor scale,
    and OCR keyword anchors. Never relies on filename hints.
    """
    w, h = img.size
    aspect_ratio = float(w) / max(1.0, float(h))

    # Clean OCR text for keyword anchor matching
    norm_text = ""
    if ocr_text:
        norm_text = re.sub(r"[^\w\s]", " ", str(ocr_text).lower())

    candidates: List[Tuple[float, float, float, bool, str]] = []

    for t_id, spec in TEMPLATE_SPECS.items():
        # 1. Geometric distance (normalized aspect ratio divergence)
        ref_ar = spec["aspect_ratio"]
        geom_dist = abs(aspect_ratio - ref_ar) / ref_ar

        # 2. Sensor scale factor
        ref_w = spec["native_w"]
        ref_h = spec["native_h"]
        scale_w = abs(w - ref_w) / max(ref_w, w)
        scale_h = abs(h - ref_h) / max(ref_h, h)
        scale_dist = (scale_w + scale_h) / 2.0

        # Weighted geometric metric
        total_dist = 0.70 * geom_dist + 0.30 * scale_dist

        # 3. OCR Keyword Anchors
        matching_keywords = []
        kw_hit = False
        if norm_text:
            for kw in spec.get("keywords", []):
                if re.search(r"\b" + re.escape(kw) + r"\b", norm_text):
                    matching_keywords.append(kw)

            if len(matching_keywords) >= 2:
                total_dist *= 0.20
                kw_hit = True
            elif len(matching_keywords) == 1:
                total_dist *= 0.50
                kw_hit = True

        candidates.append((total_dist, geom_dist, scale_dist, kw_hit, t_id))

    candidates.sort(key=lambda x: x[0])
    min_dist, best_geom_dist, best_scale_dist, keyword_hit_found, best_match_id = candidates[0]
    second_dist = candidates[1][0] if len(candidates) > 1 else float("inf")
    min_geom_dist = min(c[1] for c in candidates)

    # If minimum distance exceeds conservative threshold, return explicit UNKNOWN
    if min_dist > max_distance_threshold:
        return {
            "template_id": "unknown",
            "country": "Unknown",
            "doc_type": "Unknown Document",
            "display_name": "Unknown / Unsupported Template",
            "status": "UNSUPPORTED_TEMPLATE",
            "confidence": 0.0,
            "template_confidence": 0.0,
            "identification_method": "UNKNOWN_LOW_CONFIDENCE",
            "geometric_distance": float(min_dist),
            "keyword_anchored": False
        }

    # Without OCR keyword anchors, geometry alone cannot reliably distinguish
    # resized or non-native images across templates with near-identical aspect ratios.
    if not keyword_hit_found:
        is_resized_or_off_scale = best_scale_dist > 0.02
        is_off_aspect = best_geom_dist > 0.01
        is_margin_tie = (second_dist - min_dist) < 0.001
        is_size_override = best_geom_dist > (min_geom_dist + 0.002)
        if is_resized_or_off_scale or is_off_aspect or is_margin_tie or is_size_override:
            return {
                "template_id": "unknown",
                "country": "Unknown",
                "doc_type": "Unknown Document",
                "display_name": "Unknown / Unsupported Template",
                "status": "UNSUPPORTED_TEMPLATE",
                "confidence": 0.0,
                "template_confidence": 0.0,
                "identification_method": "UNKNOWN_AMBIGUOUS_GEOMETRY",
                "geometric_distance": float(min_dist),
                "keyword_anchored": False
            }

    matched_spec = TEMPLATE_SPECS[best_match_id]
    conf = max(0.0, min(1.0, 1.0 - (min_dist / max_distance_threshold)))
    display_name = get_template_display_name(best_match_id)
    method_str = "OCR_KEYWORD_ANCHOR" if keyword_hit_found else "GEOMETRIC_ASPECT_RATIO"

    return {
        "template_id": best_match_id,
        "country": matched_spec["country"],
        "doc_type": matched_spec["doc_type"],
        "display_name": display_name,
        "status": "MATCHED",
        "confidence": float(conf),
        "template_confidence": float(conf),
        "identification_method": method_str,
        "geometric_distance": float(min_dist),
        "keyword_anchored": keyword_hit_found
    }
