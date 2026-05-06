---
name: download-report
description: Render a branded ROI PDF for a prospect using Spare's canonical report template (originally authored by Chris Adams) and save it to the outputs folder. Use when the user says "download the ROI", "give me the PDF", "save the analysis", "I want the report for [agency]", "render the deck", "build the deliverable". Chains naturally from roi-quick after a calculation. Produces a HART-style PDF with cover, executive summary, lever breakdown, 5-year projection, and risk assessment - no DS-tool auth required. For high-stakes deliverables (formal RFP, board presentation), prefer the se-analysis-report skill instead.
---

# Download Report

Generate a branded ROI PDF locally. Output is a HART-style document the SE can hand straight to a prospect.

## Canonical renderer

This skill uses Spare's canonical report template, originally authored by **Chris Adams** (chris.adams@spare.com), at:

    encore/skills/se-analysis-report/assets/report-template/report_template.py

That template encodes Spare's exact brand colors, typography, table styles, callout boxes, KPI rows, and cover-page layout, calibrated against the HART Simulation Report V8 visual benchmark.

`encore/lib/pdf_report.py` is a thin wrapper that delegates every visual element to Chris's template — it does NOT define its own colors, fonts, or table styles. Every PDF encore produces (whether through this skill or `se-analysis-report`) goes through the same template so the visuals match.

If you find yourself writing custom ReportLab code in encore, stop. The template's building blocks (`create_document`, `build_cover_page`, `section_heading`, `body_text`, `build_data_table`, `build_callout_box`, `build_kpi_row`) cover everything; extend them or add a new building block to the template if needed, but do not bypass them.

## Pre-conditions

- A profile must exist for the prospect (from `agency-intake`).
- `reportlab` must be installed. The skill should auto-install if missing.

## The flow

### 1. Resolve the prospect and scenario

If chained from `roi-quick`, the agency name and scenario are in context - reuse them. Otherwise ask:

> Which prospect's ROI do you want? And which scenario - Conservative, Midpoint, or Optimistic?

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
import profile

prof = profile.resolve_profile(user_input)
if prof is None:
    # No profile - hand off to agency-intake
    ...
```

### 2. Auto-install dependencies if needed

```python
try:
    import reportlab  # noqa: F401
except ImportError:
    import subprocess, sys as _sys
    subprocess.check_call([_sys.executable, '-m', 'pip', 'install',
                           'reportlab', '--break-system-packages'])
```

### 3. Run the calculation

If the user came from `roi-quick`, the result dict is already in context - reuse it. Otherwise compute fresh:

```python
import roi_engine, scenarios

inputs = profile.calculation_inputs(prof)
levers = scenarios.get_scenario(scenario)
result = roi_engine.calculate(**inputs, levers=levers)
```

### 4. Render the PDF

```python
from pathlib import Path
import pdf_report

out_dir = Path('<cowork outputs dir>')   # the user-visible workspace folder
pdf_path = pdf_report.render_report(
    result=result,
    profile=prof,
    scenario=scenario,
    out_dir=out_dir,
)
```

`pdf_report.render_report` loads Chris's template and uses its building blocks exclusively. Do NOT import ReportLab directly here, define your own colors, or write custom rendering code; if `pdf_report.render_report` doesn't produce what you need, file a feature request to extend the canonical template.

The renderer drops the file with a deterministic filename:

    <slug>-roi-<scenario>-<YYYYMMDD>.pdf

For example: `whitehorse-transit-roi-midpoint-20260505.pdf`.

### 5. Hand the user the file

Use a `computer://` link so the user can click straight to view it:

> [View your ROI report](computer:///path/to/whitehorse-transit-roi-midpoint-20260505.pdf)

Don't include a long postamble - the user will look at the PDF themselves. A one-line summary is enough:

> Year 1 savings: $2.82M. Long-run: $4.26M.

## What the PDF contains (HART V8 visual benchmark)

1. **Cover** - dark navy background, "SPARE" wordmark + agency name in gold, response tag, KPI achievement row, stat boxes for trips / vehicle hours / Year-1 / Long-run, exclusive partnership callout, scenario + date footer.
2. **Section 1: Executive Summary** - headline ROI numbers in a 4-tile KPI strip, top-3 lever contribution table.
3. **Section 2: Current State Analysis** - NTD / manual baseline table, stated priorities, competitor context.
4. **Section 3: Methodology and Assumptions** - lever definitions in a callout box.
5. **Section 4: Lever-by-Lever Breakdown** - per-lever year-1 + long-run + driver breakdown table. Inapplicable levers explained, not omitted.
6. **Section 5: Five-Year Projection** - annual + cumulative savings table.
7. **Section 6: Risk Assessment** - common deviations + mitigations.
8. **Section 7: Conclusions and Next Steps** - validate baseline, run one-day simulation, workshop assumptions, schedule deployment readiness review.
9. **Section 8: Sources and Disclaimer** - NTD source, calculation engine note, comparable deployments, renderer attribution to Chris Adams, legal disclaimer.

## When to use this vs. `se-analysis-report`

- **`download-report` (this skill):** quick branded PDF straight from the YAML profile. Good for internal review, scenario comparison, and any case where the user already has all the data in their profile and wants a clean deliverable in seconds.
- **`se-analysis-report`:** full consulting-grade flow that gathers richer agency-specific narrative, runs the bundled ROI calculator, and uses more of the template's advanced building blocks (RFP traceability tables, math walkthrough callouts, day-type comparison tables). Use when the prospect will submit your output to a board, city council, or formal RFP scoring committee. Same canonical renderer, same brand quality, just more depth.

Both render with Chris's template; both produce visually consistent output.

## Common failure modes

- **Profile missing or incomplete** - hand off to `agency-intake`, don't try to render.
- **`reportlab` not installed and pip install fails** - surface the error and tell the user to run `pip install reportlab --break-system-packages` manually.
- **Template not found** - if `encore/skills/se-analysis-report/assets/report-template/report_template.py` is missing, the wrapper raises a clear error. Do not fall back to writing custom PDF code; restore the missing template.
- **Output directory not writable** - fall back to `~/.encore/reports/`.

## What this skill does NOT do

- Generate PPTX. (Future enhancement; would also route through a canonical template, not custom code.)
- Email the PDF.
- Modify scenario assumptions on the fly. Use `tune-assumptions` first, then come back here.
- Define its own brand colors, table styles, or page templates. All visual decisions live in Chris's `report_template.py`; this skill just composes the building blocks against the YAML profile data.

## Attribution

The visual style and the rendering template were originally authored by **Chris Adams** (chris.adams@spare.com), developed through the real HART (Hillsborough Area Regional Transit) engagement that produced the HART Simulation Report V8 visual benchmark. This skill is a thin convenience layer that calls Chris's template against an encore YAML profile.
