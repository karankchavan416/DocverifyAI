# DocVerify UI/UX Template

## Product context

DocVerify is an AI-assisted screening tool for images of supported identity documents. An analyst uploads an image, selects an automatic or manual document-template mode and a risk policy, reviews a screening assessment with its supporting evidence, then optionally generates a PDF report. The interface must keep the analyst in control: results are probabilistic decision support, not an identity certification.

This template follows the model-backed workflow in `app.py`, `frontend/page.py`, `backend/inference/engine.py`, and the reporting module. It is intended as the product UI blueprint for refining the existing Streamlit app.

## Main user and design goals

**Primary user:** an analyst or document examiner who needs to screen an uploaded document image and understand why the system raised a concern.

The interface should help the analyst:

1. Upload a clear image and understand format and resolution requirements.
2. Choose automatic template matching or explicitly select a supported template.
3. Select a risk policy with its review-volume tradeoff explained.
4. Read the screening assessment, calibrated probability, and applied policy together.
5. Inspect visual, field, OCR, and forensic evidence, including when a signal was skipped or unavailable.
6. Export a screening report for follow-up.

## Information architecture

Keep the main task on one page and reveal deeper evidence after screening:

```text
DocVerify header and prototype notice
└── Screening workspace
    ├── Upload document
    ├── Screening configuration
    ├── Document preview and validation status
    ├── Screen document action
    └── Results (shown after analysis)
        ├── Screening assessment and calibrated probability
        ├── Evidence summary
        ├── Visual attribution
        ├── Field-level inspection
        ├── Text and typography integrity
        ├── Multimodal evidence fusion
        └── Screening report export
└── Decision-support disclaimer
```

## Screen template: Screening workspace

### Header

- **Product name:** DocVerify
- **Descriptor:** AI-assisted document screening
- **Status badge:** Research prototype
- Keep the header compact; do not imply a live service-health status unless the app has a measured health check.

### Intake and configuration

Use a two-column desktop layout that stacks on narrow screens.

**Left: Upload document**

- Drop zone and browse button.
- Supported types: JPG, JPEG, PNG, WEBP, BMP.
- Maximum file size: 25 MB.
- Accepted dimensions: 50 × 50 through 8000 × 8000 px.
- Show chosen filename, image dimensions, and a remove/replace action after upload.
- Validate and explain issues inline. Keep the screening action disabled until the image is readable and within limits.

**Right: Screening configuration**

- **Document specification:** Automatic detection (default) or Manual override.
- Manual override lists the 10 supported templates: Albania ID, Azerbaijan passport, Spain ID, Estonia ID, Finland ID, Greece passport, Latvia passport, Russia internal passport, Serbia passport, Slovakia ID.
- Explain that unsupported or unknown layouts are sent to manual review; do not silently substitute a different template.
- **Risk policy:** Balanced (72%, default), Conservative (50%), or High-specificity (80%). State the practical tradeoff beside each option: lower threshold means more flags and more review; higher threshold means fewer false alarms but may miss subtle tampering.
- Primary action: **Screen document**.

### Preview and screening state

After upload, show the document preview with its filename and dimensions. Avoid a simulated analysis animation. During inference, show a clear in-progress status and prevent duplicate submissions. On validation or inference errors, preserve the uploaded image and provide a useful retry path.

### Results header

Place the assessment first, before technical metrics. The assessment card should contain:

- A plain-language outcome: **Consistent with authentic baseline**, **Potential tampering flagged**, or **Review recommended**.
- A short sentence explaining that this is a screening result and requires analyst judgment.
- Calibrated forgery probability, clearly labeled as a probability.
- Applied policy and threshold (for example, Balanced, 72%).
- Risk index only as a separate measure; never present it as the calibrated probability.
- For unknown templates or missing OCR, make the manual-review/inconclusive status prominent. Do not let a low score read as a verified identity in those cases.

### Evidence summary

Use a responsive summary row for:

| Evidence tile | Display |
|---|---|
| Document type | Friendly template name and identified/unsupported state |
| Visual analysis | Global visual forgery probability and a short status |
| Field inspection | Patch evidence score, or “Skipped — unsupported template” |
| Text and typography | OCR confidence, “No text detected,” “Unavailable,” or “Skipped” as distinct states |
| Forensic cues | ELA, noise, and edge cue summary; expose details in the evidence section |

Do not convert missing or skipped evidence into a zero score. Label unavailable, empty, skipped, and measured values distinctly.

### Evidence tabs

**1. Visual attribution (Grad-CAM)**

- Show original image and heatmap overlay side by side.
- Explain that highlighted regions contributed to the global visual assessment and are supporting evidence, not proof.
- Include an unavailable state if no heatmap was produced.

**2. Field-level inspection**

- Show each canonical field name, crop, and local patch score.
- Keep the image crop adjacent to its score so the analyst can compare them.
- If template support is absent, explain that template-dependent inspection was skipped and recommend manual review.

**3. Text and typography integrity**

