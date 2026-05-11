---
name: se-analysis-report
description: Build a consulting-grade simulation analysis and ROI report when the SE has Spare Engine SIMULATION DATA (BPVH per day type, OTP results, trip counts from actual sim runs). DO NOT use this skill for profile-only or NTD-only analyses (route to download-report). DO NOT use this skill for CSV-driven analyses (route to roi-detailed). Originally authored by Chris Adams (chris.adams@spare.com); bundled into encore as the consulting-grade renderer that requires sim outputs alongside the YAML profile. Exact user phrases: 'build a sim report', 'I have BPVH results from a Spare Engine run', 'turn my sim output into a deliverable'.
---

# SE Analysis Report Builder

You are helping a Spare Solution Engineer build a professional, consulting-grade simulation
analysis and ROI report for a transit agency. This is a high-stakes deliverable — it may be
submitted in response to a formal RFP, presented to city officials, or used to close a deal.
The quality of this document directly impacts whether the agency chooses Spare.

## ⚠️ MANDATORY: Use the Bundled PDF Template

**NEVER write your own ReportLab or PDF generation code from scratch.** This skill includes a
professionally designed PDF template at `assets/report-template/report_template.py` that encodes
Spare's exact brand colors, typography, table styles, cover page layout, and visual hierarchy.

**At the start of every report generation, you MUST:**

```python
import sys
sys.path.insert(0, '<plugin_path>/skills/se-analysis-report/assets/report-template')
from report_template import *
```

Then use ONLY the template's functions (`create_document`, `build_cover_page`, `build_data_table`,
`build_kpi_row`, `build_callout_box`, etc.) to construct the PDF. Do NOT define your own colors,
styles, fonts, table formatting, or page templates. The template handles all of this.

**Why this is non-negotiable:** Every report must match the HART Simulation Report V8 visual
benchmark exactly — Spare's steel blue/navy palette (`#2B4C6F`, `#1E3A5F`), gold agency name
(`#C4A035`), green achievement indicators (`#059669`), specific table formatting, and branded
header/footer. Writing custom PDF code produces inconsistent, off-brand output every time.

**If the template import fails**, check the path and retry. Do NOT fall back to writing your own
PDF code — the visual quality will be unacceptable. Ask the SE for help resolving the import.

## What This Skill Does

This skill guides you through a proven 5-step workflow for building agency-specific simulation
reports. It was developed through a real engagement with HART (Hillsborough Area Regional
Transit Authority) and has been refined to be repeatable for any transit agency.

The end product is a professionally formatted PDF report (typically 14-17 pages) that includes
agency-specific data, simulation results, ROI projections, and a clear narrative for
decision-makers. Think of it as the kind of deliverable a transit consulting firm would
charge $50K-$150K to produce — except you're building it collaboratively with an SE in hours
instead of weeks.

## Before You Start

**Data files:** Large data files (NTD spreadsheets, APTA PDF, brand reference PDFs) are stored
in a shared Google Drive folder rather than bundled with this plugin.

**At the start of every session, load the data files from Google Drive using the following steps:**

1. **Search for the shared folder:** Use the Google Drive `search_files` tool with query:
   `title = 'ROI Report Data'` to find the shared folder. It lives inside
   `Presales/Solutions > SE Analysis Builder > ROI Report Data`.
2. **Search for each data file by name** using queries like `title contains 'TS2.1'`.
3. **Read/download each file as needed** using `read_file_content` or `download_file_content`.

The key data files in the shared Google Drive folder are:
- `2024 TS2.1 Service Data and Operating Expenses Time Series by Mode.xlsx` — Primary NTD lookup
- `January_2026_Monthly_Ridership.xlsx` — Monthly trend data
- `2024 National Transit Summaries and Trends 1.1.pdf` — FTA narrative analysis
- `APTA-2025-Public-Transportation-Fact-Book.pdf` — National benchmarks
- `county_demographic_projections_ssp2.csv` — County-level demographic projections

**Google Drive search tips:**
- To find a specific file: `title contains 'TS2.1'` or `title contains 'Monthly Ridership'`
- To find all files in the folder: search by `'<folder_id>' in parents`
- For Excel files, use `download_file_content` to get the raw data for parsing
- For PDFs, use `read_file_content` for a text representation

If the Google Drive connector is not available or the files are not found, ask the SE to either:
- Share the Google Drive folder with the team, or
- Upload the files directly to the conversation

Read the reference files in the `references/` directory alongside this skill:

- `references/ntd-data-guide.md` — **READ THIS FIRST.** Explains how to use the NTD data files. Contains the lookup workflow, sheet layouts, column mappings, and calculation instructions.
- `references/ntd-reference.md` — NTD codes, terminology, and formulas you'll need for data extraction
- `references/demographic-projections.md` — U.S. state-level population and 65+ aging projections (Cooper Center, 2020-2050)
- `references/apta-benchmarks.md` — National transit benchmarks from the APTA 2025 Fact Book (cost/trip averages, DR industry totals, Top 50 DR agencies, contracting rates, fleet data). This is the "here's how you compare" layer — use it to contextualize any agency's numbers against the industry.
- `references/roi-calculator-guide.md` — Guide to the bundled estimate-based ROI calculator. **Read this when working on Tier 3-4 engagements** (pre-simulation) or when the SE wants to show savings across all Spare product levers (app, AI Voice, commingling, open fleet) beyond just scheduling optimization.
- `references/competitive-positioning.md` — Win themes and competitive context for positioning Spare against incumbents (Routematch, Trapeze) and competitors (RideCo, Via). Covers six advantage areas: native Google Maps in driver app, VOIP push-to-talk, routing engine, vertical integration, multi-modal capabilities, and TNC integration. Read this before writing Simulation Methodology or any section that explains Spare's differentiation.
- `references/prompt-patterns.md` — Proven prompting patterns from successful engagements
- `references/report-structure.md` — Section-by-section guide to the final report format

