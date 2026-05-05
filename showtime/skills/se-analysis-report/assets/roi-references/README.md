# ROI Reference Reports

Place completed simulation reports here that represent the quality standard for new reports.

These serve as reinforcement examples — the AI reads them before building new reports to
calibrate quality, structure, data rigor, and narrative approach.

## Guidelines for adding reports:
- Only add reports that have been reviewed and approved by the team
- Prefer reports with real agency data (NTD-sourced) over those using industry estimates
- Include a mix of agency sizes and contexts if possible
- The most recent and highest-quality examples carry the most weight

## File naming convention:
`[Agency]_Simulation_Report_[Version].pdf`

---

## Current Reference Reports

### HART_Simulation_Report_V8.pdf
- **Agency:** Hillsborough Area Regional Transit Authority (HART), Tampa FL
- **Date:** March 2026
- **Pages:** 17
- **Data Input Level:** Full (NTD FY2024 + agency budget + RFP + simulation results)
- **Key context about how this report was built:**

**Research phase (Step 1):**
The SE and Claude collaboratively researched HART's paratransit operation ("HARTPlus").
Data was sourced from three primary places:
1. NTD FY2024 reporting — extracted DR/DO and DR/TX rows for operating expenses, UPT,
   VRH, VOMS. This gave the baseline: 175,847 dedicated trips, 126,603 VRH, $11.87M OpEx
   (dedicated), $67.52 cost/trip (dedicated), BPVH of 1.389.
2. HART FY2025 Adopted Operating & Capital Budget — provided fleet details (83 Chevy
   Cutaway vans, 36 SUVs), budget trajectory ($117.3M total, $10.1M operational contracts),
   fleet replacement plans ($15.8M over 5 years).
3. HART's own HARTPlus Service Overview FY24 — self-reported $73.34 cost/trip (dedicated),
   trip purpose breakdowns (medical 29.2%, employment 19.9%, education 16.0%),
   demographic projections (Hillsborough County 65+ population +15.4%).

**Simulation data (Step 2):**
The SE ran actual simulations through Spare Engine using HART's real trip manifest data.
Key inputs provided by the SE:
- 6,635 total trips across 3 day types: Weekday (797), Saturday (288), Sunday (242)
- 5 independent simulation runs per day type (multiple BPVH values per day)
- 100 vehicles modeled (36 SUV + 64 Cutaway — exact HART fleet)
- 102 operators across Early/Mid/Late shift bands
- ~1,000 sq mi service area
- Operational assumptions: 92% show rate, 4-min ambulatory boarding, 6-min wheelchair,
  +/-30 min ADA negotiation window, 5am-11pm service hours
- Target KPIs from the RFP: 93% OTP, 1.5 trips per hour

**What made this report strong:**
- Every cost figure traces to a specific source (NTD table, budget line item, or service overview)
- Multiple BPVH values shown per day type (from independent simulation runs) rather than a single average
- Conservative ROI uses the midpoint weekday BPVH (1.86) rather than the best result (1.95)
- The "How the Math Works" callout box shows the full calculation chain transparently
- VRH reduction validated at the daily level (452 AI-scheduled hours vs. 620 HART run cut)
- Five-year projection uses 5% annual cost escalation and excludes speculative savings
- RFP Requirement Traceability table maps every agency deliverable to a simulation result
- The "Answering HART's Key Question" section directly quotes the agency's question and answers it mechanistically

**What the SE provided vs. what Claude researched:**
- SE provided: Simulation results (BPVH, OTP, trip counts per day), fleet configuration,
  operator count, service parameters, RFP document, agency's target KPIs
- Claude researched: NTD FY2024 data, budget documents, service overview, demographic
  projections, fleet age/replacement data, competitive context
- Jointly developed: ROI calculations, narrative framing, report structure decisions
