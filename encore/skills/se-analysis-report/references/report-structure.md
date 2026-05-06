# Report Structure & Formatting Guide

This is the section-by-section template for the simulation analysis report. The HART V8
report in `assets/` is the reference example — read it to see these sections in practice.

## Document Specifications

- **Length:** 14-17 pages typical
- **Format:** PDF generated via ReportLab (Python)
- **Page size:** US Letter (8.5" x 11")
- **Margins:** 0.75" left/right, 0.85" top, 0.7" bottom
- **Fonts:** Helvetica family (Bold for headers, Regular for body)

## Color Palette

**Important:** Always check `assets/brand-style/spare-brand-guide.md` first — it contains the
authoritative color definitions extracted from real Spare proposals. The colors below are the
current brand standard:

| Color | Hex | Usage |
|-------|-----|-------|
| Spare Purple (Dark) | #4A154B | Primary headers (H1), cover titles, table header backgrounds |
| Spare Purple (Medium) | #6B2D6B | Sub-headers (H2/H3), hyperlinks, accent elements |
| Spare Violet | #7C3AED | Inline emphasis text for key claims, strategic highlights |
| Deep Navy | #1A1A2E | Header bar background, confidentiality notice |
| Agency Color | varies | Adjust per agency brand if known — use as secondary accent only |
| Light Lavender | #F3E8FF | Callout box backgrounds, info panels |
| Stat Box BG | #EDE9FE | KPI stat boxes, positive result highlights |
| Dark Gray | #333333 | Body text |
| Medium Gray | #666666 | Secondary text, captions |

## Section-by-Section Template

### 1. Cover Page (1 page)

Full-page design with:
- Spare logo/name and agency name in header
- Tag line: "RESPONSE TO [FORMAL REQUEST NAME]" or "SIMULATION & ROI ANALYSIS"
- Title: "Simulation & ROI Analysis"
- Subtitle with agency targets: "[OTP Target] | [TPH Target] | [Fleet Size] | [Service Area]"
- 4 KPI callout boxes showing target vs. achieved side by side
- 4 summary stat boxes (total trips analyzed, days simulated, fleet size, operators)
- Exclusive partnership callout for Spare Live Traffic
- Footer: "Prepared by Spare | [Month Year]", "Submitted to: [Agency Full Name]",
  "Classification: Confidential"

### 2. Executive Summary (1 page)

- Opening paragraph: what was simulated, using what data, with what technology
- 5-metric KPI row with visual callouts:
  - OTP achieved, BPVH range, total trips analyzed, projected cost/trip, projected annual savings
- **Simulation Results by Day Type** table:
  - Columns: Day Type, Trips, BPVH Results (per run), BPVH Range, OTP Range, vs. Agency Target
  - Rows: Weekday, Saturday, Sunday, Combined
- **Current vs. Simulated Performance** table:
  - Columns: Metric, Agency Current (NTD), Spare Simulation, Delta
  - Rows: OTP, BVH (dedicated), BVH (weekend), Combined Cost/Trip, Dedicated Cost/Trip,
    Weekday Capacity, ADA Compliance
- **Required Operational Changes** callout: "No fleet expansion, no additional hiring."

### 3. Agency Current State Analysis (1 page)

- Source attribution paragraph (NTD FY[YEAR], Service Overview, Budget Book)
- **Operating Performance table:**
  - Columns: Metric, Dedicated Fleet (DO), Purchased Transportation (TX), Combined
  - Rows: Annual Operating Expense, Annual Passenger Trips, Vehicle Revenue Hours,
    Cost Per Trip, Cost Per VRH, BVH, VOMS, Avg Passenger Miles Per Trip, Daily Avg Trips
- **Key Observations** section with 4-5 bullet findings:
  - High dedicated cost per trip and its driver (low BVH)
  - TNC reliance (if applicable) — volume trends, cost comparison
  - Fleet aging (average age, vehicles exceeding replacement threshold)
  - Growing demand (population trends, trip purpose breakdown)
  - Budget pressure (operating budget trajectory, YoY increases)
- **The Opportunity** callout box: 1-2 sentences connecting current BVH to target
  and Spare's simulated improvement

### 4. Simulation Methodology & Assumptions (1-2 pages)

- **Exclusive Partnership** callout for Spare Live Traffic
- **AI-Optimized Driver Scheduling** explanation
- **RFP Requirement Traceability Matrix** (if applicable):
  - Columns: Agency Requirement, Spare Implementation
  - Rows: One per requirement from their RFP
- **Operational Assumptions** bullet list:
  - Show rate, boarding times (ambulatory vs. wheelchair), negotiation window,
    service hours, traffic conditions, staffing model, fleet allocation