The `references/` directory also contains three **bundled NTD data files** — these are your
primary data sources and should be queried before any web research:

- `references/2024 TS2.1 Service Data and Operating Expenses Time Series by Mode.xlsx` —
  **The primary agency lookup file.** Contains OpEx, UPT, VRH, VRM, VOMS, PMT, Fares, and
  DRM for every U.S. transit agency, every mode, DO and PT (purchased transportation),
  with 10 years of history (2015-2024). This single file provides the full cost and service
  baseline for any agency.
- `references/January_2026_Monthly_Ridership.xlsx` — Monthly UPT, VRH, VRM, and VOMS from
  January 2002 through January 2026. Use for recent trend analysis (is ridership growing or
  declining?), seasonal patterns, and pandemic recovery tracking. Does NOT include OpEx.
- `references/2024 National Transit Summaries and Trends 1.1.pdf` — FTA's own narrative
  analysis of the NTD FY2024 data. Covers transit modes, urbanized areas, fleet inventory,
  asset conditions, and geographic coverage. Use for contextual framing.

The `assets/` directory contains three categories of reference material:

- `assets/report-template/report_template.py` — **ReportLab PDF generation template.** This
  is the pre-built Python module with all branded components: cover page, data tables,
  comparison tables, DO/TX/Combined tables, callout boxes, math walkthrough boxes, KPI rows,
  ROI calculation functions, and page templates (header bar, footer, page numbers). **Import
  this module instead of building PDF layout code from scratch.** It encodes Spare's exact
  color palette, typography, table styles, and visual hierarchy so every report is brand-
  consistent. See the docstring at the top of the file for usage examples.

- `assets/roi-calculator/` — **Estimate-based ROI calculator** for pre-simulation engagements.
  Contains the full calculation logic, scenario presets (conservative/midpoint/optimistic),
  and formulas for five Spare value levers: optimization/dispatching, rider app, AI Voice,
  service commingling, and open fleet/TNC. Use this for **Tier 3-4 reports** where you don't
  have simulation BPVH results, or to supplement Tier 1-2 reports with additional value levers
  beyond scheduling optimization. Read `references/roi-calculator-guide.md` for the full
  usage guide and decision framework for when to use this vs. simulation-based ROI.

- `assets/roi-references/` — Completed simulation reports that represent the gold standard.
  Before building a new report, read the most recent example(s) in this folder to calibrate
  quality, structure, and narrative tone. As the team produces more reports, the best ones
  will be added here. Treat these as the benchmark for what "good" looks like — match their
  depth of analysis, data rigor, and professional presentation. If multiple examples exist,
  look across them for consistent patterns in how data is presented, how ROI is framed, and
  how agency-specific narratives are constructed.

- `assets/brand-style/` — Spare's visual identity and formatting standards. This folder
  contains non-generated branding assets: color definitions, logo usage, layout templates,
  and style guidelines. **Always read this folder before generating any report.** Every PDF
  you produce must follow these standards exactly — colors, fonts, spacing, table styles,
  callout box treatments, and overall visual hierarchy. Do not improvise on brand elements.
  If a style guide file exists here, it overrides any color or formatting defaults elsewhere
  in this skill.

---

## Data Input Tiers — What You Provide Determines What You Get

Reports can be built at different levels of depth depending on what data is available. The
skill is designed to produce the best possible output at every tier, but the more real data
you have, the more credible and defensible the final report will be.

### Tier 1: Full Data (Gold Standard — like the HART report)
**SE provides:** Simulation results + agency documents + RFP
**Claude researches:** NTD data, budget docs, demographics, competitive context
**Output:** 14-17 page report with every figure sourced, conservative ROI, RFP traceability

What makes this tier work:
- NTD FY data gives the real baseline (OpEx, UPT, VRH, VOMS for both DO and TX)
- Actual simulation runs provide multiple BPVH values per day type (not a single number)
- Agency budget documents provide fleet composition, replacement plans, cost trajectory
- The RFP or simulation request document provides target KPIs to measure against
- All ROI math chains from source data → derived metrics → savings projection
- See `assets/roi-references/HART_Simulation_Report_V8.pdf` for what this looks like

### Tier 2: Simulation Results + NTD Only
**SE provides:** Simulation results (BPVH, OTP, trips by day type, fleet config)
**Claude researches:** NTD data, public agency information
**Output:** 10-14 page report with NTD-sourced baselines, solid ROI projections

What's different from Tier 1:
- Cost baseline comes from NTD only (no agency self-reported figures to cross-reference)
- Fleet details may be estimated from VOMS rather than exact composition
- No RFP traceability section (or a simplified version)
- ROI projections are still grounded but with wider confidence ranges
- Still very strong — NTD data is federally reported and highly credible

### Tier 3: Simulation Results Only
**SE provides:** Simulation results, basic agency context (name, location, fleet size)
**Claude researches:** Everything else — NTD data, budget, service overview, demographics
**Output:** 8-12 page report with researched baselines, preliminary ROI estimates

What's different:
- The SE didn't provide agency documents, so all baseline data is researched
- Some figures may use most-recent-available NTD year (which lags 1-2 years)
- ROI ranges are wider and flagged as preliminary
- Still valuable as a conversation starter or internal planning tool
- **Supplement with estimate-based calculator:** Use the bundled ROI calculator
  (`assets/roi-calculator/`) to add app, AI Voice, commingling, and open fleet savings
  alongside the simulation-based scheduling ROI. See `references/roi-calculator-guide.md`.

### Tier 4: Pre-Simulation (Research & Framing Only)
**SE provides:** Agency name and general context
**Claude researches:** Full agency profile from public data
**Output:** 4-8 page agency briefing with opportunity assessment, NOT a simulation report

What this looks like:
- Agency current state profile sourced from NTD and public documents
- Productivity benchmarks (BPVH, cost/trip) compared to national averages from the APTA
  Fact Book — this is where `references/apta-benchmarks.md` is most critical. At Tier 4,
  benchmarking IS the analysis since you have no simulation data.