- Present extracted text, confidence, format/anomaly status, and field association where available.
- Distinguish OCR service unavailable, no text detected, and inspection skipped for unsupported layout.
- Avoid suggesting OCR alone validates the document.

**4. Multimodal evidence fusion**

- Show the applied policy and threshold, calibrated probability, and interpretable evidence inputs.
- Explain that the model combines visual, patch, forensic, and OCR signals; some signals may be neutral or unavailable.
- Keep raw technical values behind labels or an expandable detail view.

**5. Screening report export**

- Make report generation an explicit action, then offer a PDF download when ready.
- State that the report is a decision-support screening record.
- Show generation errors inline and allow retry.

### Technical details and footer

Place model/debug details in a collapsed **Technical details** section. The footer should say that DocVerify is a research prototype for human-in-the-loop decision support and does not provide legally binding identity certification.

## State and copy template

| State | UI treatment | Example copy |
|---|---|---|
| No upload | Empty upload area; screen action disabled | “Upload a document image to begin screening.” |
| Invalid size/type/dimensions | Inline error by upload area | “This image is larger than 8000 × 8000 px. Resize it and upload again.” |
| Ready | Preview, file metadata, active action | “Image ready for screening.” |
| Analyzing | Progress status; prevent duplicate action | “Analyzing image and available evidence…” |
| Supported template | Friendly template name; show template-based patch/OCR findings | “Template identified: Spain — National Identity Card.” |
| Unsupported template | Neutral warning; mark dependent checks skipped | “Template not supported. Template-based field and text checks were skipped; manual review is recommended.” |
| OCR unavailable | Warning attached to OCR evidence; retain other evidence | “Text analysis was unavailable for this screening.” |
| No text detected | Empty OCR state, distinct from unavailable | “No text was detected in the expected fields.” |
| Potential tampering | High-attention assessment with evidence links | “Potential tampering flagged. Review the evidence before making a decision.” |
| Inconclusive | Review state; explain reason | “The result is inconclusive. Manual review is recommended.” |
| Report ready | Download action and report filename | “Screening report generated.” |
| Analysis error | Error message and retry action | “The image could not be analyzed. Check that it is readable, then try again.” |

## Visual system

Use the existing Aqua palette from `frontend/assets/css/styles.css` as the source of truth:

| Token | Value | Use |
|---|---|---|
| Page background | `#E3FDFD` | Main canvas |
| Card background | `#CBF1F5` | Grouped content surfaces |
| Accent border | `#A6E3E9` | Card and input boundaries |
| Primary action | `#71C9CE` | Main action and active state |
| Main text | `#083344` | Headings and body text |

Use a restrained sans-serif typeface for interface text. Reserve monospaced text for filenames, IDs, and technical values. Use icons plus text labels for status; never rely on color alone. Maintain visible keyboard focus, readable contrast, and responsive layouts.

## Interaction and content rules

- Preserve the current image and configuration when analysis fails so the analyst can retry.
- Invalidate stale results when the image, template override, or policy changes.
- Make the active policy visible beside every result and in the report.
- Use “screening assessment,” “potential tampering,” “review recommended,” and “calibrated probability.” Avoid “certified,” “official verdict,” or guarantees.
- Never add examiner approval/rejection controls or audit-ledger claims unless those actions exist in the backend.
- Never show IR/UV modes, spectral evidence, or downloadable mock reports: those are not part of the model-backed workflow.

## Recommended page wireframe

```text
┌──────────────────────────────────────────────────────────────────────┐
│ DocVerify  AI-assisted document screening       Research prototype  │
├──────────────────────────────────────────────────────────────────────┤
│ Upload document image                 │ Screening configuration     │
│ [ Drop image / Browse ]               │ Document: Automatic / Manual│
│ JPG…BMP · max 25 MB · max 8000 px     │ Risk: Balanced / Consv / Hi │
│                                      │ [ Screen document ]         │
├──────────────────────────────────────────────────────────────────────┤
│ Document preview + filename + dimensions + remove/replace            │
├──────────────────────────────────────────────────────────────────────┤
│ Screening assessment                          Calibrated probability │
│ Outcome + short explanation                    Applied policy/threshold│
├──────────────────────────────────────────────────────────────────────┤
│ Document type │ Visual │ Field │ Text/OCR │ Forensic cues            │
├──────────────────────────────────────────────────────────────────────┤
│ Visual attribution | Field inspection | Text | Fusion | PDF report   │
│ Evidence content for selected tab                                     │
├──────────────────────────────────────────────────────────────────────┤
│ Technical details (collapsed)                                        │
│ Human-in-the-loop research screening disclaimer                      │
└──────────────────────────────────────────────────────────────────────┘
```

## Existing prototype alignment notes

The standalone HTML prototype currently contains simulated spectral channels, examiner decisions, audit-ledger claims, and mock report exports. Those interactions are not implemented in the model-backed Streamlit workflow. Use the wireframe and states above as the UI/UX template; keep the prototype clearly marked as illustrative until those capabilities are backed by real product behavior.
