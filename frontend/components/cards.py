#!/usr/bin/env python3
"""
DocVerify - Verification Assessment, Preview, and Metric Cards
"""

from typing import Dict, Any, Optional
import html
import math


def _safe_float(val: Any, min_val: Optional[float] = None, max_val: Optional[float] = None) -> Optional[float]:
    """Returns a finite float within [min_val, max_val], or None if missing/invalid."""
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num):
        return None
    if min_val is not None and num < min_val:
        return None
    if max_val is not None and num > max_val:
        return None
    return num


def _clean_html(raw: str) -> str:
    """Strips leading indentation and blank lines so CommonMark never parses HTML as code blocks."""
    return "\n".join(line.lstrip() for line in raw.splitlines() if line.strip())


def get_preview_card_html(
    file_name: str,
    width: int,
    height: int,
    detected_label: str,
    source_format: Optional[str] = None,
    processing_mode: str = "Processed as RGB",
) -> str:
    """Generates the metadata card for ingested documents with clean SVG icon."""
    safe_file_name = html.escape(str(file_name))
    safe_detected_label = html.escape(str(detected_label))
    safe_source_format = html.escape(str(source_format)) if source_format else "Unknown"
    safe_processing_mode = html.escape(str(processing_mode)) if processing_mode else "Processed as RGB"
    return _clean_html(f"""
    <div class="dv-preview-card">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; flex-wrap:wrap; gap:6px;">
            <div class="dv-card-title" style="margin:0;">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align: -2px; margin-right: 6px;"><rect x="3" y="4" width="18" height="16" rx="2"></rect><line x1="7" y1="8" x2="17" y2="8"></line><line x1="7" y1="12" x2="17" y2="12"></line><line x1="7" y1="16" x2="12" y2="16"></line></svg>
                Document preview
            </div>
            <div style="font-size:0.75rem; color:var(--dv-success-text); font-weight:700;">Image ready for screening</div>
        </div>
        <div class="dv-meta-bar">
            <div class="dv-meta-item"><span>File:</span> <span class="dv-meta-val"><code>{safe_file_name}</code></span></div>
            <div class="dv-meta-item"><span>Dimensions:</span> <span class="dv-meta-val">{width} × {height} px</span></div>
            <div class="dv-meta-item"><span>Source Format:</span> <span class="dv-meta-val">{safe_source_format}</span></div>
            <div class="dv-meta-item"><span>Processing:</span> <span class="dv-meta-val">{safe_processing_mode}</span></div>
            <div class="dv-meta-item"><span>Layout Target:</span> <span class="dv-meta-val">{safe_detected_label}</span></div>
        </div>
    </div>
    """)


from frontend.components.constants import resolve_document_display_label


def get_verdict_card_html(result: Dict[str, Any]) -> str:
    """Generates the high-visibility screening assessment card from actual inference results."""
    verdict_str = str(result.get("verdict", "UNKNOWN")).upper()
    risk_level_str = str(result.get("risk_level", "MEDIUM RISK")).upper()
    tpl_id = result.get("template_id")
    is_supported = bool(
        result.get("template_supported", result.get("is_known_template", False))
        and tpl_id is not None
        and str(tpl_id).upper() != "UNKNOWN"
    )

    raw_calib = _safe_float(result.get("calibrated_forgery_probability"), 0.0, 1.0)
    calib_prob = raw_calib * 100.0 if raw_calib is not None else None
    score_display_str = f"{calib_prob:.1f}%" if calib_prob is not None else "Unavailable"
    bar_width = calib_prob if calib_prob is not None else 0.0

    raw_risk_score = _safe_float(result.get("risk_score"), 0.0, 100.0)
    risk_sub_html = (
        f'<div class="dv-verdict-score-sub">Risk Index: {raw_risk_score:.1f}/100</div>'
        if raw_risk_score is not None
        else '<div class="dv-verdict-score-sub">Risk Index: Unavailable</div>'
    )

    raw_policy = result.get("operational_policy")
    policy_name = html.escape(str(raw_policy)) if raw_policy else "Unknown Policy"
    raw_thresh = _safe_float(result.get("threshold_applied"), 0.0, 1.0)
    thresh_str = f"Threshold {raw_thresh * 100.0:.0f}%" if raw_thresh is not None else "Threshold Unavailable"
    tpl_line = (
        f'<div class="dv-verdict-meta">Template: {html.escape(resolve_document_display_label(str(tpl_id)))}</div>'
        if tpl_id is not None
        else '<div class="dv-verdict-meta">Template: Unknown</div>'
    )

    # Check inconclusive / unsupported / manual-review states FIRST so they never collapse into low-risk
    if (
        not is_supported
        or "UNSUPPORTED" in verdict_str
        or "INCONCLUSIVE" in verdict_str
        or "MANUAL REVIEW" in verdict_str
        or "MEDIUM" in risk_level_str
    ):
        card_class = "dv-verdict-med"
        badge_text = "SCREENING ASSESSMENT · REVIEW RECOMMENDED"
        headline = "Screening Assessment: The result is inconclusive (Review Recommended)"
        desc = (
            "Some evidence could not be confirmed or falls within the review band. "
            "Review the supporting signals below; this screening result supports human judgment and does not certify identity."
        )
        icon_svg = """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>"""
    elif "FORGED" in verdict_str or "SUSPICIOUS" in verdict_str or "HIGH" in risk_level_str:
        card_class = "dv-verdict-high"
        badge_text = "SCREENING ASSESSMENT · POTENTIAL TAMPERING FLAGGED"
        headline = "Screening Assessment: Potential Tampering Flagged"
        desc = (
            "The screening pipeline flagged potential localized tampering, text anomalies, or compression inconsistencies. "
            "Review the evidence below before making a human decision; this is not a legal identity determination."
        )
        icon_svg = """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#dc2626" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>"""
    elif "AUTHENTIC" in verdict_str or "GENUINE" in verdict_str or "LOW" in risk_level_str:
        card_class = "dv-verdict-low"
        badge_text = "SCREENING ASSESSMENT · LOW SUSPICION"
        headline = "Screening Assessment: Consistent with Authentic Baseline"
        desc = (
            "Available visual, typography, and forensic signals are consistent with the authentic baseline. "
            "This unvalidated screening result supports human review and is not a legally binding identity certification."
        )
        icon_svg = """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#059669" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path><polyline points="9 12 11 14 15 10"></polyline></svg>"""
    else:
        card_class = "dv-verdict-med"
        badge_text = "SCREENING ASSESSMENT · REVIEW RECOMMENDED"
        headline = "Screening Assessment: Review Recommended"
        desc = (
            "Forensic signals require secondary inspection by a human reviewer. "
            "Automated screening supports analyst judgment and does not certify document authenticity."
        )
        icon_svg = """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#d97706" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>"""

    return _clean_html(f"""
    <div class="dv-verdict {card_class}">
        <div style="display: flex; gap: 14px; align-items: flex-start; flex: 1 1 340px;">
            <div style="margin-top: 2px; padding: 10px; background: rgba(8,51,68,0.06); border-radius: 10px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;">
                {icon_svg}
            </div>
            <div>
                <div class="dv-verdict-badge">{badge_text}</div>
                <div class="dv-verdict-title">{headline}</div>
                <div class="dv-verdict-desc">{desc}</div>
                {tpl_line}
            </div>
        </div>
        <div class="dv-verdict-score-box">
            <div class="dv-verdict-score-val">{score_display_str}</div>
            <div class="dv-verdict-score-label">Fusion Screening Score</div>
            <div class="dv-verdict-progress-track">
                <div class="dv-verdict-progress-fill" style="width: {bar_width:.1f}%;"></div>
            </div>
            <div class="dv-verdict-score-sub">{policy_name} &middot; {thresh_str}</div>
            {risk_sub_html}
        </div>
    </div>
    """)


