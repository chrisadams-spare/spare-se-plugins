---
name: roi-detailed
description: PRIMARY ENTRY POINT for any CSV-driven ROI analysis. Use ONLY when the SE has uploaded a trip-manifest CSV and wants a full ROI report. Exact user phrases that trigger this skill: 'run an advanced ROI', 'I have a CSV for [agency]', 'analyze this trip manifest', 'do an advanced ROI from this CSV file', or any user message that includes a CSV file path or CSV upload alongside an ROI request. DO NOT use this skill if the SE has no CSV (route to roi-quick instead). DO NOT use this skill if another skill is already running on the same prompt; one CSV produces one report. This skill chains internally: csv_ingest -> profile merge -> generate_roi_pdf MCP tool. It does NOT also call download-report or se-analysis-report separately - the PDF render happens inside this chain via the bundled encore-engine MCP server.
---

# ROI Detailed (Advanced Mode)

The CSV-driven path. When the agency provides real operational data instead of NTD aggregates, this skill ingests the trip manifest, auto-detects column roles, computes per-day-type aggregates (trips, VRH, BPVH, OTP), merges those into the prospect's YAML profile, and renders the canonical 12-section report.

Mirrors DS-tool Advanced Mode. No DS auth required.

## Pre-conditions

- An agency profile exists (from `agency-intake`), even if just a stub.
- The CSV is a trip manifest (one row per trip) with at minimum: trip ID, rider ID, scheduled pickup time, actual pickup time, dropoff time, vehicle ID.
- `reportlab` and `pyyaml` are installed (auto-installed if missing).

## The flow

### 1. Resolve profile + CSV

If chained from `agency-intake`, the profile is in context. The user uploads a CSV and says something like "run advanced ROI for HART". Otherwise:

> Which prospect? And drop the CSV in chat.

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
import profile, csv_ingest
from pathlib import Path

prof = profile.resolve_profile(prospect_query)
csv_path = Path(uploaded_csv_path)
```

### 2. Detect column roles

```python
mapping = csv_ingest.detect_columns(csv_path, llm_resolver=resolve_with_haiku)
```

The heuristic detector (regex + dtype) maps 90%+ of common transit manifest formats with zero LLM cost. Required roles: `trip_id`, `rider_id`, `scheduled_pickup_time`, `actual_pickup_time`, `dropoff_time`, `vehicle_id`. Optional: `driver_id`, `pickup_address`, `dropoff_address`, `trip_distance_miles`, `rider_no_show`, `service_type`.

If any required role is missing or below 80% confidence, call the LLM resolver:

```python
def resolve_with_haiku(column_name, samples, candidate_roles):
    """Cheap classification - one Haiku call per ambiguous column."""
    prompt = (
        f"You are mapping a CSV column to one of these transit-manifest roles: "
        f"{', '.join(candidate_roles)}. Column header: {column_name!r}. "
        f"Sample values: {samples}. Return ONLY the role name or 'none' if no good match."
    )
    # ... call Haiku, parse response, return one of candidate_roles or None
```

Show the detected mapping to the SE for confirmation:

> Detected column mapping (review before proceeding):
>
> | Role | CSV column | Confidence |
> |---|---|---|
> | trip_id | "Reservation #" | 88% |
> | rider_id | "Client ID" | 92% |
> | scheduled_pickup_time | "Scheduled Pickup" | 95% |
> ...

If anything looks wrong, the SE can correct it before we aggregate.

### 3. Confirm Customize Assumptions

Before aggregating, ask the SE about the **cost parameters** and **OTP measurement settings** (these mirror DS-tool's Customize Assumptions panel):

> One quick check on assumptions:
> - **Cost per vehicle hour** (used for $-savings math): default $95
> - **Cost per call** (call-center savings math): default $5
> - **OTP window (minutes)**: default 15. A trip is on-time if actual pickup is within ±15 min of scheduled.
> - **Penalize early arrivals?**: default Yes. If Yes, trips arriving more than 15 min early count as not on-time. If No, only late trips count.
>
> Use defaults, or tell me which to change.

Persist the values into the profile's `assumptions` block:

```python
prof = profile.set_assumption(prof, "cost_per_vehicle_hour", cost_per_vh)
prof = profile.set_assumption(prof, "cost_per_call", cost_per_call)
prof = profile.set_assumption(prof, "otp_window_minutes", otp_window)
prof = profile.set_assumption(prof, "penalize_early_arrivals", penalize_early)
```

### 4. Aggregate the manifest

```python
summary = csv_ingest.aggregate_manifest(
    csv_path, mapping,
    cost_per_vh=cost_per_vh,
    otp_window_min=otp_window,
    penalize_early_arrivals=penalize_early,
)
prof = csv_ingest.merge_into_profile(prof, summary)
profile.save_profile(prof["_slug"], prof)
```

Show the SE what we computed:

> CSV ingested. Per-day-type aggregates:
> - Weekday: 4,213 trips, 2,847 VRH, BPVH 1.48, OTP 87.3%
> - Saturday: 612 trips, 410 VRH, BPVH 1.49, OTP 89.1%
> - Sunday: 287 trips, 198 VRH, BPVH 1.45, OTP 90.4%
>
> Combined: 5,112 trips, 3,455 VRH, BPVH 1.48, OTP 87.6%, 142 no-shows.
>
> Annualized to 365 days: 267,149 trips / 151,283 VRH (matching NTD FY2024).

### 5. Run the engine + render the report

Hand off to the canonical `se-analysis-report` skill (download-report's path). The report uses the manifest-derived figures as the baseline and runs all three scenarios on top.

If the user wants to skip Section 5d (Passenger Experience) figures from sim and use only the manifest-derived OTP/BPVH, the canonical report supports that — those numbers come from the `metadata.manifest_summary` block automatically.

### 6. Hand the user the file

> [View your ROI report](computer:///path/to/<slug>-roi-detailed-<date>.pdf)
> Year-1 (Mid): $X.XM | Long-Run (Mid): $X.XM
> OTP: 87.6% (current) → 94-96% (projected)

## Customize Assumptions (full surface)

Beyond the four cost/OTP parameters in Step 3, the SE can override per-lever assumptions through `tune-assumptions` either before or after this skill runs. Persisted overrides land in `profile.assumptions.lever_overrides` and are applied by the engine on every subsequent calculation.

## Common failure modes

- **CSV missing required columns** - the mapping won't be complete; the skill surfaces which roles couldn't be detected and asks the SE to identify them by column name.
- **Datetime format the parser doesn't recognize** - extend the format list in `_DT_FORMATS` at the top of `csv_ingest.py` and resubmit.
- **Manifest covers less than 7 days** - the annualization scaling becomes lossy. Surface a warning and suggest running against a longer window.
- **Implausible trip durations** - rows with negative or >8h pickup-to-dropoff intervals are skipped (logged in the summary). If too many rows skip, surface the count to the SE.

## What this skill does NOT do

- Generate the PDF directly. It hands off to `se-analysis-report` (Chris's canonical skill) which renders through the bundled template.
- Run a Spare Engine simulation. CSV ingest captures the agency's CURRENT operational state; projected BPVH / OTP come from the 5-lever model, not from a sim run. For sim-driven figures, use `showtime`'s `roi-from-simulation` skill.
- Modify Spare's calculation engine. It feeds the engine standard inputs (annual ridership, VRH, call volume, cost/VH) - just sourced from the CSV instead of NTD.
