# Estimate-Based ROI Calculator Guide

This guide explains the bundled ROI calculator tool, when to use it vs. simulation-based ROI,
and how to integrate its outputs into the report workflow.

## When to Use This Calculator

The estimate-based ROI calculator is the **alternative path** for situations where you don't
have simulation-derived BPVH numbers. Use it when:

- **Tier 3-4 engagements:** Pre-simulation prospects where you have agency NTD data but no
  Spare Engine simulation results yet
- **Early-stage conversations:** The SE needs a ballpark savings figure to justify running a
  full simulation
- **Broader value story:** The SE wants to show savings across ALL Spare product levers (not
  just scheduling optimization), including rider app, AI Voice, commingling, and open fleet/TNC
- **Quick turnaround:** A prospect asks "what kind of savings could we expect?" and the SE
  needs an answer in hours, not weeks

**Do NOT use this calculator when you have actual simulation results.** Simulation-based ROI
(the primary path in this skill) is always more credible because it uses real BPVH data from
the agency's own trip manifest. The estimate-based calculator uses assumed improvement
percentages — defensible but less precise.

## How It Differs from Simulation-Based ROI

| Aspect | Simulation-Based (Primary) | Estimate-Based (This Tool) |
|--------|---------------------------|---------------------------|
| **Productivity input** | Actual simulated BPVH by day type | Assumed % improvement (5-20%) |
| **Levers covered** | Scheduling optimization only | 5 levers: optimization, app, AI Voice, commingling, open fleet |
| **Credibility** | High — agency's own trip data | Moderate — industry benchmarks |
| **Best for** | Tier 1-2 (post-simulation) | Tier 3-4 (pre-simulation) |
| **Timeframe** | Year 1 through 5-year projection | Year 1 and Long Run (steady state) |
| **TNC treatment** | Path A/B framework (contract vs. flexible) | Open fleet model (fleet reduction + TNC overflow) |

The two approaches are **complementary, not competing.** In an ideal engagement, the
estimate-based calculator is used early to frame the opportunity, then replaced by
simulation-based ROI once Spare Engine results are available. The broader levers (app, AI
Voice, commingling) from the estimate tool can still supplement the simulation report as
"additional value" line items.

## The Five Value Levers

The calculator models savings across five categories. Each has its own formula, adoption
curve, and scenario presets. Full formulas are in `assets/roi-calculator/docs/METHODOLOGY.md`.

### 1. Optimization / Dispatching
The core lever — improved routing and scheduling increases trips per vehicle hour (TPVH),
reducing the vehicle hours needed to serve the same ridership.

- **Formula:** Current VRH - (Annual Trips ÷ Improved TPVH) = VH Saved × Cost/VH
- **Improvement range:** 5% (conservative) to 20% (optimistic), midpoint 12%
- **Adoption curve:** 80% of potential in Year 1, 100% Long Run
- **Key driver:** Baseline productivity — agencies with low TPVH (<1.5) see larger gains

This is the **same fundamental calculation** as the simulation-based ROI, except instead of
using real simulated BPVH, it applies a percentage improvement to the current TPVH.

### 2. Self-Serve Tools (Rider App)
Riders booking/canceling/checking status through the app generate fewer calls.

- **Formula:** Impactable calls × app adoption % × call reduction rate × cost/call
- **App adoption:** 15% Year 1, 30% Long Run (midpoint)
- **Call reduction rate:** 75% fewer calls from app users
- **Cost per call:** $4.00 default (derived from $40/hr agent ÷ 10 calls/hr)

### 3. AI Voice
Automated call handling resolves routine calls at $0.75 vs. $4.00 for human agents.
Applied to remaining calls AFTER app adoption (the levers chain sequentially).

- **Resolution rate model:** AI resolves 50% Year 1, 80% Long Run (AI improves over time)
- **AI eligible:** 66% of calls forwarded to AI (midpoint)
- **Escalation cost:** Failed AI calls incur both AI ($0.75) and human ($4.00) cost
- **Key sensitivity:** Resolution rate has high impact on net savings

### 4. Service Commingling
Shared fleet across multiple service types (e.g., paratransit + microtransit) reduces
deadhead and improves utilization.

- **Only applicable if agency runs multiple service types**
- **Trip-based model:** 10% of trips eligible × 50% efficiency = 5% effective VH reduction
- **Adoption curve:** 50% Year 1, 100% Long Run
- **If single service type:** This lever = $0

### 5. Open Fleet / TNC Utilization
Reduce dedicated fleet size and use TNCs for overflow demand during peaks.

- **Fleet reduction model:** Reduce fleet 10%, offset with TNC trips
- **TNC overflow factor:** 80% of reduced capacity goes to TNC (midpoint)
- **Net savings:** VH savings value minus TNC trip costs
- **TNC cost per trip:** $25 default

## Scenario Presets

Three presets control all five levers simultaneously:

