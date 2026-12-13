#!/usr/bin/env python3
"""
DocVerify - Modular Result & Evidence UI Sections
"""

from typing import Dict, Any, Callable, Optional
from pathlib import Path
import html

import streamlit as st
import pandas as pd

from frontend.components.constants import resolve_document_display_label
from frontend.components.viewer import overlay_cam_map
from frontend.components.cards import (
    _safe_float,
    get_metric_tile_html,
    get_field_card_html,
    get_calibration_card_html,
)


def _extract_detected_ocr_records(result: Dict[str, Any]):
    """Extracts OCR records that actually contain detected text."""
    ocr_records = result.get("ocr_findings", [])
    return [
        item for item in ocr_records
        if item.get("text_detected", bool(str(item.get("text", "")).strip()))
    ]


def _build_ocr_display_rows(detected_records):
    """Builds OCR inspection table rows displaying the full extracted OCR text."""
    rows = []
    for item in detected_records:
        is_anom = bool(item.get("is_anomaly", False))
        status_str = "Format Discrepancy" if is_anom else "Valid Format"
        raw_txt = str(item.get("text", "")).strip()
        disp_txt = raw_txt if raw_txt else "[Empty / Unreadable]"
        conf_raw = _safe_float(item.get("confidence"), 0.0, 1.0)
        conf_str = f"{round(conf_raw * 100, 1)}%" if conf_raw is not None else "Unavailable"
        rows.append({
            "Field": str(item.get("field_name", "N/A")).replace("_", " ").title(),
            "Expected Format": str(item.get("field_type", "Text")).title(),
            "Extracted Content": disp_txt,
            "Recognition Confidence": conf_str,
            "Format Status": status_str,
        })
    return rows


