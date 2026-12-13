"""DocVerify Inference Package."""
from backend.inference.layouts import CANONICAL_TEMPLATE_LAYOUTS, get_template_display_name
from backend.inference.matcher import identify_document_template
from backend.inference.engine import DocVerifyInferenceEngine

__all__ = [
    "CANONICAL_TEMPLATE_LAYOUTS",
    "get_template_display_name",
    "identify_document_template",
    "DocVerifyInferenceEngine",
]
