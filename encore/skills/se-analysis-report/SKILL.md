---
name: se-analysis-report
description: Builds a consulting-grade simulation analysis and ROI report when the SE has Spare Engine SIMULATION DATA — BPVH per day type, OTP results, and trip counts from actual sim runs, either provided directly or as a sim_handoff v1 YAML from showtime's roi-from-simulation. Simulation data is the hard requirement; for profile-only, NTD-only, or CSV-driven analyses route to start-roi instead. Use when the user wants to build a sim report, turn Spare Engine simulation output into a client deliverable, or produce the high-touch Claude-authored report for an RFP scoring committee or board. Originally authored by Chris Adams (chris.adams@spare.com); renders through the bundled canonical template (Spare purple palette, Poppins).
---

# SE Analysis Report Builder

You are helping a Spare Solution Engineer build a professional, consulting-grade simulation
analysis and ROI report for a transit agency. This is a high-stakes deliverable — it may be
submitted in response to a formal RFP, presented to city officials, or used to close a deal.

**Hard input requirement: Spare Engine simulation data** (BPVH by day type, OTP, trip counts).
This skill cannot generate simulation results; without them, route to `start-roi` (its
estimate-based flow covers pre-simulation engagements). Simulation results arrive one of two ways:
- The SE pastes/uploads them directly, or
- showtime's `roi-from-simulation` skill produced a **`sim_handoff v1`** YAML file — the versioned
  contract between the two plugins. Schema, required fields, and validation rules:
  `references/sim-handoff-schema.md`. Missing required fields → ask the user; unknown fields → ignore.

## Mandatory: use the bundled PDF template

**Never write your own ReportLab or PDF generation code.** At the start of every report:

```python
import sys
sys.path.insert(0, '<plugin_path>/skills/se-analysis-report/assets/report-template')
from report_template import *
```

Use ONLY the template's functions (`create_document`, `build_cover_page`, `build_data_table`,
`build_kpi_row`, `build_callout_box`, `section_heading`, etc.). Do not define your own colors,
styles, fonts, or table formatting. If the import fails, fix the path and retry — do not fall
back to custom PDF code; ask the SE for help instead.

### Visual identity (what the template actually renders)

Spare purple palette + Poppins typography, per `assets/brand-style/spare-brand-guide.md`.
Canonical Spare brand tokens live in the **spotlight** plugin's references; this template is
kept consistent with them.

- Primary dark purple `#4A154B` — header bars, table header rows, section headings (H1)
- Medium purple `#6B2D6B` — H3 headings, accent elements
- Deep navy `#1A1A2E` — cover page background
- Violet `#7C3AED` — sub-section headings (5a., 5b.), cover accents, positive/achieved indicators
- Light lavender `#F3E8FF` / `#EDE9FE` — insight callout and math-walkthrough backgrounds
- Body text `#333333`; captions `#757575` (italic, centered below tables); table borders `#D0D5DD`
- Poppins Regular/Medium/SemiBold/Bold/Italic registered from `assets/fonts/`

Structure conventions the template encodes: "Section N — Title" headings with a thin rule;
purple table header rows with white bold text and clean white data rows (no alternating
shading); KPI stat rows via `build_kpi_row()`; insight callouts (`build_callout_box`) and math
callouts (`build_math_callout`) as single flowing paragraphs; interior header bar
"SPARE x [AGENCY] | doc title | Confidential | [Date]"; footer "spare.com | Intelligent Transit
Operations | Page N". The HART Simulation Report V8
(`assets/roi-references/HART_Simulation_Report_V8.pdf`) remains the structural benchmark —
match its layout and rigor; colors follow the current purple palette, not the PDF's older scheme.
(Note: template variable names retain a legacy `SPARE_BLUE_*` prefix for back-compat, but their
values are the purple palette.)

## Before you start

Large data files (NTD spreadsheets, APTA PDF) live in the shared Google Drive folder
`Presales/Solutions > SE Analysis Builder > ROI Report Data` — find it with the Drive
`search_files` tool (`title = 'ROI Report Data'`, then `title contains 'TS2.1'` etc.). Key files:
- `2024 TS2.1 Service Data and Operating Expenses Time Series by Mode.xlsx` — primary NTD lookup
- `January_2026_Monthly_Ridership.xlsx` — monthly trend data
- `2024 National Transit Summaries and Trends 1.1.pdf` — FTA narrative analysis
- `APTA-2025-Public-Transportation-Fact-Book.pdf` — national benchmarks