def get_metric_tile_html(label: str, value: str, note: str, sub_status: str = "") -> str:
    """Generates an individual evidence metric tile with responsive value font sizing and clear spacing."""
    sub_span = (
        f'<span style="display:inline-block; margin-left:6px; font-size:0.75rem; font-weight:700; color:var(--dv-text-secondary);">({sub_status})</span>'
        if sub_status
        else ""
    )
    val_style = 'font-size: 0.925rem; line-height: 1.3;' if len(value) > 12 else 'font-size: 1.15rem; line-height: 1.25;'
    return _clean_html(f"""
    <div class="dv-metric-tile">
        <div class="dv-metric-label">{label}</div>
        <div class="dv-metric-value" style="{val_style}">{value}{sub_span}</div>
        <div class="dv-metric-note">{note}</div>
    </div>
    """)


def get_field_card_html(field_lbl: str, prob_fake: Optional[float]) -> str:
    """Generates a field inspection card header with safe unavailable handling."""
    safe_field_lbl = html.escape(str(field_lbl))
    valid_prob = _safe_float(prob_fake, 0.0, 1.0)
    if valid_prob is None:
        badge_class = "dv-field-badge-low"
        risk_tag = "Unavailable"
    elif valid_prob >= 0.50:
        badge_class = "dv-field-badge-high"
        risk_tag = "Elevated Signal (Display)"
    else:
        badge_class = "dv-field-badge-low"
        risk_tag = "No Elevated Signal"
    return _clean_html(f"""
    <div class="dv-field-card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div class="dv-field-name">{safe_field_lbl}</div>
            <span class="{badge_class}">{risk_tag}</span>
        </div>
    </div>
    """)


def get_calibration_card_html(
    calib_prob: Optional[float],
    thresh_applied: Optional[float],
    policy_name: Optional[str],
    risk_score: Optional[float] = None,
) -> str:
    """Generates the fusion screening score display card with calibration disclaimer and tradeoff explanation."""
    valid_score = _safe_float(calib_prob, 0.0, 100.0)
    valid_thresh = _safe_float(thresh_applied, 0.0, 100.0)
    valid_risk = _safe_float(risk_score, 0.0, 100.0)
    safe_policy = html.escape(str(policy_name)) if policy_name else "Unknown Policy"
    score_str = f"{valid_score:.1f}%" if valid_score is not None else "Unavailable"
    thresh_str = f"{valid_thresh:.1f}%" if valid_thresh is not None else "Unavailable"
    score_note = f" (Continuous Screening Risk Index: <b>{valid_risk:.1f}/100</b>)" if valid_risk is not None else " (Continuous Screening Risk Index: <b>Unavailable</b>)"
    return _clean_html(f"""
    <div class="dv-calibration-card">
        <div class="dv-calibration-label">Fusion Screening Score</div>
        <div class="dv-calibration-value">{score_str}</div>
        <div class="dv-calibration-note">
            Evaluated under <b>{safe_policy}</b> (Decision Cutoff: <b>{thresh_str}</b>){score_note}. Probability calibration has not been validated; this score is not a verified probability of forgery.
        </div>
    </div>
    <div class="dv-decision-rule">
        <b>Policy & Decision Tradeoffs:</b> Decision thresholds guide automated risk tiering. Lower thresholds flag more documents—including genuine ones—for secondary inspection to minimize missed tampering, while higher thresholds reduce review volume but may allow subtle manipulations to pass undetected. Automated screening scores are unvalidated decision-support screening indicators and do not guarantee verification outcomes.
    </div>
    """)