def render_evidence_summary_metrics(result: Dict[str, Any]) -> None:
    """Renders the 5-column evidence summary metric strip with distinct available/skipped/unavailable/empty states."""
    detected_id = result.get("template_id", "unknown")
    is_known = bool(
        result.get("template_supported", result.get("is_known_template", False))
        and str(detected_id).upper() != "UNKNOWN"
    )
    detected_records = _extract_detected_ocr_records(result)
    evidence = result.get("evidence", {})
    raw_ocr_c = evidence.get("ocr_confidence")
    ocr_avail = bool(evidence.get("ocr_available", False))

    st.markdown(
        '<div class="dv-evidence-header">'
        '<div class="dv-evidence-title">Evidence summary</div>'
        '<div class="dv-evidence-note">Signals are supporting evidence for human review, not proof</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        doc_display = resolve_document_display_label(detected_id)
        if is_known:
            st.markdown(
                get_metric_tile_html("Document Type", doc_display, "Layout Identified"),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                get_metric_tile_html(
                    "Document Type",
                    doc_display,
                    "Unsupported template — manual review recommended",
                    sub_status="Unknown",
                ),
                unsafe_allow_html=True,
            )

    with m2:
        raw_p_glob = _safe_float(evidence.get("p_global_fake"), 0.0, 1.0)
        if raw_p_glob is None:
            st.markdown(
                get_metric_tile_html("Visual Analysis", "Unavailable", "Global model score missing", sub_status="Unavailable"),
                unsafe_allow_html=True,
            )
        else:
            p_glob = raw_p_glob * 100.0
            glob_status = "Elevated (Display)" if p_glob >= 60 else ("Moderate (Display)" if p_glob >= 40 else "Low (Display)")
            st.markdown(
                get_metric_tile_html("Visual Analysis", f"{p_glob:.1f}%", "Global Model Score (Uncalibrated)", sub_status=glob_status),
                unsafe_allow_html=True,
            )

    with m3:
        raw_p_patch = _safe_float(evidence.get("p_patch_fake"), 0.0, 1.0)
        if not is_known:
            st.markdown(
                get_metric_tile_html("Field Inspection", "Skipped", "Unsupported template", sub_status="Skipped"),
                unsafe_allow_html=True,
            )
        elif raw_p_patch is None:
            st.markdown(
                get_metric_tile_html("Field Inspection", "Unavailable", "Patch model score missing", sub_status="Unavailable"),
                unsafe_allow_html=True,
            )
        else:
            p_patch = raw_p_patch * 100.0
            patch_status = "Elevated (Display)" if p_patch >= 50 else "No Elevated Signal"
            st.markdown(
                get_metric_tile_html("Field Inspection", f"{p_patch:.1f}%", "Patch Model Score (Uncalibrated)", sub_status=patch_status),
                unsafe_allow_html=True,
            )

    with m4:
        ocr_status = str(evidence.get("ocr_status", "")).upper()
        if not is_known or ocr_status == "SKIPPED_UNSUPPORTED_TEMPLATE":
            st.markdown(
                get_metric_tile_html("Text & Typography", "Skipped", "Unsupported template", sub_status="Skipped"),
                unsafe_allow_html=True,
            )
        elif ocr_status == "PARTIAL_FAILURE":
            st.markdown(
                get_metric_tile_html("Text & Typography", "Partial Failure", "Some fields failed OCR", sub_status="Partial"),
                unsafe_allow_html=True,
            )
        elif not ocr_avail or ocr_status == "SERVICE_UNAVAILABLE_OR_FAILED":
            st.markdown(
                get_metric_tile_html("Text & Typography", "Unavailable", "OCR service unavailable", sub_status="Unavailable"),
                unsafe_allow_html=True,
            )
        elif not detected_records or ocr_status == "NO_TEXT_DETECTED":
            st.markdown(
                get_metric_tile_html("Text & Typography", "No text detected", "Scanned expected fields", sub_status="Empty"),
                unsafe_allow_html=True,
            )
        elif raw_ocr_c is None:
            st.markdown(
                get_metric_tile_html("Text & Typography", "Available", "Text extracted", sub_status="Available"),
                unsafe_allow_html=True,
            )
        else:
            ocr_c = float(raw_ocr_c) * 100
            txt_status = "Good" if ocr_c >= 70 else "Fair"
            st.markdown(
                get_metric_tile_html("Text & Typography", f"{ocr_c:.1f}%", "Character Recognition", sub_status=txt_status),
                unsafe_allow_html=True,
            )

    with m5:
        forensics = evidence.get("forensic_cues") or {}
        ela_raw = _safe_float(forensics.get("ela_inconsistency"), 0.0)
        noise_raw = _safe_float(forensics.get("noise_inconsistency"), 0.0)
        edge_raw = _safe_float(forensics.get("edge_variance"), 0.0)

        present_flags = []
        missing_names = []

        if ela_raw is not None:
            present_flags.append(ela_raw >= 0.35)
        else:
            missing_names.append("ELA")

        if noise_raw is not None:
            present_flags.append(noise_raw >= 25.0)
        else:
            missing_names.append("Noise")

        if edge_raw is not None:
            present_flags.append(edge_raw > 8000.0 or edge_raw < 200.0)
        else:
            missing_names.append("Edges")

        if not present_flags:
            st.markdown(
                get_metric_tile_html("Forensic Cues", "Unavailable", "Forensic metrics missing", sub_status="Unavailable"),
                unsafe_allow_html=True,
            )
        elif missing_names:
            cue_flags = sum(present_flags)
            if cue_flags == 0:
                forensic_status = "Consistent (Display)"
            elif cue_flags == 1:
                forensic_status = "Mild Anomaly (Display)"
            else:
                forensic_status = "Inconsistent (Display)"

            st.markdown(
                get_metric_tile_html(
                    "Forensic Cues",
                    forensic_status,
                    f"Partial · Missing: {', '.join(missing_names)}",
                    sub_status=f"Partial ({len(present_flags)}/3)",
                ),
                unsafe_allow_html=True,
            )
        else:
            cue_flags = sum(present_flags)
            if cue_flags == 0:
                forensic_status, cue_sub = "Consistent (Display)", "Uniform Cues"
            elif cue_flags == 1:
                forensic_status, cue_sub = "Mild Anomaly (Display)", "Single Cue"
            else:
                forensic_status, cue_sub = "Inconsistent (Display)", "Multi-Cue"

            st.markdown(
                get_metric_tile_html("Forensic Cues", forensic_status, "Display-only · ELA, Noise & Edges", sub_status=cue_sub),
                unsafe_allow_html=True,
            )


def render_visual_attribution_tab(result: Dict[str, Any]) -> None:
    """Renders Tab 1: Visual Explainability (Grad-CAM)."""
    st.markdown("#### Visual Explainability (Macro Texture Attribution)")
    st.caption(
        "Highlighted regions indicate features that contributed to the global assessment. "
        "Attention maps serve as supporting evidence and should be evaluated alongside forensic signals."
    )

    cv1, cv2 = st.columns(2, gap="medium")
    with cv1:
        st.markdown("**Original Ingested Document**")
        st.image(result["pil_image"], width="stretch", alt="Original ingested document image")
    with cv2:
        st.markdown("**Attention Heatmap Overlay (Grad-CAM)**")
        gc_map = result.get("heatmaps", {}).get("gradcam")
        if gc_map is not None:
            try:
                overlay_img = overlay_cam_map(result["pil_image"], gc_map, alpha=0.55)
                st.image(overlay_img, width="stretch", alt="Grad-CAM spatial attention overlay on document")
            except Exception:
                st.info("Heatmap unavailable for this image.")
        else:
            st.info("Heatmap unavailable for this image.")

    st.markdown(
        '<div style="display:flex; flex-wrap:wrap; align-items:center; gap:14px; margin-top:8px; font-size:0.8rem; color:var(--dv-text-secondary);">'
        '<span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#E46D4A;margin-right:6px;"></span><b style="color:var(--dv-text-main);">Higher model attention</b></span>'
        '<span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#F1B76B;margin-right:6px;"></span><b style="color:var(--dv-text-main);">Lower model attention</b></span>'
        '<span>Compare this view with the original image and other signals. Attention maps do not confirm tampering on their own.</span>'
        '</div>',
        unsafe_allow_html=True,
    )


def render_field_inspection_tab(result: Dict[str, Any]) -> None:
    """Renders Tab 2: Field-Level Inspection (Native-scale Patch Crops)."""
    detected_id = result.get("template_id", "unknown")
    is_known = bool(
        result.get("template_supported", result.get("is_known_template", False))
        and str(detected_id).upper() != "UNKNOWN"
    )
    st.markdown("#### Field-Level Inspection")
    st.caption(
        "Evaluates candidate text and portrait zones at native sensor resolution using the dedicated "
        "local patch verification model. A score below the 50% display cutoff indicates no elevated "
        "patch signal and does not confirm field authenticity; results support human review."
    )

    patch_findings = result.get("patch_findings", [])
    if not is_known:
        st.warning(
            "Template not supported or unknown. Template-dependent field inspection was skipped; "
            "manual review by an analyst is recommended."
        )
    elif patch_findings:
        pil_doc = result["pil_image"]
        chunk_size = 4
        for row_idx in range(0, len(patch_findings), chunk_size):
            chunk = patch_findings[row_idx:row_idx + chunk_size]
            p_cols = st.columns(len(chunk))
            for col, p_info in zip(p_cols, chunk):
                with col:
                    field_lbl = p_info.get("field_name", "Field").replace("_", " ").title()
                    prob_fake = _safe_float(p_info.get("patch_prob_fake"), 0.0, 1.0)
                    st.markdown(get_field_card_html(field_lbl, prob_fake), unsafe_allow_html=True)

                    bbox = p_info.get("crop_bbox")
                    if bbox and len(bbox) == 4:
                        x, y, w, h = bbox
                        patch_crop = pil_doc.crop((x, y, x + w, y + h))
                        st.image(patch_crop, width="content", caption=f"Field crop: {field_lbl}")
                    else:
                        st.info("No crop preview available")

                    if prob_fake is not None:
                        st.caption(f"Patch Model Score (Uncalibrated): **{round(prob_fake * 100, 1)}%**")
                    else:
                        st.caption("Patch Model Score: **Unavailable**")
    else:
        st.info(
            "No field-level patch findings were returned for this document; "
            "review global visual attribution and forensic cues."
        )


def render_ocr_integrity_tab(result: Dict[str, Any]) -> None:
    """Renders Tab 3: Text & Typography Integrity."""
    detected_id = result.get("template_id", "unknown")
    is_known = bool(
        result.get("template_supported", result.get("is_known_template", False))
        and str(detected_id).upper() != "UNKNOWN"
    )
    ocr_avail = bool(result.get("evidence", {}).get("ocr_available", False))
    detected_records = _extract_detected_ocr_records(result)

    st.markdown("#### Text & Typography Analysis")
    st.caption(
        "Transcribes alphanumeric fields using optical character recognition and checks syntax integrity. "
        "OCR alone does not validate document authenticity."
    )

    ocr_status = str(result.get("evidence", {}).get("ocr_status", "")).upper()
    if not is_known or ocr_status == "SKIPPED_UNSUPPORTED_TEMPLATE":
        st.warning(
            "Template not supported or unknown. Template-dependent OCR extraction was skipped; "
            "manual review by an analyst is recommended."
        )
    elif ocr_status == "PARTIAL_FAILURE":
        st.warning(
            "Text analysis (OCR) partially failed across expected template fields. "
            "Some fields could not be verified automatically; manual review is recommended."
        )
        if detected_records:
            st.table(pd.DataFrame(_build_ocr_display_rows(detected_records)))
    elif not ocr_avail or ocr_status == "SERVICE_UNAVAILABLE_OR_FAILED":
        st.warning(
            "Text analysis (OCR) was unavailable for this screening. "
            "Typography could not be verified automatically; manual review is recommended."
        )
    elif detected_records:
        st.table(pd.DataFrame(_build_ocr_display_rows(detected_records)))
    else:
        st.info(
            "No text was detected in the expected template regions. "
            "Missing text is treated as neutral evidence and requires human review."
        )


def render_evidence_fusion_tab(result: Dict[str, Any]) -> None:
    """Renders Tab 4: Multimodal Evidence Fusion & Operational Calibration."""
    detected_id = result.get("template_id", "unknown")
    is_known = bool(
        result.get("template_supported", result.get("is_known_template", False))
        and str(detected_id).upper() != "UNKNOWN"
    )
    ocr_avail = bool(result.get("evidence", {}).get("ocr_available", False))
    detected_records = _extract_detected_ocr_records(result)
    verdict_str = str(result.get("verdict", "")).upper()

    st.markdown("#### Multimodal Evidence Fusion Breakdown")
    st.caption(
        "DocVerify combines visual, patch, forensic, and OCR signals for human decision support. "
        "Skipped or unavailable signals are never treated as zero-risk or proof of authenticity."
    )

    if not is_known or "INCONCLUSIVE" in verdict_str or "MANUAL REVIEW" in verdict_str:
        st.warning(
            "Inconclusive result requiring human review: essential template or text signals were unsupported, "
            "unavailable, or fell within the review band."
        )

    evidence = result.get("evidence", {})
    forensics_dict = evidence.get("forensic_cues") or {}

    f_col1, f_col2 = st.columns(2, gap="medium")
    with f_col1:
        st.markdown("**Evidence Signal Synthesis**")
        raw_p_glob = _safe_float(evidence.get("p_global_fake"), 0.0, 1.0)
        p_glob_str = f"{raw_p_glob * 100:.1f}%" if raw_p_glob is not None else "Unavailable"

        p_patch_val = _safe_float(evidence.get("p_patch_fake"), 0.0, 1.0)
        if not is_known:
            p_patch_str = "Skipped (Unsupported Template)"
        elif p_patch_val is None:
            p_patch_str = "Unavailable"
        else:
            p_patch_str = f"{p_patch_val * 100:.1f}%"

        ocr_status = str(evidence.get("ocr_status", "")).upper()
        if not is_known or ocr_status == "SKIPPED_UNSUPPORTED_TEMPLATE":
            ocr_str = "Skipped (Unsupported Template)"
            fmt_str = "Skipped (Unsupported Template)"
        elif ocr_status == "PARTIAL_FAILURE":
            raw_ocr_c = evidence.get("ocr_confidence")
            ocr_str = (
                f"{float(raw_ocr_c) * 100:.1f}% (Partial Failure)"
                if raw_ocr_c is not None
                else "Partial Failure (Unavailable)"
            )
            fmt_str = "Partial / Unverified (Neutral)"
        elif not ocr_avail or ocr_status == "SERVICE_UNAVAILABLE_OR_FAILED":
            ocr_str = "Unavailable (OCR Service Unavailable)"
            fmt_str = "Unavailable"
        elif detected_records:
            raw_ocr_c = evidence.get("ocr_confidence")
            ocr_str = f"{float(raw_ocr_c) * 100:.1f}%" if raw_ocr_c is not None else "Available"
            fmt_str = "Consistent" if evidence.get("format_anomalies_detected", 0) == 0 else "Anomaly Detected"
        else:
            ocr_str = "No text detected (Neutral)"
            fmt_str = "No text detected"

        ela_f = _safe_float(forensics_dict.get("ela_inconsistency"), 0.0)
        noise_f = _safe_float(forensics_dict.get("noise_inconsistency"), 0.0)
        edge_f = _safe_float(forensics_dict.get("edge_variance"), 0.0)
        ela_str = f"{ela_f:.4f}" if ela_f is not None else "Unavailable"
        noise_str = f"{noise_f:.4f}" if noise_f is not None else "Unavailable"
        edge_str = f"{edge_f:.1f}" if edge_f is not None else "Unavailable"

        synthesis_rows = [
            {
                "Signal Dimension": "Global Visual Model Score",
                "Score": p_glob_str,
                "Weight Assessment": "Uncalibrated macro visual model score (display only)",
            },
            {
                "Signal Dimension": "Local Patch Model Score",
                "Score": p_patch_str,
                "Weight Assessment": "Uncalibrated native-scale field model score (display only)",
            },
            {
                "Signal Dimension": "OCR Confidence",
                "Score": ocr_str,
                "Weight Assessment": "Character recognition clarity",
            },
            {
                "Signal Dimension": "Text Format Consistency",
                "Score": fmt_str,
                "Weight Assessment": "Alphanumeric syntax alignment with template standard",
            },
            {
                "Signal Dimension": "JPEG Error Analysis (ELA)",
                "Score": ela_str,
                "Weight Assessment": "Compression artifact homogeneity across boundaries",
            },
            {
                "Signal Dimension": "Sensor Noise Distribution",
                "Score": noise_str,
                "Weight Assessment": "High-frequency image sensor pattern variance",
            },
            {
                "Signal Dimension": "High-Frequency Edge Energy",
                "Score": edge_str,
                "Weight Assessment": "Laplacian edge energy and sharpness preservation",
            },
        ]
        st.table(pd.DataFrame(synthesis_rows))

    with f_col2:
        st.markdown("**Operational Decision Cutoff & Fusion Score**")
        raw_calib = _safe_float(result.get("calibrated_forgery_probability"), 0.0, 1.0)
        calib_prob = raw_calib * 100.0 if raw_calib is not None else None
        raw_thresh = _safe_float(result.get("threshold_applied"), 0.0, 1.0)
        thresh_applied = raw_thresh * 100.0 if raw_thresh is not None else None
        policy_name = result.get("operational_policy")
        risk_score = _safe_float(result.get("risk_score"), 0.0, 100.0)

        st.markdown(
            get_calibration_card_html(calib_prob, thresh_applied, policy_name, risk_score=risk_score),
            unsafe_allow_html=True,
        )


def _queue_pdf_retry() -> None:
    """Queues an immediate PDF report generation retry on the next rerun."""
    st.session_state["trigger_pdf_retry"] = True


def render_report_export_tab(
    result: Dict[str, Any],
    file_name: str,
    report_generator: Optional[Callable[..., Path]],
    reports_dir: Path,
) -> None:
    """Renders Tab 5: On-Demand PDF Screening Report Generation & Download."""
    st.markdown("#### AI-Assisted Document Screening Report")
    st.caption(
        "Generate a downloadable PDF screening report summarizing multi-modal evidence, "
        "explainability heatmaps, and forensic findings. This report is a decision-support screening record "
        "for human review and does not constitute a legally binding identity certification."
    )

    include_pdf_images = st.checkbox(
        "Include document and heatmap images",
        value=False,
        key="dv_include_pdf_images",
    )
    if include_pdf_images:
        st.warning("Included images may contain unmasked personal information visible on the document.")
    else:
        st.caption("Document and heatmap images are omitted by default to protect personal information.")

    if st.session_state.get("generated_pdf_include_images") != include_pdf_images:
        st.session_state.pop("generated_pdf_bytes", None)
        st.session_state.pop("generated_pdf_name", None)
        st.session_state.pop("generated_pdf_error", None)

    pdf_bytes = st.session_state.get("generated_pdf_bytes")
    pdf_filename = st.session_state.get("generated_pdf_name")
    retry_pdf = bool(st.session_state.pop("trigger_pdf_retry", False))

    col_gen_btn, _ = st.columns([0.45, 0.55], vertical_alignment="center")
    with col_gen_btn:
        btn_gen = st.button(
            "Generate Screening Report (PDF)",
            type="primary",
            key="btn_gen_pdf",
            width="stretch",
        )

    if btn_gen or retry_pdf:
        st.session_state.pop("generated_pdf_error", None)
        st.session_state.pop("generated_pdf_bytes", None)
        st.session_state.pop("generated_pdf_name", None)
        st.session_state.pop("generated_pdf_include_images", None)
        pdf_bytes = None
        pdf_filename = None
        if report_generator is None:
            st.session_state["generated_pdf_error"] = (
                "Report generator service is not configured. Check the application setup and try again."
            )
        else:
            with st.spinner("Compiling multi-modal screening report..."):
                reports_dir.mkdir(parents=True, exist_ok=True)
                clean_stem = Path(file_name).stem or "document"
                pdf_out_path = reports_dir / f"DocVerify_Screening_Report_{clean_stem}.pdf"
                temp_orig = reports_dir / f"temp_orig_{clean_stem}.png" if include_pdf_images else None
                temp_cam = reports_dir / f"temp_cam_{clean_stem}.png" if include_pdf_images else None

                try:
                    if include_pdf_images and temp_orig is not None:
                        result["pil_image"].save(temp_orig)
                        gc_map = result.get("heatmaps", {}).get("gradcam")
                        if gc_map is not None and temp_cam is not None:
                            try:
                                gc_overlay = overlay_cam_map(result["pil_image"], gc_map, alpha=0.55)
                                gc_overlay.save(temp_cam)
                            except Exception:
                                temp_cam = None
                        else:
                            temp_cam = None

                    report_generator(
                        verification_result=result,
                        output_pdf_path=pdf_out_path,
                        gradcam_img_path=temp_cam,
                        orig_img_path=temp_orig,
                        include_images=include_pdf_images,
                    )

                    with open(pdf_out_path, "rb") as f_pdf:
                        compiled_bytes = f_pdf.read()

                    st.session_state["generated_pdf_bytes"] = compiled_bytes
                    st.session_state["generated_pdf_name"] = pdf_out_path.name
                    st.session_state["generated_pdf_include_images"] = include_pdf_images
                    pdf_bytes = compiled_bytes
                    pdf_filename = pdf_out_path.name
                except Exception as exc:
                    st.session_state["generated_pdf_error"] = (
                        f"Could not compile the screening report ({type(exc).__name__}). "
                        "Click Retry report generation to try again."
                    )
                finally:
                    for tmp in (temp_orig, temp_cam, pdf_out_path):
                        if tmp and tmp.exists():
                            try:
                                tmp.unlink(missing_ok=True)
                            except Exception:
                                pass

    if st.session_state.get("generated_pdf_error"):
        st.error(st.session_state["generated_pdf_error"])
        st.button(
            "Retry report generation",
            type="secondary",
            key="btn_retry_pdf",
            on_click=_queue_pdf_retry,
        )

    if pdf_bytes and pdf_filename:
        st.download_button(
            label="Download Screening Report (PDF)",
            data=pdf_bytes,
            file_name=pdf_filename,
            mime="application/pdf",
            type="primary",
            width="stretch",
            key="btn_download_pdf",
        )
        st.success(f"Screening report generated: `{pdf_filename}` ({len(pdf_bytes) / 1024:.1f} KB).")
    elif not st.session_state.get("generated_pdf_error"):
        st.info("Click **Generate Screening Report (PDF)** to compile an exportable decision-support report.")


def render_technical_details_expander(result: Dict[str, Any], file_name: str) -> None:
    """Renders the collapsible Technical & Research Details summary."""
    with st.expander("Technical & Research Details", expanded=False):
        disp_file_name = html.escape(str(result.get("input_filename", file_name)))
        tpl_conf_val = _safe_float(result.get("template_confidence"), 0.0, 1.0)
        tpl_conf_str = f"`{round(tpl_conf_val * 100.0, 1)}%`" if tpl_conf_val is not None else "`Unavailable`"
        tpl_method_val = result.get("template_method")
        tpl_method_str = str(tpl_method_val) if tpl_method_val else "Unknown"
        fusion_val = _safe_float(result.get("calibrated_forgery_probability"), 0.0, 1.0)
        fusion_str = f"`{round(fusion_val * 100.0, 2)}%`" if fusion_val is not None else "`Unavailable`"
        risk_val = _safe_float(result.get("risk_score"), 0.0, 100.0)
        risk_str = f"`{round(risk_val, 1)} / 100`" if risk_val is not None else "`Unavailable`"
        latency_val = _safe_float(result.get("latency_seconds"), 0.0)
        latency_str = f"`{latency_val} seconds`" if latency_val is not None else "`Unavailable`"
        device_val = result.get("device")
        device_str = f"`{device_val}`" if device_val else "`Unknown`"
        policy_val = result.get("operational_policy")
        policy_str = str(policy_val) if policy_val else "Unknown"

        st.markdown(f"**Document File:** `{disp_file_name}`")
        st.markdown(f"**Identified Template:** {resolve_document_display_label(result.get('template_id', 'unknown'))}")
        st.markdown(f"**Template Matching Confidence:** {tpl_conf_str} (Method: {tpl_method_str})")
        st.markdown(f"**Fusion Screening Score (Calibration Unvalidated):** {fusion_str}")
        st.markdown(f"**Screening Risk Index:** {risk_str}")
        st.markdown(f"**Processing Latency:** {latency_str}")
        st.markdown(f"**Hardware Device:** {device_str}")
        st.markdown(f"**Operational Policy Applied:** {policy_str}")
        st.markdown("**Global Classifier:** EfficientNet-B0 (Frozen Base Model)")
        st.markdown("**Patch Classifier:** EfficientNet-B0 (Dedicated High-Resolution Model)")
        st.markdown("**Score Post-Processor:** Isotonic Regression (Phase 8; calibration unvalidated)")