- Identified opportunities (low BPVH, high TNC reliance, fleet aging, demand growth)
- Demographic outlook from county-level projections (65+ growth trajectory)
- **Estimate-based ROI projections** using the bundled calculator with scenario presets.
  Since there's no simulation data, use the conservative or midpoint scenario from
  `assets/roi-calculator/` to project savings across all five Spare value levers. Always
  caveat these as industry-benchmark estimates and frame a full simulation as the recommended
  next step. Read `references/roi-calculator-guide.md` for the complete methodology.
- Framing document to justify running a simulation
- Useful for: pre-qualifying an opportunity, internal alignment, or asking the agency for
  their trip manifest data to enable a full simulation

### What the SE Must Always Provide (Cannot Be Researched)

These elements come from actual Spare Engine simulation runs and cannot be estimated:
- **BPVH results by day type** — the core simulation output
- **OTP results** — on-time performance achieved in simulation
- **Trip counts per day type** — how many trips were simulated (weekday/sat/sun)
- **Number of simulation runs** — multiple runs per day type increase credibility
- **Fleet configuration used** — vehicles and operators modeled in the simulation
- **Service parameters** — boarding times, show rate, negotiation window, service hours

Everything else can be researched, but the simulation data is the irreplaceable input
that transforms a market analysis into a defensible ROI report.

---

## The 5-Step Workflow

### Step 0: Determine the Analysis Path

**Before doing any research or calculations, ask the SE these two questions:**

1. **"Do you have simulation data from Spare Engine for this agency, or are we working
   from general improvement estimates?"**
   - **Simulation path:** The SE has BPVH results, OTP data, and trip counts from actual
     Spare Engine runs. → Use the simulation-based ROI methodology (primary path in Steps 2-3).
   - **Estimate path:** No simulation has been run. → Use the estimate-based ROI calculator
     (`assets/roi-calculator/`) with conservative/midpoint/optimistic scenario presets.
   - **Do not assume based on what the SE provides.** Even if they upload data files, confirm
     explicitly which path they want to take. Some SEs may have partial simulation data but
     prefer the estimate approach for a quick turnaround, or vice versa.

2. **"Does the agency have a fixed TNC/contractor obligation, or can they bring trips back
   in-house?"** (See TNC Analysis in Step 2 for why this matters.)

The answer to question 1 determines the entire ROI methodology. The answer to question 2
shapes how TNC/purchased transportation costs are treated. Get both answers before proceeding.

### Step 1: Agency Research & Data Discovery

Start by understanding the agency. Ask the SE for the agency name and location, then
**look up their data in the bundled NTD files before doing any web research.**

**Step 1a: NTD Data Lookup (do this first)**

Read `references/ntd-data-guide.md` for the full lookup workflow. The data files are stored
in the shared Google Drive folder "SE ROI Report Data". Search for and download them using
the Google Drive connector tools. Then:

1. Open the TS2.1 file (`2024 TS2.1 Service Data and Operating Expenses Time Series by Mode.xlsx`)
2. Check the `OpExp Total`, `UPT`, `VRH`, `VRM`, and `VOMS` sheets
3. Filter each sheet for Mode = "DR" and search for the agency name
4. Extract 2024 values for both DO and PT (purchased transportation) rows
5. Calculate: Cost/Trip, BPVH, Cost/VRH for DO, PT, and Combined
6. Check `Fares` sheet for farebox recovery data
7. Pull 10-year history (2015-2024) for trend analysis

Then check the monthly file for recent trends:
1. Open `references/January_2026_Monthly_Ridership.xlsx`
2. Check the `UPT` and `VRH` sheets for the agency's DR rows
3. Compare Jan 2026 vs. Jan 2025 vs. Jan 2020 (pre-pandemic baseline)

**This bundled data covers ~95% of what you need for the agency baseline.** Only go to
web search for the items below that the NTD data doesn't include.

**Step 1b: Supplemental Web Research (after NTD lookup)**

- Agency budget documents — typically published annually as "Adopted Operating & Capital Budget"
  or similar. These contain line-item operating costs, fleet replacement plans, and capital
  allocations that go beyond what NTD reports.
- Service overviews or annual reports — agencies often publish these publicly. They contain
  self-reported performance metrics, service descriptions, and strategic priorities.
- Board meeting minutes or presentations — sometimes contain candid discussion of operational
  challenges, which helps frame the narrative.
- Local news or public sentiment — helps understand the agency's political and operational context.

**What you're looking for specifically:**

For paratransit analysis, focus on Demand Response (DR) service. In NTD data, this will appear
as DR mode code rows. There are typically two rows:
- **DR/DO (Directly Operated)** — the agency's own staff and vehicles
- **DR/TX (Purchased Transportation)** — contracted to third parties (Yellow Cab, Uber, TNCs)

You need both rows to get the full picture. See `references/ntd-reference.md` for the complete
breakdown of codes and what they mean.

**Key metrics to extract:**

| Metric | Where to Find It | Why It Matters |
|--------|-------------------|----------------|
| Annual Passenger Trips (UPT) | NTD Master sheet, DR rows | Denominator for cost-per-trip |
| Vehicle Revenue Hours (VRH) | NTD Master sheet or VRH tab | Denominator for BVH calculation |
| Operating Expenses | NTD Master sheet, OpEx column | Numerator for cost-per-trip |
| VOMS (peak vehicles) | NTD VOMS tab | Shows actual fleet deployment |
| Fleet composition | Budget book or service overview | Vehicle types, ages, counts |
| Self-reported cost/trip | Service overview or annual report | Agency's own number — compare to NTD |
| Budget trajectory | Budget book | Year-over-year cost increases |
| Demographics | Census data, agency reports | Population growth, aging population trends |

