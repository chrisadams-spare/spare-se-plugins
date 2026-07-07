# Data input tiers — what you provide determines what you get

Reports can be built at different levels of depth depending on what data is
available. The skill produces the best possible output at every tier, but
the more real data you have, the more credible and defensible the final
report. (Moved here from the SKILL.md body.)

## Tier 1: Full Data (Gold Standard — like the HART report)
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

## Tier 2: Simulation Results + NTD Only
**SE provides:** Simulation results (BPVH, OTP, trips by day type, fleet config)
**Claude researches:** NTD data, public agency information
**Output:** 10-14 page report with NTD-sourced baselines, solid ROI projections

What's different from Tier 1:
- Cost baseline comes from NTD only (no agency self-reported figures to cross-reference)
- Fleet details may be estimated from VOMS rather than exact composition
- No RFP traceability section (or a simplified version)
- ROI projections are still grounded but with wider confidence ranges
- Still very strong — NTD data is federally reported and highly credible

## Tier 3: Simulation Results Only
**SE provides:** Simulation results, basic agency context (name, location, fleet size)
**Claude researches:** Everything else — NTD data, budget, service overview, demographics
**Output:** 8-12 page report with researched baselines, preliminary ROI estimates

What's different:
- All baseline data is researched, not agency-provided
- Some figures may use most-recent-available NTD year (which lags 1-2 years)
- ROI ranges are wider and flagged as preliminary
- Still valuable as a conversation starter or internal planning tool
- **Supplement with the estimate-based calculator:** add app, AI Voice,
  commingling, and open fleet savings alongside the simulation-based
  scheduling ROI. See `references/roi-calculator-guide.md`.

## Tier 4: Pre-Simulation (Research & Framing Only)
**SE provides:** Agency name and general context
**Claude researches:** Full agency profile from public data
**Output:** 4-8 page agency briefing with opportunity assessment, NOT a simulation report

What this looks like:
- Agency current state profile sourced from NTD and public documents
- Productivity benchmarks (BPVH, cost/trip) compared to national averages
  from the APTA Fact Book — `references/apta-benchmarks.md` is most critical
  here. At Tier 4, benchmarking IS the analysis since there's no simulation
  data.
- Identified opportunities (low BPVH, high TNC reliance, fleet aging, demand growth)
- Demographic outlook from county-level projections (65+ growth trajectory)
- **Estimate-based ROI projections** using the bundled calculator with
  scenario presets. Always caveat these as industry-benchmark estimates and
  frame a full simulation as the recommended next step. Read
  `references/roi-calculator-guide.md` for the complete methodology.
- Framing document to justify running a simulation
- Useful for: pre-qualifying an opportunity, internal alignment, or asking
  the agency for their trip manifest data to enable a full simulation

## What the SE must always provide (cannot be researched)

These elements come from actual Spare Engine simulation runs and cannot be
estimated:
- **BPVH results by day type** — the core simulation output
- **OTP results** — on-time performance achieved in simulation
- **Trip counts per day type** — how many trips were simulated
- **Number of simulation runs** — multiple runs per day type increase credibility
- **Fleet configuration used** — vehicles and operators modeled
- **Service parameters** — boarding times, show rate, negotiation window, service hours

Everything else can be researched, but the simulation data is the
irreplaceable input that transforms a market analysis into a defensible ROI
report. When the sim was run through showtime, these arrive pre-packaged in
the `sim_handoff v1` file — see `references/sim-handoff-schema.md`.