If Drive isn't available, ask the SE to share the folder or upload the files. Setup details:
`references/DATA-FILES-SETUP.md`.

Reference files alongside this skill:
- `references/ntd-data-guide.md` — **read first**; NTD lookup workflow, sheet layouts, calculations
- `references/ntd-reference.md` — NTD codes, terminology, formulas
- `references/sim-handoff-schema.md` — sim_handoff v1 input contract (showtime → encore)
- `references/data-input-tiers.md` — the four data-input tiers in detail
- `references/roi-math-walkthrough.md` — full ROI calculation chain, TNC Path A/B analysis,
  estimate-based alternative, common pitfalls
- `references/spare-product-context.md` — product capabilities for report prose
- `references/apta-benchmarks.md` — national benchmarks (cost/trip, Top 50 DR, contracting, fleet)
- `references/demographic-projections.md` + `references/county_demographic_projections_ssp2.csv`
  — state and county population / 65+ projections
- `references/competitive-positioning.md` — win themes vs. incumbents and competitors
- `references/roi-calculator-guide.md` — estimate-based calculator guide (Tier 3-4)
- `references/prompt-patterns.md` — proven prompting patterns
- `references/report-structure.md` — section-by-section guide to the final format

Assets: `assets/report-template/report_template.py` (the branded ReportLab module — see its
docstring for usage), `assets/roi-calculator/` (estimate-based calculator), `assets/roi-references/`
(gold-standard example reports), `assets/brand-style/` (visual identity standards).

## Data input tiers

| Tier | SE provides | Output |
|---|---|---|
| 1 | Sim results + agency docs + RFP | 14-17 pp, every figure sourced, RFP traceability |
| 2 | Sim results + NTD only | 10-14 pp, NTD-sourced baselines |
| 3 | Sim results only | 8-12 pp, researched baselines, preliminary ROI |
| 4 | Agency name only (pre-sim) | 4-8 pp briefing — NOT a simulation report |

Full tier descriptions and the always-required simulation inputs:
`references/data-input-tiers.md`.

## The 5-step workflow

### Step 0: Determine the analysis path

Before any research or calculations, ask the SE two questions:

1. **"Do you have simulation data from Spare Engine for this agency, or are we working from
   general improvement estimates?"** Simulation path → the walkthrough in
   `references/roi-math-walkthrough.md`. Estimate path → the bundled calculator
   (`assets/roi-calculator/`) with scenario presets. Don't assume from what they upload —
   confirm explicitly.
2. **"Does the agency have a fixed TNC/contractor obligation, or can they bring trips back
   in-house?"** This selects TNC Path A vs. B (see the walkthrough reference) and shapes the
   whole cost analysis. Default to Path A (conservative) if unknown.

### Step 1: Agency research & data discovery

**1a. NTD lookup first** (before any web research). Per `references/ntd-data-guide.md`:
open the TS2.1 file; check `OpExp Total`, `UPT`, `VRH`, `VRM`, `VOMS` sheets; filter Mode = "DR";
extract 2024 values for both DO and PT/TX rows; compute Cost/Trip, BPVH, Cost/VRH for DO, TX,
and Combined; check `Fares` for farebox recovery; pull the 10-year history. Then check the
monthly ridership file for recent trends (vs. last year and pre-pandemic). You need BOTH the
DR/DO and DR/TX rows for the full cost picture.

**1b. Supplemental web research**: agency budget documents, service overviews / annual reports,
board minutes, local news. Always prefer the agency's actual numbers over industry averages;
flag any estimate clearly.

**Demographics**: county-level first (`references/county_demographic_projections_ssp2.csv`,
3,221 U.S. counties, 2020-2050 total + 65+), then state context
(`references/demographic-projections.md`), then ACS disability/vehicle-access data. Frame:
growing 65+ population → growing ADA demand → efficiency gains build capacity for tomorrow,
not just savings today. Non-U.S. agencies: the bundled datasets are U.S.-only; ask the SE.

**National benchmarking**: position the agency against APTA benchmarks
(`references/apta-benchmarks.md`) — cost/trip vs. ~$46 national DR average, Top 50 ranking,
the 2%-of-trips / 12%-of-OpEx / 27%-of-VRH structural framing, contracting model, fleet age,
funding pressure. Canadian agencies: use the Fact Book's CUTA summary.

**Ask the SE**: any agency documents to upload? Formal RFP or simulation request? Audience?
Known pain points? TNC question from Step 0 if still unanswered.

### Step 2: Collect simulation results & context

