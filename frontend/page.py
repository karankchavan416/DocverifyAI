#!/usr/bin/env python3
"""
DocVerify - Streamlit Frontend Page & User Interaction Flow
Handles document intake, validation, configuration controls, and result rendering.
Receives the inference engine (or loader) and report generator explicitly from app.py.
"""

from typing import Any, Callable, Optional
from pathlib import Path
import time
import io
import hashlib
import html

import streamlit as st
from PIL import Image

from backend.config import (
    SAMPLE_REPORTS_DIR,
    MAX_UPLOAD_SIZE_MB,
    MAX_UPLOAD_SIZE_BYTES,
    MIN_IMAGE_DIM,
    MAX_IMAGE_DIM,
    setup_logger,
)

logger = setup_logger("DocVerify.Frontend")
from frontend.components import (
    get_theme_css,
    DOCUMENT_TYPE_CHOICES,
    POLICY_CHOICES,
    resolve_document_display_label,
    get_header_html,
    get_footer_html,
    get_analysis_card_html,
    get_preview_card_html,
    get_verdict_card_html,
    render_evidence_summary_metrics,
    render_visual_attribution_tab,
    render_field_inspection_tab,
    render_ocr_integrity_tab,
    render_evidence_fusion_tab,
    render_report_export_tab,
    render_technical_details_expander,
)


def _clear_cached_results() -> None:
    """Clears stored screening results, error state, and compiled PDF bytes from session state."""
    for key in (
        "last_result",
        "last_file_name",
        "last_content_hash",
        "result_settings_sig",
        "last_analysis_error",
        "trigger_retry",
        "generated_pdf_bytes",
        "generated_pdf_name",
        "generated_pdf_error",
        "generated_pdf_include_images",
        "trigger_pdf_retry",
        "dv_include_pdf_images",
    ):
        st.session_state.pop(key, None)


def _queue_retry() -> None:
    """Queues an immediate screening retry on the next Streamlit rerun."""
    st.session_state["trigger_retry"] = True


