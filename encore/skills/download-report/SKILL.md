---
name: download-report
description: Render the branded ROI PDF for a prospect locally and save it to the outputs folder. Use when the user says "download the ROI", "give me the PDF", "save the analysis", "I want the report for [agency]", "render the deck", "build the deliverable". Chains naturally from roi-quick after a calculation. Produces a HART-style PDF with cover, executive summary, lever breakdown, and 5-year projection - no DS-tool auth required.
---

# Download Report

Generate the branded ROI PDF locally using the bundled renderer (`lib/pdf_report.py`). Output is a HART-style document the SE can hand straight to a prospect.

## Pre-conditions

- A profile must exist for the prospect (from `agency-intake`).
- ReportLab must be installed: `pip install reportlab --break-system-packages`. The skill should auto-install if missing rather than failing.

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
    # No profile - either hand off to intake or ask user to run it first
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

The renderer drops the file with a deterministic filename:

    <slug>-roi-<scenario>-<YYYYMMDD>.pdf

For example: `whitehorse-transit-roi-midpoint-20260505.pdf`.

### 5. Hand the user the file

Use a `computer://` link so the user can click straight to view it:

> [View your ROI report](computer:///path/to/whitehorse-transit-roi-midpoint-20260505.pdf)

Don't include a long postamble - the user will look at the PDF themselves. A one-line summary is enough:

> Year 1 savings: $2.82M. Long-run: $4.26M.

## What the PDF contains (matches HART_Simulation_Report style)

1. **Cover** - navy background, "spare" wordmark, agency name + location, mission tagline, four KPI tiles (Year-1, Long-Run, Annual Trips, Vehicle Hours), scenario + date footer.
2. **Executive Summary** - headline ROI numbers, 5-tile KPI strip, top-3 lever contribution table.
3. **Current State Analysis** - NTD / manual baseline table, stated priorities, competitor context.
4. **Methodology & Assumptions** - scenario assumption table (every lever, every field), calculation approach for each lever.
5. **Lever Breakdown** - per-lever year-1 + long-run + driver breakdown table. Inapplicable levers explained, not omitted.
6. **5-Year Projection** - annual + cumulative savings table.
7. **Risk Assessment** - common deviations + mitigations.
8. **Conclusions & Next Steps** - validate baseline, run one-day simulation, workshop assumptions, schedule deployment readiness review.
9. **Sources & Disclaimer** - NTD source, Spare engine version, NDA-on-request comparable deployments, legal disclaimer.

## Multiple scenarios in one report

Not yet supported in the local renderer - the DS tool's "select multiple scenarios" UI requires re-architecting the PDF flow. For now, render one PDF per scenario and let the SE attach all three to the email if they want a comparison.

## Common failure modes

- **Profile missing or incomplete** - hand off to `agency-intake`, don't try to render.
- **ReportLab not installed and pip install fails** - surface the error and tell the user to run `pip install reportlab --break-system-packages` manually.
- **Output directory not writable** - fall back to `~/.encore/reports/`.

## What this skill does NOT do

- Generate PPTX. (Future enhancement - DS tool supports it; we can add via python-pptx.)
- Email the PDF. (Out of scope - the SE attaches manually.)
- Modify scenario assumptions on the fly. Use `tune-assumptions` first, then come back here.
