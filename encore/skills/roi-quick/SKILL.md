---
name: roi-quick
description: Print headline ROI numbers in chat from a saved YAML profile. CHAT OUTPUT ONLY - does NOT produce a PDF. Exact user phrases: 'run the quick ROI', 'give me the headline numbers', 'what's the midpoint look like', 'show me the ROI for [agency]' (when NO CSV is attached and the user did not ask for a PDF). DO NOT use this skill if the SE uploaded a CSV (route to roi-detailed). DO NOT use this skill if the SE asked for a PDF / report / deliverable (route to download-report). DO NOT use this skill if the SE wants to tune assumptions (route to tune-assumptions). This skill is for fast chat exploration; the user typically chains to download-report afterwards if they want the PDF.
---

# ROI Quick

Take a saved prospect profile, run the 5-lever ROI calculation locally, and present the headline numbers in chat. Sub-second, offline, no DS-tool auth.

## Pre-conditions

A YAML profile must exist at `~/.encore/prospects/<slug>.yaml`. agency-intake builds these. If the user hasn't run intake yet, this skill should hand off to intake first - never re-prompt for inputs that intake would have captured.

## The flow

### 1. Resolve the prospect

The user typically invokes this with a prospect name or slug:

> "Run the ROI for Whitehorse Transit"

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
import profile

prof = profile.resolve_profile(user_input)
```

If `prof is None`:

> I don't have a profile for "Whitehorse Transit" yet. Want me to run the intake first? (Yes / No)

If the user says yes, hand off to `agency-intake`. If they say no, fall back to asking for the operational baseline inline.

### 2. Pick the scenario

Default is `midpoint`. Honor explicit user choice:

- "run the conservative" -> `conservative`
- "show me the optimistic" -> `optimistic`
- "the standard one" / "the default" -> `midpoint`
- "run all three" -> loop through all three and present a comparison table

### 3. Run the calculation

```python
import roi_engine, scenarios

inputs = profile.calculation_inputs(prof)
levers = scenarios.get_scenario(scenario_name)
result = roi_engine.calculate(**inputs, levers=levers)
```

If the user has earlier set lever overrides via `tune-assumptions`, those should be applied here too:

```python
from lever_schema import merge_lever_overrides

if lever_overrides:
    levers = merge_lever_overrides(levers, lever_overrides)
```

### 4. Present the headline numbers

```python
from results import format_calculation_summary

print(format_calculation_summary(
    result,
    agency_name=prof['agency']['name'],
    scenario=scenario_name,
))
```

The presenter renders something like:

> **Whitehorse Transit ROI - Midpoint Scenario**
>
> **Year 1:** $2.82M
> **Long-run:** $4.26M
>
> **Year-1 contribution breakdown:**
> - Optimization / Dispatching: $988K (35%)
> - Self-Serve Tools (Rider App): $785K (28%)
> - AI Voice: $604K (21%)
> - Open Fleet / TNC Utilization: $445K (16%)
>
> **Not applicable:**
> - Commingling - requires multiple service types

### 5. Offer next steps

> What's next?
>
> 1. **Branded PDF** - I'll render the full HART-style ROI report (cover, executive summary, lever breakdown, 5-year projection). Just say "download it" or "give me the PDF."
> 2. **Compare scenarios** - I can run Conservative and Optimistic too and put all three side-by-side.
> 3. **Tune assumptions** - if a specific lever's defaults don't fit this agency (e.g., faster app adoption), call `tune-assumptions`.

If the user picks (1), hand off to `download-report`. If (2), re-run this skill twice more and present a 3-column comparison.

## Comparison mode

If the user asks for "all three scenarios" or "compare scenarios":

```python
results = {s: roi_engine.calculate(**inputs, levers=scenarios.get_scenario(s))
           for s in ['conservative', 'midpoint', 'optimistic']}
```

Render a comparison table in chat:

| Scenario | Year 1 | Long-run |
|---|---|---|
| Conservative | $X | $Y |
| Midpoint | $X | $Y |
| Optimistic | $X | $Y |

## Common failure modes

- **No profile for that prospect** - hand off to intake.
- **Profile missing required fields** - `profile.missing_required_fields(prof)` returns the list. Ask the user only for those, not the full intake.
- **User picked an unknown scenario name** - default to midpoint and tell them you did.

## What this skill does NOT do

- Persist results. Each run is fresh from the profile. If the user wants to save a result, call `download-report` (writes the PDF to disk).
- Run an Advanced Mode calculation against CSV. That's `roi-detailed`.
- Build the branded PDF. That's `download-report`.
