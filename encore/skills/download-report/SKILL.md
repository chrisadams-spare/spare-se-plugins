---
name: download-report
description: Render the canonical 12-section Spare-branded ROI PDF from an existing prospect profile, via the bundled encore-engine MCP server's generate_roi_pdf tool. Exact user phrases: 'download the ROI', 'give me the PDF', 'save the analysis as a PDF', 'render the deliverable' (when the SE already has a profile and just wants the PDF, with NO CSV upload). DO NOT use this skill if the SE uploaded a CSV - roi-detailed handles the CSV ingest + PDF render in one chain. DO NOT use this skill if the SE has not yet run agency-intake or doesn't have a profile saved (route to agency-intake first). This skill is the standalone PDF entry point; it is also chained from roi-quick when the user accepts the headline numbers and then asks for the PDF.
---

# Download Report

This skill is a thin entry point that hands off to `se-analysis-report` for the actual PDF rendering. Chris Adams' canonical skill body has the full report structure, voice patterns, brand-style guide, and ROI calculator integration baked in - the SE-quality deliverable comes from running that skill, not from rendering a profile through a separate code path.

## Why route, not render

Earlier versions of this skill had their own ReportLab code path (`encore/lib/pdf_report.py`) that produced a stripped-down PDF straight from the YAML profile. That output was never going to match the depth or polish of Chris's canonical flow because Chris's `SKILL.md` encodes structural decisions and voice rules that don't fit cleanly in a pre-baked Python renderer. So this skill stopped trying.

Single canonical PDF path: `se-analysis-report`. Single canonical visual style: the bundled report template at `encore/skills/se-analysis-report/assets/report-template/report_template.py` (Poppins typography, Spare purple palette, full-bleed cover, all per the brand guide at `encore/skills/se-analysis-report/assets/brand-style/spare-brand-guide.md`).

## The flow

### 1. Resolve the prospect

If chained from `roi-quick`, the agency name and scenario are already in context. Otherwise ask:

> Which prospect's ROI do you want?

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
import profile

prof = profile.resolve_profile(user_input)
if prof is None:
    # No profile - hand off to agency-intake first
    ...
```

### 2. Hand off to `se-analysis-report`

Tell the user:

> I'll run the full `se-analysis-report` skill to produce the branded PDF. It uses Spare's canonical report template (Poppins typography, purple palette, full-bleed cover) and walks through the canonical structure: Executive Summary, Current State, Methodology, Scenario Comparison, Lever-by-Lever (current vs projected), Risk Assessment, ROI Summary, Conclusions, Sources.

Then invoke the skill with the YAML profile pre-loaded as context:

```text
Use the se-analysis-report skill. The agency profile is already loaded
at `~/.encore/prospects/<slug>.yaml` and contains:

  agency:        <agency dict>
  operational:   <NTD-grounded baseline>
  strategic:     <priorities, competitor>
  metadata:      <ntd_source, intake_user>

Run the engine for all three scenarios (Conservative / Midpoint / Optimistic),
build the canonical 10-section report, and render through the bundled
report-template. Output to the user's outputs folder.
```

`se-analysis-report` knows how to:

- Compose the canonical 10-section structure documented in `references/report-structure.md`
- Apply the brand voice from `references/prompt-patterns.md`
- Use only the template's building blocks (`build_cover_page`, `section_heading`, `body_text`, `build_data_table`, `build_callout_box`, `build_kpi_row`, etc.)
- Match the brand colors and Poppins typography automatically (already baked into the template)

### 3. Hand the user the file

`se-analysis-report` writes the PDF to the outputs folder and returns the path. Surface it as a `computer://` link:

> [View your ROI report](computer:///path/to/<slug>-roi-<YYYYMMDD>.pdf)
> Year-1 (Mid): $2.82M | Long-Run (Mid): $4.26M

Keep the postamble short - the user will look at the PDF themselves.

## When you'd skip this skill entirely

If the SE is iterating fast on numbers and just wants headline figures in chat (no PDF), use `roi-quick` directly. It prints the chat-ready summary in seconds without invoking a PDF render. `download-report` is for when you actually need the file.

## Common failure modes

- **Profile missing** - hand off to `agency-intake`, don't try to render.
- **`reportlab` not installed** - `se-analysis-report` will surface the error and the install command.
- **Template not found** - if `encore/skills/se-analysis-report/assets/report-template/report_template.py` is missing, restore it from the repo. Do not fall back to writing custom PDF code; the canonical template is the single source of visual truth.

## Attribution

The `se-analysis-report` skill, the bundled `report_template.py`, the brand-style guide, the APTA / NTD / demographic reference files, and the HART V8 visual benchmark were all originally authored by **Chris Adams** (chris.adams@spare.com). Brand colors and typography swapped to Spare's purple palette and Poppins typography per `assets/brand-style/spare-brand-guide.md` while preserving Chris's calibrated structural choices.
