#!/usr/bin/env python3
"""
DocVerify - Frontend UI Constants & Mappings
"""

from typing import List, Tuple, Dict

DOCUMENT_TYPE_CHOICES: List[Tuple[str, str]] = [
    ("auto", "Automatic Detection (AI Layout Matcher)"),
    ("alb_id", "Albania — National Identity Card"),
    ("aze_passport", "Azerbaijan — International Passport"),
    ("esp_id", "Spain — National Identity Card (DNI)"),
    ("est_id", "Estonia — National Identity Card"),
    ("fin_id", "Finland — National Identity Card"),
    ("grc_passport", "Greece — International Passport"),
    ("lva_passport", "Latvia — International Passport"),
    ("rus_internalpassport", "Russia — Internal Passport"),
    ("srb_passport", "Serbia — International Passport"),
    ("svk_id", "Slovakia — National Identity Card")
]

POLICY_CHOICES: List[Tuple[str, str, str]] = [
    (
        "balanced",
        "Balanced Risk Policy (Default)",
        "Balanced tradeoff between fraud capture and false alarms (Threshold: 72%)."
    ),
    (
        "conservative",
        "Conservative Screening Policy",
        "Lower decision threshold (50%). Flags more suspicious documents for manual review to minimize missed tampering, but increases review volume for genuine documents."
    ),
    (
        "strict",
        "High-Specificity Screening Policy",
        "Higher decision threshold (80%). Prioritizes automated throughput and fewer false alarms on genuine documents, but carries a higher risk of missing subtle tampering."
    )
]


def resolve_document_display_label(template_id: str) -> str:
    """Returns clean, human-friendly document type name without technical IDs."""
    mapping = {
        "alb_id": "Albania — National Identity Card",
        "aze_passport": "Azerbaijan — International Passport",
        "esp_id": "Spain — National Identity Card",
        "est_id": "Estonia — National Identity Card",
        "fin_id": "Finland — National Identity Card",
        "grc_passport": "Greece — International Passport",
        "lva_passport": "Latvia — International Passport",
        "rus_internalpassport": "Russia — Internal Passport",
        "srb_passport": "Serbia — International Passport",
        "svk_id": "Slovakia — National Identity Card",
    }
    tid = str(template_id).lower()
    if tid in ("unknown", "unsupported", "none"):
        return "Unknown / Unsupported Template"
    return mapping.get(tid, "Unknown / Unsupported Template")
