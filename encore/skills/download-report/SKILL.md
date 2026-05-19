---
name: download-report
description: Render the canonical 12-section Spare-branded ROI PDF from an existing prospect profile, via the bundled encore-engine MCP server's generate_roi_pdf tool. Exact user phrases: 'download the ROI', 'give me the PDF', 'save the analysis as a PDF', 'render the deliverable' (when the SE already has a profile and just wants the PDF, with NO CSV upload). DO NOT use this skill if the SE uploaded a CSV - roi-detailed handles the CSV ingest + PDF render in one chain. DO NOT use this skill if the SE has not yet run agency-intake or doesn't have a profile saved (route to agency-intake first). This skill is the standalone PDF entry point; it is also chained from roi-quick when the user accepts the headline numbers and then asks for the PDF.
---

# Download Report

Renders the canonical 12-section Spare-branded ROI PDF for a prospect, by calling the `generate_roi_pdf` MCP tool in the bundled `encore-engine` server. Same calculation engine, same brand template, same severity gate as `start-roi` and `roi-detailed`. The narrative for every section is composed at render time from fields in the prospect's profile YAML — no agency-specific prose is hardcoded in the template.

## What this skill produces

A 12-section ROI PDF using Chris Adams' canonical template (`encore/skills/se-analysis-report/assets/report-template/report_template.py`). Same Poppins typography, same Spare purple palette, same full-bleed cover that `se-analysis-report` uses — both paths render through the same `report_template.py` building blocks, so the visual identity is consistent.

The difference between this skill and `se-analysis-report`:

- **`download-report` (this skill)** — machine-rendered from a YAML profile through `generate_roi_pdf`. Deterministic, repeatable, fast. The narrative is composed from profile fields including the optional `strategic.naming` block (service brand names, incumbent platforms, rider-call language mix, regional regulatory context) so the prose reads as agency-specific without anything being hardcoded.
- **`se-analysis-report`** — Claude-composed report for high-touch consulting deliverables (RFP scoring committees, board presentations). Claude writes the prose section by section from the same profile, using prompt patterns and reference docs. Higher-touch, slower, more flexibility for non-standard structures.

Most deals use `download-report`. Reach for `se-analysis-report` only when the SE explicitly wants Claude to author the prose freshly.

## The flow

### 1. Resolve the prospect

If chained from `roi-quick`, the agency name is already in context. Otherwise ask:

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

### 2. Call the MCP tool

```python
import yaml
result = mcp("generate_roi_pdf", {
    "profile_yaml": yaml.safe_dump(prof),
    "out_dir": "<optional explicit dir>",
})
```

The server runs the severity gate (refuses to render if critical fields are missing), runs the 5-lever engine across Conservative / Midpoint / Optimistic, and renders through the canonical template.

### 3. Surface the file

Return a `computer://` link with the headline numbers:

> [View your ROI report](computer:///path/to/<slug>-roi-<YYYYMMDD>.pdf)
> Year-1 (Mid): $2.82M | Long-Run (Mid): $4.26M

Keep the postamble short — the user will look at the PDF themselves.

## Agency-specific narrative without hardcoded prose

The renderer pulls service brand names, incumbent platform names, rider-call language mix, and regional regulatory context from the profile's optional `strategic.naming` block:

```yaml
strategic:
  competitor: "Trapeze"
  naming:
    paratransit_service:    "STAR"       # service brand for paratransit
    microtransit_service:   "FLEX"       # service brand for microtransit
    incumbent_paratransit:  "Trapeze"    # current paratransit platform
    incumbent_microtransit: "Moovit"     # current microtransit platform
    call_languages:                       # rider-call language mix
      - "Arabic"
      - "Spanish"
      - "Hindi"
      - "Mandarin"
    regional_descriptor:    "New York"   # for the TNC regulatory paragraph
```

Every field is optional. Absent values fall back to generic phrasing (`paratransit`, `microtransit`, `the incumbent platform`, `the non-English calls`, `relevant to the agency's regulatory region`). The result: a CDTA report says STAR/FLEX/Trapeze/Moovit/Arabic-Spanish-Hindi-Mandarin/New York; a Whitehorse Transit report says paratransit/microtransit/the incumbent platform; both render through the same code path.

If a prospect has agency-specific vocabulary worth surfacing in the prose, populate the `naming` block during `agency-intake` (or edit the profile directly before render).

## When you'd skip this skill entirely

If the SE is iterating fast on numbers and just wants headline figures in chat (no PDF), use `roi-quick` directly. It prints the chat-ready summary in seconds without invoking a PDF render. `download-report` is for when you actually need the file.

If the SE wants Claude to author the prose section by section rather than render from the profile, route to `se-analysis-report`.

## Common failure modes

- **Profile missing** — hand off to `agency-intake`, don't try to render.
- **Severity gate fires** — the MCP tool returns `block_pdf: true` with the list of missing critical fields. Tell the SE which fields are missing and route back to intake or `tune-assumptions`.
- **`reportlab` not installed** — the MCP tool surfaces the error and the install command (`pip install reportlab --break-system-packages`).
- **Template not found** — if `encore/skills/se-analysis-report/assets/report-template/report_template.py` is missing, restore it from the repo. Do not fall back to writing custom PDF code; the canonical template is the single source of visual truth.

## Attribution

The canonical PDF template (`report_template.py`), the brand-style guide, the APTA / NTD / demographic reference files, and the HART V8 visual benchmark were originally authored by **Chris Adams** (chris.adams@spare.com). Brand colors and typography swapped to Spare's purple palette and Poppins typography per `assets/brand-style/spare-brand-guide.md` while preserving Chris's calibrated structural choices. Both `download-report` and `se-analysis-report` render through this same template.