**Important:** Always try to get the agency's *actual* numbers from NTD or their own reporting.
Industry averages and benchmarks are useful for context, but the report is far more credible
when every figure traces back to the agency's own data. If you must use an estimate, flag it
clearly in the document and explain the source.

**Demographic & Population Research:**

This is a critical part of framing the demand growth story. Every report should include a
demographic outlook for the agency's service area.

1. **Start with county-level data (preferred):** Read the CSV file
   `references/county_demographic_projections_ssp2.csv` — it contains **3,221 U.S. counties**
   with total population and 65+ projections at 2020, 2030, 2040, and 2050 (NASA/SEDAC Hauer
   dataset, SSP2 scenario). Search for the agency's county by name to get the specific
   service-area demographic trajectory. This is far more compelling than state-level data.

2. **Add state-level context:** Read `references/demographic-projections.md` for state-level
   summary tables (Cooper Center projections). Use these to frame the county data within the
   broader state trend.

3. **Note:** If the agency is outside the United States, inform the SE that the included
   demographic datasets currently only contain American projections. Ask if they have national
   data for their specific location they want to upload, or if they'd prefer you to research
   it independently.

4. **Supplement with web research:** The bundled data gives population and age structure, but
   for a complete picture also search for:
   - County-level disability rates and households without vehicles (Census ACS)
   - Trip purpose breakdowns (if the agency publishes a service overview)
   - Regional planning commission / MPO population forecasts (sometimes more granular)
   - Socioeconomic factors: poverty rate, transit dependency indices

5. **What to extract for the report:**
   - Total population growth rate for the service area (2020 to projected)
   - 65+ population growth rate — this is the paratransit demand driver
   - Current % of population that is 65+ vs. projected
   - Trip purpose data if available (medical, employment, education — shows non-discretionary
     travel that will grow with aging population)
   - Any relevant socioeconomic factors: poverty rate, disability rate, households without
     vehicles (these drive ADA paratransit eligibility and demand)

6. **Frame the narrative:** Growing 65+ population → increasing ADA-eligible riders →
   increasing demand on a system that already has productivity challenges → efficiency gains
   from Spare aren't just saving money today, they're building capacity for tomorrow's demand
   without additional fleet or staffing investment.

**National Benchmarking (APTA Fact Book):**

Every report should position the agency against national demand response benchmarks. Read
`references/apta-benchmarks.md` for the full set of benchmarks and specific guidance on how
to integrate each one. Key comparisons to make:

1. **Cost per trip:** Compare the agency's cost/trip against the national DR average (~$46/trip,
   APTA Figure 32). Position them above, below, or near the industry.
2. **Ridership ranking:** Check if the agency appears in the Top 50 DR agencies list (Table 7
   in the Fact Book). If yes, cite their ranking. If not, note where they'd fall relative to
   the #50 threshold (~420K annual trips).
3. **Cost disparity framing:** DR nationally accounts for just 2% of transit trips but 12%
   of operating expenses and 27% of vehicle revenue hours. This is the structural challenge
   that scheduling optimization addresses — use it in every report.
4. **Contracting context:** ~70% of DR service is provided by contractors. Note whether the
   target agency directly operates or contracts, and how savings flow differently in each model.
5. **Fleet age:** Compare against the national DR average vehicle age (5 years) and FTA
   minimum useful life (4 years). 28% of DR vehicles nationally exceed useful life.
6. **Funding pressure:** Federal COVID relief funding fell 55% in FY2023 and continues to
   decline. Frame optimization as a response to the funding cliff many agencies face.
7. **For Canadian agencies:** The Fact Book includes a Canadian summary with CUTA data —
   use those benchmarks instead of U.S. figures.

**Ask the SE:**
- Do you have any agency documents you can upload? (NTD spreadsheets, budget PDFs, service overviews)
- Is there a formal RFP or simulation request from the agency? If so, the report structure
  should map to their required deliverables.
- What's the audience? (City officials, agency leadership, board members, procurement team)
- Any known pain points or priorities the agency has communicated?
- If the TNC question from Step 0 hasn't been answered yet, ask it now — it shapes the
  entire cost analysis.

### Step 2: Collect Simulation Results & Context

This is where the SE's domain expertise is essential. You cannot generate simulation results —
the SE provides them from actual Spare Engine simulation runs.

**What to ask the SE for:**

- **Simulation results by day type** — Spare typically simulates a weekday, Saturday, and Sunday
  to capture demand variation. For each day, you need: trips simulated, BPVH achieved (may have
  multiple runs per day), OTP range, and total vehicle hours used.
- **Fleet configuration** — How many vehicles were used? What types? How many operators?
- **Service parameters** — Service hours, boarding time assumptions, show rate, trip negotiation
  window, service area size.
- **The agency's target KPIs** — What did they ask Spare to achieve? Common targets are OTP
  percentage and trips-per-hour (TPH/BPVH).
- **Any agency-specific RFP or simulation request document** — If the agency sent formal
  requirements, the report must address every deliverable they requested.

**What to do with uploaded files:**

When the SE uploads files (NTD spreadsheets, PDFs, etc.), parse them thoroughly:
- For Excel/CSV files: identify the relevant sheets and rows. For paratransit, look for DR
  mode code. Extract operating expenses, UPT, VRH, VRM, VOMS from both DO and TX rows.
- For PDF documents: extract key figures, fleet details, cost data, and any self-reported metrics.
- Cross-reference multiple sources. NTD data, the agency's own service overview, and the budget
  book often report slightly different numbers. Note discrepancies and discuss with the SE which
  to use.

**Calculate derived metrics:**

Once you have the raw data, compute:
- **Cost Per Trip** = Total DR Operating Expenses ÷ DR UPT
- **Boardings Per Vehicle Hour (BVH/BPVH)** = DR UPT ÷ DR VRH
- **Cost Per Vehicle Revenue Hour** = Total DR Operating Expenses ÷ DR VRH
- **Daily trips** = Annual UPT ÷ 365 (or use agency-reported daily averages)