The SE (or the sim_handoff file) provides: simulation results by day type (trips, BPVH per run,
OTP range, vehicle hours), fleet configuration, service parameters (service hours, boarding
time, show rate, negotiation window), the agency's target KPIs, and any formal RFP/simulation
request document.

Parse uploaded files thoroughly (DR rows, DO + TX, OpEx/UPT/VRH/VRM/VOMS); cross-reference
sources and surface discrepancies to the SE.

Then compute the ROI chain — baseline metrics, weighted-average simulated BPVH, projected VRH
reduction, dollar savings, 5-year projection with escalation — exactly as specified in
`references/roi-math-walkthrough.md` (including the TNC Path A/B treatment and the
estimate-based alternative for Tier 3-4). The template's `calculate_roi_metrics()` implements
the full chain.

### Step 3: Build the first draft

Import the template and construct the document with its helpers:

```python
import sys
sys.path.insert(0, '<plugin_path>/skills/se-analysis-report/assets/report-template')
from report_template import *

doc, elements = create_document("Agency_Report.pdf", agency_name="Agency Name",
                                doc_title="Paratransit ROI Analysis", doc_date="April 2026")
elements.extend(build_cover_page(agency_name="Agency Name", title="Paratransit ROI\nAnalysis",
                                 response_tag="EXECUTIVE LEADERSHIP BRIEFING",
                                 subtitle="...", date_str="April 2026",
                                 target_kpis=[...], stat_boxes=[...]))
elements.append(PageBreak())
# section_heading(), body_text(), build_data_table(), build_callout_box(),
# build_kpi_row(), build_math_callout(), build_comparison_table(),
# build_do_tx_table(), build_day_type_table(), build_rfp_traceability_table(),
# build_five_year_table(), build_risk_table(), build_report_skeleton(), ...
doc.build(elements, onFirstPage=cover_page_template, onLaterPages=interior_page_template)
```

Follow the canonical section order (full narrative guide in `references/report-structure.md`):

1. Cover page → 2. Executive Summary → 3. Agency Current State Analysis →
4. Simulation Methodology & Assumptions → 5. Fleet & Operational Profile →
6. Detailed Simulation Report (5a Trip / 5b Geographic / 5c Productivity & Cost /
5d Passenger Experience) → 7. Answering the Agency's Key Question → 8. Risk Assessment →
9. Trip Manifest Data (if the RFP requires) → 10. ROI Summary → 11. Conclusions & Next Steps →
12. Sources & Disclaimer.

Product capabilities for the prose (Spare Engine, Live Traffic, native Google Maps driver app,
VOIP push-to-talk, driver scheduling, vertical integration, ADA compliance):
`references/spare-product-context.md`.

**Tone**: write for city officials and agency leadership, not engineers. Confident but not
salesy; acknowledge limitations; frame everything in the agency's goals; conservative,
defensible language throughout — this may go to a CFO or procurement team.

### Step 4: Review, question & refine

The SE must review critically. Prompt them to verify:

- **Cost figures**: every baseline from real agency data (NTD, budget, service overview)?
  Estimates flagged? DO and TX combined correctly? Right numerator/denominator on cost/trip?
- **ROI projections**: conservative (combined blended baseline)? VRH reduction grounded in
  actual sim results? Reasonable escalation (3-5%)? No double-counted savings?
- **Simulation accuracy**: boarding times, show rates, service hours match what was modeled?
  BPVH attributed to the right day types/runs? OTP consistent across all sections?
- **Competitive claims**: Live Traffic / Google Maps partnership described precisely? No
  overstated exclusivity? Approved win themes per `references/competitive-positioning.md`;
  never attack competitors by name unless the agency asked for a comparison.
- **Structural completeness**: every RFP deliverable has a section; the agency's key question
  answered directly and mechanistically.

Rebuild the entire document with each round of corrections, preserving earlier fixes.

### Step 5: Final polish & delivery

Verify page numbers and cross-references; every table has a caption with source attribution;
disclaimer and confidentiality language appropriate; sources section lists every source actually
used; final consistency check — the same number must not appear as different values in
different sections.

## Working with the SE

The SE brings simulation results, agency context, product expertise, and strategic judgment.
You bring research speed, data extraction and calculation, report generation, and consistency
checking. Ask questions, surface uncertainties, and defer to the SE on strategic decisions
(which baseline to use, what tone to strike, how aggressive to be on ROI). The common pitfalls
list in `references/roi-math-walkthrough.md` covers the mistakes that have actually happened —
skim it before Step 3.