| Parameter | Conservative | Midpoint | Optimistic |
|-----------|-------------|----------|------------|
| Productivity improvement | 5% | 12% | 20% |
| App adoption (Y1 / LR) | 10% / 20% | 15% / 30% | 25% / 50% |
| AI voice eligible | 50% | 66% | 75% |
| AI resolution (Y1 / LR) | 40% / 70% | 50% / 80% | 60% / 90% |
| Commingling eligible | 5% | 10% | 20% |
| Fleet reduction | 10% | 10% | 10% |
| TNC overflow factor | 0.90 | 0.80 | 0.70 |

Use **midpoint** as the default presentation scenario. Show conservative alongside it to
demonstrate range. Only use optimistic internally or when the SE has specific reasons to
believe higher improvement is achievable.

## Required Inputs

Three values are required; everything else has sensible defaults:

1. **Annual ridership (UPT)** — pull from NTD TS2.1, DR rows
2. **Annual vehicle hours (VRH)** — pull from NTD TS2.1, DR rows
3. **Annual call center volume** — ask the SE; if unavailable, the tool estimates from ridership

The NTD data bundled in this skill provides #1 and #2 for any U.S. agency. Follow the lookup
workflow in `references/ntd-data-guide.md`.

## How to Use in the Skill Workflow

### For Tier 3-4 Reports (Pre-Simulation)

1. Look up the agency's NTD data (Step 1a in the main workflow)
2. Extract annual ridership, VRH, and OpEx for DR (both DO and PT)
3. Calculate current TPVH = UPT ÷ VRH
4. Determine the appropriate scenario preset based on SE input and agency context:
   - Low baseline TPVH (<1.5) → lean toward midpoint-to-optimistic for productivity
   - Already-optimized agency (>2.0 TPVH) → use conservative
   - Agency with no existing app → standard adoption curve applies
   - Agency already has app → adjust baseline self-serve rates
5. Run the calculator logic across all applicable levers
6. Present results as Year 1 and Long Run (steady state) projections
7. **Always caveat:** "These projections use industry benchmark improvement ranges. A
   simulation using the agency's actual trip data would provide more precise, defensible
   figures — and we recommend that as a next step."

### For Tier 1-2 Reports (Post-Simulation, Supplementary)

When you already have simulation BPVH results, the estimate calculator's optimization lever
is superseded. But the other four levers can supplement the report:

1. Use **simulation-based ROI** for the primary Productivity & Cost Analysis section
2. Add the App, AI Voice, Commingling, and Open Fleet levers as separate "Additional Value"
   line items in the ROI Summary section
3. Clearly label these as estimate-based projections with their scenario assumptions
4. This gives the agency a fuller picture of total Spare value beyond just scheduling

### Presenting Results

The calculator outputs a breakdown table showing Year 1 and Long Run savings per lever, plus
totals. When presenting in a report:

- Round to nearest $100K for headline figures
- Show the breakdown by lever so the agency can see where value comes from
- Include the scenario label (e.g., "Midpoint scenario") and note key assumptions
- For Tier 3-4, this IS the ROI section
- For Tier 1-2, this supplements the simulation-based analysis

## File Reference

All calculator source files are in `assets/roi-calculator/`:

| File | Purpose |
|------|---------|
| `docs/METHODOLOGY.md` | Formulas, worked examples, sensitivity ranges for all 5 levers |
| `docs/BENCHMARKS.md` | Spare's observed improvement ranges, adoption curves, industry benchmarks |
| `docs/INPUT_PARAMETERS.md` | All parameter definitions, defaults, validation rules, sources |
| `src/config.py` | Coded defaults, scenario presets (conservative/midpoint/optimistic) |
| `src/models.py` | Data model structure (ClientProfile, AgencyProfile, CostDrivers, etc.) |
| `src/calculator.py` | Orchestration logic — input normalization, lever chaining, result aggregation |
| `templates/client_profile.yaml` | Annotated YAML template to populate per prospect |
| `templates/default_config.yaml` | Report configuration with slide and analysis settings |

**Important:** The calculator source code references additional modules (`utils.py`,
`estimators.py`, and individual `calculators/` modules) that are not bundled here. The
bundled files contain all the formulas, logic, defaults, and data models needed to replicate
the calculations. When building a report, use the methodology documentation and config values
to perform the calculations directly rather than importing the Python package.

## Benchmarks and Improvement Factors

The `docs/BENCHMARKS.md` file contains Spare's observed performance data (currently
preliminary/anecdotal). Key factors that affect which improvement tier to use:

**Higher improvement (15-20% productivity) typical when:**
- Baseline productivity is low (<1.5 trips/VH)
- Manual or legacy dispatching being replaced
- High deadhead in current operations
- Irregular demand patterns that benefit from dynamic routing

**Lower improvement (5-10%) typical when:**
- Baseline already optimized (>2.0 trips/VH)
- Constrained geography limiting routing options
- Fixed-route hybrid services
- Very short trip distances

Use these factors when advising the SE on which scenario preset to use — don't just default
to midpoint without considering the agency's specific context.
