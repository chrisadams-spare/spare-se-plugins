# ROI math walkthrough, TNC path analysis, and common pitfalls

Moved here from the SKILL.md body; this is the full methodology for Step 2
(collect results and compute the ROI chain).

## Derived metrics

Once you have the raw data, compute:
- **Cost Per Trip** = Total DR Operating Expenses ÷ DR UPT
- **Boardings Per Vehicle Hour (BVH/BPVH)** = DR UPT ÷ DR VRH
- **Cost Per Vehicle Revenue Hour** = Total DR Operating Expenses ÷ DR VRH
- **Daily trips** = Annual UPT ÷ 365 (or use agency-reported daily averages)

Calculate these separately for DO and TX, then combined. The DO figures
typically show the real opportunity — that's the fleet Spare would directly
optimize. The combined figure is more conservative and often the better
baseline for ROI projections.

## ROI Calculation Walkthrough

The core ROI logic: hold the agency's cost-per-VRH constant, apply only the
BPVH improvement from the simulation, and calculate how many fewer vehicle
revenue hours are needed to serve the same trips. The step-by-step chain:

1. **Establish the baseline from NTD data:**
   - Current Annual UPT (trips served)
   - Current Annual VRH (vehicle revenue hours used)
   - Current Annual Operating Expenses
   - Derived: Current BPVH = UPT ÷ VRH
   - Derived: Current Cost/VRH = OpEx ÷ VRH