- **Constraints Held Fixed** bullet list:
  - Fleet size, operators, service area, ADA standards, fare structure

### 5. Fleet & Operational Profile (1 page)

- **Fleet Composition** table:
  - Columns: Vehicle Type, Count, Model, Typical Use Case, Avg Boarding Time
  - Note about fleet aging if applicable
- **Operator Scheduling Model** table:
  - Columns: Shift Band, Hours, Approx. Operators, Peak Coverage
  - Show how 102 (or N) operators are distributed across shifts

### 6. Detailed Simulation Report (3-4 pages)

#### 6a. Trip Analysis
- Results table by day type:
  - Columns: Trip Metric, Weekday, Saturday, Sunday, Total
  - Rows: Trips Simulated, BPVH (per run), BPVH Range, OTP Range,
    vs. Target (OTP), vs. Target (TPH), vs. Current BVH
- Demand pattern context callout

#### 6b. Geographic Analysis
- Service zone table:
  - Columns: Zone, Coverage Density, Vehicle Type, Avg Trip Distance, % of Trips
- Deadhead mileage reduction note

#### 6c. Productivity & Cost Analysis (most important sub-section)
- Methodology paragraph: hold per-VRH cost constant, apply only BPVH improvement
- Productivity comparison table:
  - Columns: Metric, Agency Current (NTD), Spare Simulation, Assessment
  - Include BVH at different scenarios (average, conservative), cost/trip projections,
    VRH needed, VRH saved, annual savings
- **"How the Math Works"** callout box explaining the savings calculation step by step

#### 6d. Passenger Experience Metrics
- Metrics table:
  - Columns: Metric, Simulated, Industry Benchmark, Assessment
  - Rows: On-time arrival, avg ride times, trip confirmation time, no-show impact,
    ADA trip denial rate
- TNC Internalization Opportunity paragraph (if applicable)

### 7. Answering the Agency's Key Question (1 page, if applicable)

If the agency posed a specific question in their RFP (e.g., "With our current fleet of
100 vehicles, 102 operators, and 1,000 sq mi service area, how does your system help us
achieve 93% OTP and 1.5 trips per hour?"), dedicate a full page to answering it directly.

Structure as:
- Quote the question in italics
- "Spare doesn't just help [Agency] reach [targets] — the simulation shows [exceeding] with
  existing resources"
- **How Spare achieves [OTP target]** — bullet list of mechanisms
- **How Spare achieves [BPVH target]** — bullet list of mechanisms
- **Result callout:** "Same fleet. Same operators. Same service area. Dramatically better outcomes."

### 8. Risk Assessment (1 page)

- Risk register table:
  - Columns: Risk, Likelihood, Impact, Spare Mitigation
  - 4-5 realistic risks: OTP below target in early ops, operator adoption friction,
    traffic data gaps, demand spikes beyond simulated volume, ADA compliance exception

### 9. ROI Summary (1 page)

- 5-metric KPI headline row (Year 1 Savings, 5-Year Savings, Cost/Trip Reduction,
  OTP Points Above Target, Productivity Gain)
- **ROI Value Drivers** table:
  - Columns: Value Driver, Annual Value, Basis/Calculation
  - Rows: VRH reduction at average BPVH, conservative floor, AI scheduling proof,
    deadhead reduction, reduced late trips, dispatcher efficiency, growth capacity,
    TNC internalization option
- **Five-Year Financial Projection** table:
  - Columns: Year, Dedicated Savings, Deadhead, Total Annual, Cumulative
  - Include cost escalation assumption footnote (3-5% for years 3+)
  - Note what's excluded (TNC internalization, no-show reduction, labor savings)

### 10. Conclusions & Next Steps (1 page)

- Summary paragraph referencing simulation methodology and data sources
- 4-5 bullet key findings (OTP, BPVH, savings, zero operational changes, growth capacity)
- Closing callout: aspirational statement about what the agency can achieve

### 11. Sources & References (0.5 page)

- Numbered list of every data source cited:
  - NTD reporting (specify fiscal year and what was pulled)
  - Agency service overview (specify document and key data points)
  - Agency budget book (specify fiscal year)
  - Agency RFP (if applicable)
  - Spare product references
  - National benchmarks (FTA, Census)

### 12. Disclaimer (0.5 page)

Standard language:
"This document was prepared by Spare in response to [Agency]'s [Request Name]. All simulation
results were generated by Spare Engine using [Agency]'s actual trip manifest data and stated
operational parameters. Cost analysis based on [Agency]'s NTD FY[YEAR] data and [other sources];
actual outcomes may vary. Trip-level output data available for validation upon request.
Confidential — for [Agency] leadership and designated officials only."