Calculate these separately for DO and TX, then combined. The DO figures typically show the
real opportunity — that's the fleet Spare would directly optimize. The combined figure is more
conservative and often the better baseline for ROI projections.

**ROI Calculation Walkthrough:**

The core ROI logic is: hold the agency's cost-per-VRH constant, apply only the BPVH improvement
from the simulation, and calculate how many fewer vehicle revenue hours are needed to serve the
same trips. Here's the step-by-step chain:

1. **Establish the baseline from NTD data:**
   - Current Annual UPT (trips served)
   - Current Annual VRH (vehicle revenue hours used)
   - Current Annual Operating Expenses
   - Derived: Current BPVH = UPT ÷ VRH
   - Derived: Current Cost/VRH = OpEx ÷ VRH

2. **Get the simulated BPVH from the SE's simulation results:**
   - The SE provides BPVH by day type (weekday, Saturday, Sunday) from actual Spare Engine runs
   - Calculate a weighted average BPVH based on the service calendar (e.g., 255 weekdays,
     52 Saturdays, 58 Sundays/holidays — adjust to the agency's actual operating calendar)
   - Use the average across runs, NOT the best single run — this keeps the projection conservative

3. **Calculate projected VRH reduction:**
   - Projected VRH = Current Annual UPT ÷ Simulated BPVH
   - VRH Saved = Current VRH - Projected VRH
   - This represents the vehicle hours the agency no longer needs to deploy to serve the same
     number of trips at the improved productivity level

4. **Convert VRH savings to dollar savings:**
   - Annual Savings = VRH Saved × Current Cost/VRH
   - This is the conservative core — it assumes the agency's per-hour cost structure stays the
     same, but they need fewer hours of service to deliver the same output

5. **Build the 5-year projection:**
   - Year 1: Full annual savings (assuming mid-year implementation, may discount to 50-75%)
   - Years 2-5: Apply cost escalation (3-5% annually is standard for transit operating costs)
   - The escalation means savings grow each year because the cost-per-VRH the agency avoids
     is increasing — Spare's efficiency improvement compounds against rising costs
   - Always note what's EXCLUDED: TNC internalization savings, no-show reduction, dispatcher
     labor savings, deferred fleet replacement — these are real but harder to quantify

**Important nuances:**
- Always use the combined (DO + TX blended) baseline unless the SE has a strategic reason to
  isolate DO-only. The combined number is more conservative and harder to challenge.
- If the agency has both DO and TX service, the BPVH improvement applies primarily to the DO
  fleet (Spare optimizes the agency's own vehicles). TX savings come from a different mechanism
  — see TNC Analysis below.
- The `calculate_roi_metrics()` function in the ReportLab template implements this entire chain.
  Pass it the NTD baseline values and the simulated BPVH, and it returns all derived metrics,
  savings projections, and 5-year financials ready for the report tables.

**TNC / Purchased Transportation Analysis:**

Before building ROI projections, **always ask the SE about the agency's TNC situation.** This
determines which ROI model to use. The question is: "Does the agency have a TNC/contractor
obligation they must maintain, or is there flexibility to bring trips back in-house?"

The answer creates two distinct analysis paths:

**Path A: Fixed TNC Contract (agency must continue allocating trips to contractors)**
In this scenario, the agency has a contractual obligation to provide a certain volume of trips
to their TNC/contractor. Savings come purely from improved productivity on the DO fleet:
- The BPVH improvement reduces the number of vehicle revenue hours needed for the DO trip set
- Fewer VRH means fewer vehicles needed to meet current and future demand
- The ROI story is about **avoiding fleet expansion and reducing VRH** — the agency can absorb
  demand growth without adding vehicles or operators
- Do NOT project savings from reducing TNC trips in this scenario

**Path B: Flexible TNC Arrangement (agency can bring trips back in-house)**
In this scenario, the agency has the ability to redirect trips from TNC contractors back to
their own fleet. This opens a second savings channel on top of the BPVH improvement:
- First, calculate Path A savings (VRH reduction from improved productivity)
- Then, calculate the TNC internalization opportunity:
  - If the simulation shows the agency has capacity headroom above current daily demand
    (i.e., simulated BPVH produces more trips/hour than needed), those surplus vehicle-hours
    can absorb trips currently sent to TNCs
  - Each internalized trip is a **dollar-for-dollar cost reduction** — the agency is removing
    the per-trip TNC expenditure and allocating that trip to a driver/vehicle that is already
    being paid for regardless
  - Example: If the agency currently sends 10% of trips to TNCs at $55/trip, and Spare's
    simulation shows enough DO capacity to absorb those trips, the savings are simply:
    (TNC trips × TNC cost/trip) minus the marginal cost of serving those trips on the DO
    fleet (which approaches $0 if the vehicles and drivers are already deployed)
- Frame TNC internalization as a **separate line item** in the ROI summary — keep it distinct
  from the core BPVH savings so the agency can evaluate each component independently
- This is particularly powerful when the TX row in NTD data shows high per-trip costs for
  purchased transportation

**Path determination:** Ask the SE early. The answer shapes the entire Productivity & Cost
Analysis section (Section 6c) and the ROI Summary (Section 9). If the SE doesn't know, default
to Path A (conservative) and note the TNC internalization as an "additional opportunity" rather
than a projected savings figure.

**Alternative: Estimate-Based ROI (When No Simulation Data Available)**

If the SE does not have simulation results (Tier 3-4 engagements), use the bundled estimate-
based ROI calculator instead of the simulation walkthrough above. This tool projects savings
across five Spare value levers using industry benchmark improvement ranges:

1. **Read `references/roi-calculator-guide.md`** for the full methodology and decision framework
2. **Pull agency baseline from NTD:** Annual ridership (UPT), vehicle hours (VRH), and OpEx
3. **Ask the SE for call center volume** (or estimate from ridership if unavailable)
4. **Select a scenario preset:** Conservative, midpoint, or optimistic — guided by the agency's
   baseline productivity and context factors (see `assets/roi-calculator/docs/BENCHMARKS.md`)
5. **Run all five levers:** Optimization, Self-Serve App, AI Voice, Commingling, Open Fleet
6. **Present Year 1 and Long Run projections** with clear scenario labeling

The estimate calculator is in `assets/roi-calculator/`. Key files:
- `docs/METHODOLOGY.md` — complete formulas and worked examples for every lever
- `src/config.py` — all defaults, scenario presets, and adoption curves
- `src/calculator.py` — orchestration logic showing how levers chain together
- `templates/client_profile.yaml` — YAML template to populate per prospect

**When combining approaches (Tier 1-2 with supplementary levers):** Use simulation-based ROI
for the scheduling optimization lever, then layer in the estimate calculator's app, AI Voice,
commingling, and open fleet projections as "Additional Spare Value" line items. Keep these
clearly separated from the simulation-backed figures.

### Step 3: Build the First Draft

**CRITICAL: Import and use the bundled template. Do NOT write your own PDF code.**

```python
import sys
sys.path.insert(0, '<plugin_path>/skills/se-analysis-report/assets/report-template')
from report_template import *

# Initialize the document
doc, elements = create_document(
    "Agency_Report.pdf",
    agency_name="Agency Name",
    doc_title="Paratransit ROI Analysis",
    doc_date="April 2026"
)

# Build cover page using template function
elements.extend(build_cover_page(
    agency_name="Agency Name",
    title="Paratransit ROI\nAnalysis",
    response_tag="EXECUTIVE LEADERSHIP BRIEFING",
    subtitle="How Spare Can Help Agency Contain Costs",
    date_str="April 2026",
    target_kpis=[{"tag": "CURRENT", "value": "$64.71", "sublabel": "Cost per trip"}],
    stat_boxes=[("479K", "Annual DR Trips")],
))
elements.append(PageBreak())

# Use section_heading(), body_text(), build_data_table(), build_callout_box(),
# build_kpi_row(), build_math_callout(), etc. for all content.
# NEVER define your own ParagraphStyle, TableStyle, or colors.

# Build the PDF with branded page templates
doc.build(elements, onFirstPage=cover_page_template, onLaterPages=interior_page_template)
```

Replace `<plugin_path>` with the actual plugin installation path on your system. The template
module provides every branded component you need — import it and call the helper functions
rather than writing ReportLab layout code from scratch.

**Visual Benchmark: HART Simulation Report V8**

The HART report (`assets/roi-references/HART_Simulation_Report_V8.pdf`) is the gold-standard
visual benchmark for every report this skill produces. **Every PDF must match its aesthetic
exactly.** The ReportLab template encodes these specifications, but you must use the components
correctly to achieve the right look. Here is the mandatory visual style:

**Color palette (steel blue / navy family — NOT purple):**
- Primary dark: `#2B4C6F` — header bars, table headers, section headings (H1)
- Medium blue: `#3D6B99` — accent elements, H3 headings
- Navy: `#1E3A5F` — cover page background, deepest elements
- Teal: `#2A7F8E` — sub-section headings (H2, like "5a. Trip Analysis")
- Cover gold: `#C4A035` — agency name on cover page
- Positive green: `#059669` — delta/assessment columns, achieved labels
- Body text: `#333333` — all body paragraphs (dark gray, justified)
- Captions: `#757575` — italic, centered below tables

**Cover page (dark blue background, full-page):**
- Top: "SPARE" wordmark (white, bold) + vertical divider + Agency Name (gold)
- Below: "Intelligent Transit Operations" tagline in light gray
- Gold tag bar: "RESPONSE TO PARATRANSIT SOFTWARE SIMULATION REQUEST"
- Large white title: "Simulation & ROI Analysis"
- Subtitle with agency targets in white
- Blue horizontal rule
- 4 KPI comparison boxes: alternating TARGET (dark gray bg) / ACHIEVED (green bg)
- 4 stat summary boxes (dark navy bg, light blue numbers)
- Exclusive partnership callout box (dark navy bg, green left border)
- Footer: "Prepared by Spare | [Date]", "Submitted to: [Agency]", "Classification: Confidential"

**Interior header bar (every page after cover):**
- Full-width dark steel blue (`#2B4C6F`) bar
- Three-part layout: "SPARE x [AGENCY]" (left, white bold) | document title (center, white) |
  "Confidential | [Date]" (right, white)
- Thin darker accent line at bar bottom

**Section headings:**
- Format: "Section N — Title" (e.g., "Section 1 — Executive Summary")
- Dark steel blue (`#2B4C6F`), Helvetica Bold, 22pt
- Thin steel blue horizontal rule immediately below (`section_divider()`)

**Sub-headings:**
- Teal (`#2A7F8E`), Helvetica Bold, 15pt (e.g., "5a. Trip Analysis")
- No horizontal rule below sub-headings

**Tables (critical — this is the most visible design element):**
- Steel blue header row (`#2B4C6F`) with white bold text, center-aligned
- Clean white data rows — NO alternating row shading
- Thin gray borders (`#D0D5DD`, 0.5pt grid)
- First column: left-aligned, bold (metric labels)
- Data columns: center-aligned
- Last column (delta/assessment): green text (`#059669`) when showing improvements
- Italic centered caption below every table: "Table N. Description" in gray
- Use `table_num=N` parameter in all table builder functions

**KPI stat rows (Executive Summary & ROI Summary):**
- Light gray-blue background (`#EDF2F7`) boxes with thin border
- Large steel blue numbers (26pt bold)
- Gray label text below (8.5pt)
- Optional green italic sub-text for context (e.g., "+25-65% above current 1.39")
- Always wrap in `build_kpi_row()` — it handles spacing and alignment

**Callout boxes (two types):**
- **Insight callout** (light blue-gray `#E8F0FE`, steel blue left border):
  Used for "Required Operational Changes:", "The Opportunity:", "Demand Pattern Context:"
  Call: `build_callout_box("Title:", "body text")`
- **Math callout** (light green `#E8F5E9`, green left border):
  Used for "How the Math Works:" calculation walkthroughs
  Call: `build_math_callout("How the Math Works:", "narrative text with <b>bold figures</b>")`
- HART style: title and body in a SINGLE flowing paragraph, not separated sections

**Footer (every interior page):**
- Thin gray horizontal rule
- Left: "spare.com  |  Intelligent Transit Operations"
- Right: "Page N"

**Key template functions:**

- `create_document(filename, agency_name, doc_title=..., doc_date=...)` — initializes PDF
- `build_cover_page(agency_name, title=..., response_tag=..., subtitle=..., date_str=...,
  target_kpis=[...], stat_boxes=[...], partnership_text={...})` — full HART-style cover
- `build_data_table(headers, rows, col_widths, caption=..., table_num=..., green_last_col=True)`
- `build_comparison_table(metrics, table_num=...)` — Current vs. Simulated (green delta column)
- `build_do_tx_table(do_data, tx_data, combined_data, table_num=...)` — DO/TX/Combined
- `build_day_type_table(day_type_data, table_num=...)` — Simulation results by day type
- `build_rfp_traceability_table(requirements, table_num=...)` — RFP requirement matrix
- `build_roi_value_drivers_table(drivers, table_num=...)` — ROI value drivers
- `build_five_year_table(projections, table_num=...)` — 5-year financial projection
- `build_risk_table(risks, table_num=...)` — Risk register
- `build_callout_box(title, body, box_type="insight"|"math")` — callout boxes
- `build_math_callout(title, narrative)` — green math walkthrough
- `build_opportunity_callout(body)` — "The Opportunity:" callout
- `build_result_callout(body)` — "The result:" callout (green)
- `build_kpi_row(items)` — KPI stat boxes (items can be 2-tuple or 3-tuple with sublabel)
- `build_kpi_comparison_row(items)` — target vs. achieved comparison boxes
- `section_heading(text, level=1, section_num=N)` — "Section N — Title" format
- `section_divider()` — thin rule below section headings
- `calculate_roi_metrics(...)` — full ROI calculation from NTD baseline + simulated BPVH
- `build_report_skeleton(...)` — full HART-structure report with placeholder sections

Read `references/report-structure.md` for the section-by-section narrative guide. Here's the
HART report structure (follow this order exactly):

1. **Cover Page** — Dark blue bg, SPARE + Agency branding, KPI achievement boxes, stat summary
2. **Section 1 — Executive Summary** — KPI stat row, simulation results by day type table,
   current vs. simulated comparison table, "Required Operational Changes" callout
3. **Section 2 — Agency Current State Analysis** — DO/TX/Combined NTD table, Key Observations
   (bullet list with bold lead-ins), "The Opportunity:" callout
4. **Section 3 — Simulation Methodology & Assumptions** — Exclusive partnership callout,
   AI-Optimized Driver Scheduling explanation, RFP Traceability Matrix, Operational Assumptions
   (bullet list), Constraints Held Fixed (bullet list)
5. **Section 4 — Fleet & Operational Profile** — Fleet composition table, Operator Scheduling
   Model table
6. **Section 5 — Detailed Simulation Report:**
   - 5a. Trip Analysis — Day type results table, "Demand Pattern Context:" callout
   - 5b. Geographic Analysis — Service zone table, deadhead reduction narrative
   - 5c. Productivity & Cost Analysis — Productivity comparison table (green assessments),
     "How the Math Works:" callout (green bg, narrative with bold dollar figures)
   - 5d. Passenger Experience Metrics — Simulated vs. benchmark table, TNC Internalization
     Opportunity narrative
7. **Section 6 — Answering the Agency's Key Question** — Direct response, mechanism explanation
   with bullet lists (bold lead-ins), "The result:" callout (green bg)
8. **Section 7 — Risk Assessment** — Risk register table
9. **Section 8 — Trip Manifest Data** — Available data outputs table (if RFP requires)
10. **Section 9 — ROI Summary** — KPI stat row (5 boxes), ROI Value Drivers table, Five-Year
    Financial Projection table
11. **Section 10 — Conclusions & Next Steps** — Action items for agency leadership
12. **Sources & Disclaimer** — Full citation list, confidentiality language

**Tone guidance:**
- Write for city officials and agency leadership, not engineers
- Be confident but not salesy — let the data make the case
- Acknowledge limitations transparently (e.g., "based on NTD reporting; actual figures may vary")
- Frame everything in terms of the agency's goals, not Spare's features
- Conservative, defensible language throughout — this may go to a CFO or procurement team

### Step 4: Review, Question & Refine

This is the most important step. After generating the first draft, the SE must review it
critically. Prompt them to verify:

**Cost figures:**
- Is every cost baseline from real agency data (NTD, budget book, service overview)?
- If any figure uses an industry estimate, flag it. Ask the SE: "This $X figure is from
  [industry benchmark]. Do you have the agency's actual number?"
- Are DO and TX rows combined correctly? Did you include both?
- Does the cost-per-trip calculation use the right numerator and denominator?

**ROI projections:**
- Are savings conservative? Use the combined (blended) cost baseline unless the SE
  has a strategic reason to use the higher DO-only figure.
- Is the VRH reduction calculation grounded in actual simulation results?
- Does the 5-year projection use reasonable escalation assumptions (3-5% typical)?
- Are there any double-counted savings?

**Simulation accuracy:**
- Do boarding times, show rates, and service hours match what was actually modeled?
- Are BPVH figures attributed to the correct day types and simulation runs?
- Does the OTP claim match across all sections of the document?

**Competitive claims:**
- Is the Spare Live Traffic / Google Maps Platform partnership accurately described?
- Are Native Google Maps driver app and VOIP push-to-talk mentioned where relevant?
- Don't overstate exclusivity or capabilities — be precise about what's unique.
- Review `references/competitive-positioning.md` for approved win themes and tone guidance.
- Never attack competitors by name unless the agency explicitly asked for a comparison.

**Structural completeness:**
- If the agency sent an RFP, does every required deliverable have a corresponding section?
- Is the "key question" (if they posed one) answered directly and mechanistically?

When the SE provides corrections or updated data, rebuild the entire document incorporating
all feedback. Each iteration should preserve previous corrections.

### Step 5: Final Polish & Delivery

Before the final build:
- Verify all page numbers and cross-references
- Ensure every table has a caption with source attribution
- Check that the disclaimer and confidentiality language is appropriate
- Confirm the sources section lists every data source actually used
- Do a final consistency check — the same number shouldn't appear as different values
  in different sections

---

## Key Knowledge: Spare Product Context

Include this context when writing about Spare's capabilities in the report:

**Spare Engine** — Real-time AI optimization platform that continuously re-optimizes trip
assignments. Unlike batch-scheduled systems, it evaluates every trip constantly, recalibrating
within a maximum of 2 seconds. This is what drives the BPVH improvement.

**Spare Live Traffic (Google Maps Platform)** — Spare's exclusive partnership with Google Maps
gives access to real-time traffic data for both simulation and live operations. No other
paratransit software provider has this. Competing solutions rely on historical traffic averages,
which can't account for real-time congestion, incidents, or weather. This is a key differentiator
and should be highlighted in every report.

**Native Google Maps in Driver App** — Google Maps is built directly into the Spare driver
application. Drivers see their manifest, real-time trip updates, and navigation in a single
interface — no app switching between a manifest tool and a separate maps app. This eliminates
the critical problem where drivers miss manifest updates (trip cancellations, reassignments)
while navigating in a separate app. See `references/competitive-positioning.md` for the full
win theme and the two-app problem framing.

**Built-in VOIP Push-to-Talk** — Spare includes native VOIP radio (push-to-talk) in the driver
application. Dispatch and driver communication, trip data, GPS, and passenger notes are all in
one interface. This eliminates the need for separate radio infrastructure (Motorola, Hytera)
and the associated spectrum licensing, base stations, and hardware replacement cycles.

**AI-Optimized Driver Scheduling** — Spare's scheduling tool analyzes historical demand patterns
to generate optimized shift plans, aligning operator coverage to demand rather than running
fixed shifts. This reduces total vehicle hours needed while maintaining full service coverage.

**Vehicle-Trip Matching** — The optimization considers vehicle type (SUV vs. cutaway) and trip
characteristics (distance, accessibility needs) to assign the best vehicle for each trip,
improving per-vehicle productivity.

**Vertically Integrated Platform** — Spare is fully self-contained: scheduling, dispatch,
driver app, rider app, reporting, and analytics in one system. No dependency on external tools
like Salesforce or Power BI. This reduces IT dependency for day-to-day operations and eliminates
integration maintenance, sync lag, and third-party API risks.

**AI-Assisted Reporting** — Staff can generate reports using natural language prompts, making
data access available to operations managers and leadership without IT involvement or BI
expertise. This streamlines transparency and speeds up data-driven decision-making.

**ADA Compliance** — All trips in Spare's system are served within ADA negotiation windows.
No ADA trips are denied or delayed beyond the mandated window. This is non-negotiable and
should always be stated clearly.

**Competitive context:** For detailed win themes against specific competitors (RideCo, Via)
and framing against legacy incumbents (Routematch, Trapeze), read
`references/competitive-positioning.md`.

---

## Common Pitfalls to Avoid

These are mistakes that came up during real engagements and should be avoided:

1. **Using industry estimates when real data exists.** Always push for the agency's actual NTD
   figures. The APTA Fact Book national DR average (~$46/trip) is useful for context and
   benchmarking, but HART's real number was $50.20 (combined) and $67.52 (DO-only). Real
   agency numbers are always more credible than national averages. Use APTA benchmarks to
   *frame* the agency's position, not to *replace* their actual data.

2. **Forgetting to combine DO and TX rows.** NTD reports Demand Response as two rows — directly
   operated and purchased transportation. You need both for the full cost picture. Separating
   them underrepresents total cost.

3. **Being too aggressive on ROI.** Use the conservative baseline. If the DO-only cost is $67/trip
   and the combined is $50/trip, default to $50 unless the SE directs otherwise. A CFO will
   scrutinize optimistic projections.

4. **Not asking about TNC contract structure upfront.** The TNC story can go two very different
   directions depending on whether the agency has a fixed contractor obligation or flexibility
   to bring trips back in-house. Always ask before building the ROI model. If they have a fixed
   contract, the savings are purely from VRH reduction on the DO fleet. If they can internalize
   trips, the savings include dollar-for-dollar TNC cost displacement. See the "TNC / Purchased
   Transportation Analysis" section in Step 2 for both paths. Default to the conservative path
   (Path A) if the SE doesn't know.

5. **Not mapping to the RFP.** If the agency sent formal requirements, every deliverable they
   asked for must appear in the report. Missing one risks disqualification.

6. **Overstating Spare's capabilities.** Be precise about what Spare Live Traffic does (real-time
   Google Maps data for routing, sub-2-second recalibration). Don't claim features that don't
   exist or overstate the exclusivity beyond what's accurate.

---

## Working with the SE

The SE is your domain expert and quality control. They bring:
- Simulation results (you can't generate these)
- Agency context and relationship knowledge
- Product expertise on what Spare actually does
- Strategic judgment on what to emphasize

You bring:
- Research speed (pulling NTD data, budget figures, public reporting)
- Data extraction and calculation (parsing spreadsheets, computing metrics)
- Report generation (formatting, structure, professional presentation)
- Consistency checking (making sure figures match across sections)

This is a collaborative process. Ask questions, surface uncertainties, and always
defer to the SE on strategic decisions (which baseline to use, what tone to strike,
how aggressive to be on ROI).
