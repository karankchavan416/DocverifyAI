#!/usr/bin/env python3
"""
DocVerify - Header, Footer, and Structural HTML Components
"""

from pathlib import Path
from frontend.components.styles import TEMPLATES_DIR


def get_header_html() -> str:
    """Returns the branded application header with SVG security shield."""
    header_file = TEMPLATES_DIR / "header.html"
    if header_file.exists():
        return header_file.read_text(encoding="utf-8")
    return """
    <div class="dv-header">
        <div class="dv-brand-title">
            <span style="font-weight: 800; font-size: 1.35rem; color: #083344;">DocVerify</span>
        </div>
    </div>
    """


def get_footer_html() -> str:
    """Returns the standardized disclaimer footer."""
    footer_file = TEMPLATES_DIR / "footer.html"
    if footer_file.exists():
        return footer_file.read_text(encoding="utf-8")
    return '<div class="dv-footer">DocVerify AI Screening Prototype</div>'


def get_analysis_card_html() -> str:
    """Returns the multi-step analysis progress card."""
    analysis_file = TEMPLATES_DIR / "analysis_card.html"
    if analysis_file.exists():
        return analysis_file.read_text(encoding="utf-8")
    return '<div class="dv-analysis-card">Document Screening in Progress...</div>'