def render_docverify_page(
    engine_loader: Optional[Callable[[], Any]] = None,
    engine: Optional[Any] = None,
    report_generator: Optional[Callable[..., Path]] = None,
    reports_dir: Path = SAMPLE_REPORTS_DIR,
) -> None:
    """Renders the DocVerify Streamlit screening interface."""
    if engine is None and engine_loader is None:
        raise ValueError("Either 'engine' or 'engine_loader' must be provided to render_docverify_page().")

    # 1. Single Aqua Theme, Application Header & Page Intro
    st.markdown(get_theme_css(), unsafe_allow_html=True)
    st.markdown(get_header_html(), unsafe_allow_html=True)
    st.markdown(
        '<div class="dv-page-intro">'
        '<h1 class="dv-page-title">Document screening</h1>'
        '<p class="dv-page-subtitle">Review an image and its supporting signals. The result is decision support for a human reviewer.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    manual_keys = [k for k, _ in DOCUMENT_TYPE_CHOICES if k != "auto"]
    current_doc_mode = st.session_state.get("dv_doc_mode", "Automatic detection")
    if current_doc_mode == "Manual override":
        preview_doc_key = st.session_state.get("dv_manual_template", manual_keys[0])
        if preview_doc_key not in manual_keys:
            preview_doc_key = manual_keys[0]
    else:
        preview_doc_key = "auto"

    # 2. Document Intake & Verification Settings (Two Distinct Cards)
    col_upload, col_settings = st.columns([1.25, 0.95], gap="large")

    pil_image = None
    file_name = "uploaded_document.jpg"
    source_format = None
    file_bytes = None
    content_hash = None

    with col_upload:
        with st.container(border=True, key="dv_upload_card"):
            st.markdown(
                f'<div class="dv-card-title" style="color: var(--dv-text-main) !important; font-size: 1.15rem; font-weight: 800; margin-bottom: 4px;">Upload document</div>'
                f'<div class="dv-card-desc" style="color: var(--dv-text-secondary) !important; font-size: 0.85rem; margin-bottom: 12px; line-height: 1.5;">'
                f'Add a clear image of a supported identity document. Supported: JPG, JPEG, PNG, WEBP, BMP &middot; Max {MAX_UPLOAD_SIZE_MB} MB &middot; {MIN_IMAGE_DIM}&times;{MIN_IMAGE_DIM} to {MAX_IMAGE_DIM}&times;{MAX_IMAGE_DIM} px.'
                f'</div>',
                unsafe_allow_html=True,
            )

            uploader_key = f"uploader_{st.session_state.get('uploader_key', 0)}"
            uploaded_file = st.file_uploader(
                "Upload Document",
                type=["jpg", "jpeg", "png", "webp", "bmp"],
                key=uploader_key,
                label_visibility="collapsed",
                help=(
                    f"Supported formats: JPG, JPEG, PNG, WEBP, BMP. "
                    f"Maximum file size: {MAX_UPLOAD_SIZE_MB} MB. "
                    f"Accepted dimensions: {MIN_IMAGE_DIM} × {MIN_IMAGE_DIM} to {MAX_IMAGE_DIM} × {MAX_IMAGE_DIM} px."
                ),
            )

            validation_failed = False
            if uploaded_file is not None:
                if uploaded_file.size > MAX_UPLOAD_SIZE_BYTES:
                    st.error(
                        f"Uploaded file exceeds the maximum allowed size of {MAX_UPLOAD_SIZE_MB} MB. "
                        "Please upload a smaller image file."
                    )
                    uploaded_file = None
                    validation_failed = True
                else:
                    try:
                        file_bytes = uploaded_file.getvalue()
                        content_hash = hashlib.sha256(file_bytes).hexdigest()
                        file_name = uploaded_file.name
                        if st.session_state.get("last_content_hash") != content_hash:
                            st.session_state.pop("dv_include_pdf_images", None)
                            st.session_state["last_content_hash"] = content_hash

                        with Image.open(io.BytesIO(file_bytes)) as img_opened:
                            source_format = (img_opened.format or Path(file_name).suffix.lstrip(".") or "Unknown").upper()
                            if img_opened.width < MIN_IMAGE_DIM or img_opened.height < MIN_IMAGE_DIM:
                                st.error(
                                    f"Image dimensions ({img_opened.width} × {img_opened.height} px) are too small for document screening. "
                                    f"Minimum required resolution is {MIN_IMAGE_DIM} × {MIN_IMAGE_DIM} pixels."
                                )
                                validation_failed = True
                            elif img_opened.width > MAX_IMAGE_DIM or img_opened.height > MAX_IMAGE_DIM:
                                st.error(
                                    f"Image dimensions ({img_opened.width} × {img_opened.height} px) exceed the maximum allowed limit "
                                    f"of {MAX_IMAGE_DIM} × {MAX_IMAGE_DIM} pixels. Please reduce image resolution."
                                )
                                validation_failed = True
                            elif (img_opened.width * img_opened.height) > (MAX_IMAGE_DIM * MAX_IMAGE_DIM):
                                st.error(
                                    "Uploaded image exceeds safe pixel resolution limits. "
                                    "Please upload a standard resolution image."
                                )
                                validation_failed = True
                            else:
                                pil_image = img_opened.convert("RGB")
                    except Image.DecompressionBombError:
                        st.error(
                            "Uploaded image exceeds safe pixel decompression limits (potential decompression bomb). "
                            "Please upload a standard resolution image."
                        )
                        validation_failed = True
                    except Exception:
                        st.error(
                            "Error reading uploaded document. Please upload a valid, readable image file "
                            "(JPG, JPEG, PNG, WEBP, BMP)."
                        )
                        validation_failed = True
            else:
                _clear_cached_results()

            if pil_image is not None:
                sub_prev_img, sub_prev_meta = st.columns([0.42, 0.58], gap="medium", vertical_alignment="center")
                with sub_prev_img:
                    st.image(pil_image, width="stretch", alt=f"Uploaded document preview: {file_name}")
                with sub_prev_meta:
                    target_label = (
                        "Automatic Detection"
                        if preview_doc_key == "auto"
                        else resolve_document_display_label(preview_doc_key)
                    )
                    st.markdown(
                        get_preview_card_html(
                            file_name,
                            pil_image.width,
                            pil_image.height,
                            target_label,
                            source_format=source_format,
                            processing_mode="Processed as RGB",
                        ),
                        unsafe_allow_html=True,
                    )
                    if st.button("Remove or replace", type="secondary", width="stretch", key="btn_remove_doc"):
                        st.session_state["uploader_key"] = st.session_state.get("uploader_key", 0) + 1
                        _clear_cached_results()
                        st.rerun()
            elif not validation_failed:
                st.markdown(
                    '<div class="dv-empty-hint">Upload a document image to begin screening.</div>',
                    unsafe_allow_html=True,
                )

            is_screening_active = bool(st.session_state.get("is_screening", False))
            if uploaded_file is not None and pil_image is not None:
                verify_btn = st.button(
                    "Analyzing..." if is_screening_active else "Screen document",
                    type="primary",
                    disabled=is_screening_active,
                    width="stretch",
                )
            else:
                st.button("Screen document", type="secondary", disabled=True, width="stretch")
                verify_btn = False

    with col_settings:
        with st.container(border=True, key="dv_config_card"):
            st.markdown(
                '<div class="dv-card-title" style="color: var(--dv-text-main) !important; font-size: 1.15rem; font-weight: 800; margin-bottom: 4px;">Screening configuration</div>'
                '<div class="dv-card-desc" style="color: var(--dv-text-secondary) !important; font-size: 0.85rem; margin-bottom: 14px; line-height: 1.5;">Choose automatic template matching or a supported document type, and select a risk policy.</div>',
                unsafe_allow_html=True,
            )

            st.markdown(
                '<div class="dv-section-label" style="font-size:0.8rem; font-weight:700; color:var(--dv-text-main) !important; margin-bottom:6px;">Document specification</div>',
                unsafe_allow_html=True,
            )
            doc_mode = st.radio(
                "Document Mode",
                ["Automatic detection", "Manual override"],
                horizontal=True,
                key="dv_doc_mode",
                label_visibility="collapsed",
            )

            if doc_mode == "Manual override":
                manual_labels = {k: label for k, label in DOCUMENT_TYPE_CHOICES}
                selected_doc_key = st.selectbox(
                    "Select Specific Template",
                    manual_keys,
                    index=0,
                    key="dv_manual_template",
                    format_func=lambda k: manual_labels.get(k, k),
                    label_visibility="collapsed",
                )
                template_override = selected_doc_key
            else:
                selected_doc_key = "auto"
                template_override = None
                st.caption("Unsupported or unknown layouts are routed to manual review without substituting another template.")

            st.markdown(
                '<div class="dv-section-label" style="font-size:0.8rem; font-weight:700; color:var(--dv-text-main) !important; margin-top:12px; margin-bottom:6px;">Risk policy</div>',
                unsafe_allow_html=True,
            )
            policy_keys = [k for k, _, _ in POLICY_CHOICES]
            policy_short_labels = {
                "balanced": "Balanced · 72%",
                "conservative": "Conservative · 50%",
                "strict": "High-specificity · 80%",
            }
            policy_descs = {k: desc for k, _, desc in POLICY_CHOICES}

            selected_policy = st.radio(
                "Verification Policy",
                policy_keys,
                index=0,
                horizontal=True,
                key="dv_risk_policy",
                format_func=lambda k: policy_short_labels.get(k, k),
                label_visibility="collapsed",
            )
            st.markdown(
                f'<div class="dv-policy-tradeoff">{policy_descs.get(selected_policy, "")}</div>',
                unsafe_allow_html=True,
            )

    current_settings_sig = {
        "content_hash": content_hash,
        "doc_mode": doc_mode,
        "template_override": template_override,
        "selected_policy": selected_policy,
    }
    if st.session_state.get("result_settings_sig") != current_settings_sig:
        for key in (
            "last_result",
            "last_file_name",
            "last_analysis_error",
            "generated_pdf_bytes",
            "generated_pdf_name",
            "generated_pdf_error",
            "trigger_pdf_retry",
        ):
            st.session_state.pop(key, None)

    # 3. Screening Analysis Execution (with duplicate-submit guard & single-click retry)
    retry_requested = bool(st.session_state.pop("trigger_retry", False))
    retry_btn = False
    if st.session_state.get("last_analysis_error") and pil_image is not None and not verify_btn and not retry_requested:
        st.error(st.session_state["last_analysis_error"])
        retry_btn = st.button("Retry screening", type="primary", key="btn_retry_screening")

    should_run = (
        (verify_btn or retry_btn or retry_requested)
        and pil_image is not None
        and not st.session_state.get("is_screening", False)
    )
    if should_run:
        st.session_state["is_screening"] = True
        st.session_state.pop("last_analysis_error", None)
        progress_area = st.empty()

        with progress_area.container():
            st.markdown(get_analysis_card_html(), unsafe_allow_html=True)
            t0 = time.time()
            try:
                with st.spinner("Running visual, template, forensic, and OCR screening checks..."):
                    active_engine = engine if engine is not None else engine_loader()
                    inference_result = active_engine.verify_document(
                        pil_image,
                        filename_hint=file_name,
                        template_override=template_override,
                        operational_mode=selected_policy,
                    )
                inference_result["latency_seconds"] = round(time.time() - t0, 3)
                inference_result["input_filename"] = file_name
                st.session_state["last_result"] = inference_result
                st.session_state["last_file_name"] = file_name
                st.session_state["result_settings_sig"] = current_settings_sig
                st.session_state.pop("generated_pdf_bytes", None)
                st.session_state.pop("generated_pdf_name", None)
            except ValueError as ve:
                logger.warning("Document screening input validation error (%s)", type(ve).__name__)
                st.session_state["last_analysis_error"] = (
                    f"Screening could not be completed due to an input validation issue: {ve}. "
                    "Your uploaded image and settings are preserved—adjust settings or retry."
                )
                st.session_state.pop("last_result", None)
            except Exception as exc:
                logger.warning("Unexpected screening error (%s)", type(exc).__name__)
                st.session_state["last_analysis_error"] = (
                    "The image could not be analyzed. Check that it is readable, then click Retry screening "
                    "or upload a clearer image."
                )
                st.session_state.pop("last_result", None)
            finally:
                st.session_state["is_screening"] = False

        progress_area.empty()
        if st.session_state.get("last_analysis_error"):
            st.error(st.session_state["last_analysis_error"])
            st.button(
                "Retry screening",
                type="primary",
                key="btn_retry_screening_inline",
                on_click=_queue_retry,
            )

    # 5. Screening Results & Evidence Presentation
    result = st.session_state.get("last_result")
    if result is not None and pil_image is not None:
        st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
        st.markdown(get_verdict_card_html(result), unsafe_allow_html=True)

        render_evidence_summary_metrics(result)
        st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

        with st.container(border=True, key="dv_evidence_panel"):
            tab_visual, tab_patches, tab_ocr, tab_forensics, tab_report = st.tabs(
                [
                    "Visual Attribution (Grad-CAM)",
                    "Field-Level Inspection",
                    "Text & Typography Integrity",
                    "Multimodal Evidence Fusion",
                    "Screening Report Export",
                ],
                key="dv_evidence_tabs",
                on_change="rerun",
            )

            with tab_visual:
                if tab_visual.open:
                    render_visual_attribution_tab(result)
            with tab_patches:
                if tab_patches.open:
                    render_field_inspection_tab(result)
            with tab_ocr:
                if tab_ocr.open:
                    render_ocr_integrity_tab(result)
            with tab_forensics:
                if tab_forensics.open:
                    render_evidence_fusion_tab(result)
            with tab_report:
                if tab_report.open:
                    render_report_export_tab(result, file_name, report_generator, reports_dir)

        render_technical_details_expander(result, file_name)

    # 6. Disclaimer Footer
    st.markdown(get_footer_html(), unsafe_allow_html=True)
