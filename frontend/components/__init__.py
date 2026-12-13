"""DocVerify Frontend UI Components Package."""

from frontend.components.constants import (
    DOCUMENT_TYPE_CHOICES,
    POLICY_CHOICES,
    resolve_document_display_label,
)
from frontend.components.styles import (
    get_theme_css,
    ENTERPRISE_CSS,
    CSS_PATH,
    TEMPLATES_DIR,
)
from frontend.components.layout import (
    get_header_html,
    get_footer_html,
    get_analysis_card_html,
)
from frontend.components.cards import (
    get_preview_card_html,
    get_verdict_card_html,
    get_metric_tile_html,
    get_field_card_html,
    get_calibration_card_html,
)
from frontend.components.viewer import overlay_cam_map
from frontend.components.sections import (
    render_evidence_summary_metrics,
    render_visual_attribution_tab,
    render_field_inspection_tab,
    render_ocr_integrity_tab,
    render_evidence_fusion_tab,
    render_report_export_tab,
    render_technical_details_expander,
)

__all__ = [
    "DOCUMENT_TYPE_CHOICES",
    "POLICY_CHOICES",
    "resolve_document_display_label",
    "get_theme_css",
    "ENTERPRISE_CSS",
    "CSS_PATH",
    "TEMPLATES_DIR",
    "get_header_html",
    "get_footer_html",
    "get_analysis_card_html",
    "get_preview_card_html",
    "get_verdict_card_html",
    "get_metric_tile_html",
    "get_field_card_html",
    "get_calibration_card_html",
    "overlay_cam_map",
    "render_evidence_summary_metrics",
    "render_visual_attribution_tab",
    "render_field_inspection_tab",
    "render_ocr_integrity_tab",
    "render_evidence_fusion_tab",
    "render_report_export_tab",
    "render_technical_details_expander",
]
