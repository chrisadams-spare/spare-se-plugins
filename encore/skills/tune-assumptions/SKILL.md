---
name: tune-assumptions
description: Customize the ROI calculation levers (productivity %, AI Voice eligibility, fleet reduction, TNC cost per trip, etc.) before running roi-quick or roi-detailed. Use when the SE says "tune the assumptions", "customize the ROI levers", "change productivity to 15%", "use a different AI eligibility rate", "show me the assumptions". Persists the SE's preferred overrides for subsequent calculations.
---

# Tune Assumptions

The DS tool's calculation runs against a set of tunable assumptions ("levers"). Encore exposes them so the SE can override without leaving chat.

## When to invoke

- Standalone: SE wants to see what's tunable and adjust before running an ROI.
- Mid-flow: chained from roi-quick or roi-detailed when the SE pushes back on a specific number ("that's too high — use 5% productivity instead of 10%").

## The flow

### 1. Fetch the lever schema and current presets

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from ds_client import DSClient
from token_provider import default_provider
from lever_schema import flatten_schema

client = DSClient(default_provider())
schema = client.get_levers()
scenarios = client.get_scenarios()
```

### 2. Present the categories and current values

The schema is grouped by category. Present a clean summary:

> **ROI Calculation Levers**
>
> **Optimization / Dispatching**
> - Productivity improvement: 10% (default)
>
> **Self-Serve Tools (Rider App)**
> - App adoption Year 1: 30%
> - App adoption Long Run: 45%
>
> **AI Voice**
> - AI eligible: 66%
> - AI resolution rate Year 1: 50%
> - AI resolution rate Long Run: 80%
>
> **Open Fleet / TNC Utilization**
> - Fleet reduction: 10%
> - TNC cost per trip: $25
>
> What would you like to change? Examples:
> - "Set productivity to 15%"
> - "AI eligibility down to 50%"
> - "TNC cost up to $30"

If a "Show advanced" set of levers exists in the schema (DS tool's UI hides some by default), include them with a note that they're advanced — don't overwhelm the SE with 30 sliders if 8 are typical.

### 3. Collect overrides from the SE

The SE describes changes in plain language. Translate:

- "15% productivity" -> `{"productivityImprovement": 0.15}`
- "AI eligible at 50%" -> `{"aiEligible": 0.5}`
- "TNC cost $30" -> `{"tncCostPerTrip": 30}`

Confirm the mapping back to the SE before persisting:

> "Got it — overrides:
> - productivityImprovement: 0.15 (was 0.10)
> - aiEligible: 0.50 (was 0.66)
>
> Apply to subsequent calculations?"

### 4. Persist or apply once

Two options:

- **Apply once**: pass overrides to the next `roi-quick` / `roi-detailed` call without saving.
- **Persist**: save to `~/.encore/lever_overrides.json` so future calculations use these defaults until the SE changes them again.

Default to **persist** — SEs typically have a working set of assumptions per prospect.

```python
import json
from pathlib import Path

overrides_path = Path.home() / ".encore" / "lever_overrides.json"
overrides_path.parent.mkdir(parents=True, exist_ok=True)
overrides_path.write_text(json.dumps({"client": agency_name, "overrides": overrides}, indent=2))
```

### 5. Validate against schema

Before persisting, validate ranges:

```python
from lever_schema import merge_overrides
# This raises ValueError if any override is out of range or unknown
merge_overrides({}, overrides, schema)
```

If the SE specifies something outside the lever's documented range (e.g., "300% productivity"), surface the actual range and let them re-enter.

### 6. (Optional) Recalculate immediately

If invoked mid-flow from roi-quick / roi-detailed, run the calculation with the new overrides and present updated results.

## Common patterns

- **Conservative bid**: SE will often dial down productivity / AI / fleet reduction by ~30-40% from the Midpoint scenario for skeptical-CFO conversations. The Conservative scenario already does this — suggest it as a starting point before manual overrides.
- **Pilot-only assumptions**: SEs sometimes scope the ROI to a 1-year pilot rather than a 5-year deployment. DS tool may not expose this directly; if not, mention it as a known limitation when the SE asks.

## What this skill does NOT do

- Validate that overrides are *believable* for the agency. Cap-and-floor at the schema's documented ranges, not at "what's reasonable for this prospect" — the SE owns that judgment.
- Persist scenario selections (Conservative / Midpoint / Optimistic). That stays in the calculation payload, not in this skill's overrides file.