2. **Get the simulated BPVH from the SE's simulation results:**
   - The SE provides BPVH by day type (weekday, Saturday, Sunday) from
     actual Spare Engine runs
   - Calculate a weighted average BPVH based on the service calendar
     (e.g., 255 weekdays, 52 Saturdays, 58 Sundays/holidays — adjust to the
     agency's actual operating calendar)
   - Use the average across runs, NOT the best single run — this keeps the
     projection conservative

3. **Calculate projected VRH reduction:**
   - Projected VRH = Current Annual UPT ÷ Simulated BPVH
   - VRH Saved = Current VRH - Projected VRH
   - This represents the vehicle hours the agency no longer needs to deploy
     to serve the same number of trips at the improved productivity level

4. **Convert VRH savings to dollar savings:**
   - Annual Savings = VRH Saved × Current Cost/VRH
   - This is the conservative core — it assumes the agency's per-hour cost
     structure stays the same, but they need fewer hours of service to
     deliver the same output

5. **Build the 5-year projection:**
   - Year 1: Full annual savings (assuming mid-year implementation, may
     discount to 50-75%)
   - Years 2-5: Apply cost escalation (3-5% annually is standard for transit
     operating costs)
   - The escalation means savings grow each year because the cost-per-VRH
     the agency avoids is increasing — Spare's efficiency improvement
     compounds against rising costs
   - Always note what's EXCLUDED: TNC internalization savings, no-show
     reduction, dispatcher labor savings, deferred fleet replacement — these
     are real but harder to quantify

**Important nuances:**
- Always use the combined (DO + TX blended) baseline unless the SE has a
  strategic reason to isolate DO-only. The combined number is more
  conservative and harder to challenge.
- If the agency has both DO and TX service, the BPVH improvement applies
  primarily to the DO fleet (Spare optimizes the agency's own vehicles). TX
  savings come from a different mechanism — see TNC Analysis below.
- The `calculate_roi_metrics()` function in the ReportLab template
  implements this entire chain. Pass it the NTD baseline values and the
  simulated BPVH, and it returns all derived metrics, savings projections,
  and 5-year financials ready for the report tables.

## TNC / Purchased Transportation Analysis

Before building ROI projections, **always ask the SE about the agency's TNC
situation.** The question: "Does the agency have a TNC/contractor obligation
they must maintain, or is there flexibility to bring trips back in-house?"
The answer creates two distinct analysis paths:

**Path A: Fixed TNC Contract (agency must continue allocating trips to
contractors).** The agency has a contractual obligation to provide a certain
volume of trips to their TNC/contractor. Savings come purely from improved
productivity on the DO fleet:
- The BPVH improvement reduces the number of vehicle revenue hours needed
  for the DO trip set
- Fewer VRH means fewer vehicles needed to meet current and future demand
- The ROI story is about **avoiding fleet expansion and reducing VRH** — the
  agency can absorb demand growth without adding vehicles or operators
- Do NOT project savings from reducing TNC trips in this scenario

**Path B: Flexible TNC Arrangement (agency can bring trips back in-house).**
The agency can redirect trips from TNC contractors back to their own fleet.
This opens a second savings channel on top of the BPVH improvement:
- First, calculate Path A savings (VRH reduction from improved productivity)
- Then, calculate the TNC internalization opportunity:
  - If the simulation shows the agency has capacity headroom above current
    daily demand (i.e., simulated BPVH produces more trips/hour than
    needed), those surplus vehicle-hours can absorb trips currently sent to
    TNCs
  - Each internalized trip is a **dollar-for-dollar cost reduction** — the
    agency is removing the per-trip TNC expenditure and allocating that trip
    to a driver/vehicle that is already being paid for regardless
  - Example: If the agency currently sends 10% of trips to TNCs at $55/trip,
    and Spare's simulation shows enough DO capacity to absorb those trips,
    the savings are simply: (TNC trips × TNC cost/trip) minus the marginal
    cost of serving those trips on the DO fleet (which approaches $0 if the
    vehicles and drivers are already deployed)
- Frame TNC internalization as a **separate line item** in the ROI summary —
  keep it distinct from the core BPVH savings so the agency can evaluate
  each component independently
- This is particularly powerful when the TX row in NTD data shows high
  per-trip costs for purchased transportation

**Path determination:** Ask the SE early. The answer shapes the entire
Productivity & Cost Analysis section (Section 5c/6c) and the ROI Summary
(Section 9). If the SE doesn't know, default to Path A (conservative) and
note the TNC internalization as an "additional opportunity" rather than a
projected savings figure.

## Alternative: Estimate-Based ROI (no simulation data)

If the SE does not have simulation results (Tier 3-4 engagements), use the
bundled estimate-based ROI calculator instead of the simulation walkthrough
above. This tool projects savings across five Spare value levers using
industry benchmark improvement ranges:

1. **Read `references/roi-calculator-guide.md`** for the full methodology
   and decision framework
2. **Pull agency baseline from NTD:** Annual ridership (UPT), vehicle hours
   (VRH), and OpEx
3. **Ask the SE for call center volume** (or estimate from ridership)
4. **Select a scenario preset:** conservative, midpoint, or optimistic —
   guided by the agency's baseline productivity and context factors (see
   `assets/roi-calculator/docs/BENCHMARKS.md`)
5. **Run all five levers:** Optimization, Self-Serve App, AI Voice,
   Commingling, Open Fleet
6. **Present Year 1 and Long Run projections** with clear scenario labeling

The estimate calculator lives in `assets/roi-calculator/`. Key files:
- `docs/METHODOLOGY.md` — complete formulas and worked examples per lever
- `src/config.py` — all defaults, scenario presets, and adoption curves
- `src/calculator.py` — orchestration logic showing how levers chain
- `templates/client_profile.yaml` — YAML template to populate per prospect

**When combining approaches (Tier 1-2 with supplementary levers):** Use
simulation-based ROI for the scheduling optimization lever, then layer in
the estimate calculator's app, AI Voice, commingling, and open fleet
projections as "Additional Spare Value" line items. Keep these clearly
separated from the simulation-backed figures.

## Common Pitfalls to Avoid

Mistakes that came up during real engagements:

1. **Using industry estimates when real data exists.** Always push for the
   agency's actual NTD figures. The APTA Fact Book national DR average
   (~$46/trip) is useful for context and benchmarking, but HART's real
   number was $50.20 (combined) and $67.52 (DO-only). Use APTA benchmarks to
   *frame* the agency's position, not to *replace* their actual data.

2. **Forgetting to combine DO and TX rows.** NTD reports Demand Response as
   two rows — directly operated and purchased transportation. You need both
   for the full cost picture. Separating them underrepresents total cost.

3. **Being too aggressive on ROI.** Use the conservative baseline. If the
   DO-only cost is $67/trip and the combined is $50/trip, default to $50
   unless the SE directs otherwise. A CFO will scrutinize optimistic
   projections.

4. **Not asking about TNC contract structure upfront.** The TNC story goes
   two very different directions (Paths A and B above). Always ask before
   building the ROI model; default to Path A if unknown.

5. **Not mapping to the RFP.** If the agency sent formal requirements, every
   deliverable they asked for must appear in the report. Missing one risks
   disqualification.

6. **Overstating Spare's capabilities.** Be precise about what Spare Live
   Traffic does (real-time Google Maps data for routing, sub-2-second
   recalibration). Don't claim features that don't exist or overstate
   exclusivity beyond what's accurate. See
   `references/spare-product-context.md` and
   `references/competitive-positioning.md`.
