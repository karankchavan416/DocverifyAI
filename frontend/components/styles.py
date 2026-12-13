#!/usr/bin/env python3
"""
DocVerify - Frontend Stylesheet Loader
"""

from backend.config import CSS_PATH, TEMPLATES_DIR


def get_theme_css(theme: str = "light") -> str:
    """Reads single consistent aqua palette CSS from frontend/assets/css/styles.css."""
    if not CSS_PATH.exists():
        return "<style></style>"
    css_content = CSS_PATH.read_text(encoding="utf-8")
    return f"<style>\n{css_content}\n</style>"


ENTERPRISE_CSS = get_theme_css("light")
