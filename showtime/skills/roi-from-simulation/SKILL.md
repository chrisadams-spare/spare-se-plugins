---
name: roi-from-simulation
description: Pull simulation results from a running or completed sim and package them into the sim_handoff v1 format that encore's se-analysis-report skill expects, then hand off. Queries Analytics V2 cubes for BPVH, OTP, and trip counts (falling back to SE-provided numbers when analytics is unavailable), writes a structured handoff YAML, and directs the user to invoke encore:se-analysis-report with that file.
---

# ROI From Simulation

Bridge between a running showtime simulation and encore's `se-analysis-report` skill. Pulls the metrics the ROI skill expects from the sim's target org's Analytics V2 cubes, formats them as a `sim_handoff v1` YAML document, and tells the user to invoke `encore:se-analysis-report` with that file.

## Step 0 — Auth check

Check for cached tokens before making API calls: `default_provider()` reads env vars, the OS keychain, and `~/.showtime/tokens.json`, treating expired tokens as missing. If it raises `TokenProviderError`, direct the user to the showtime `auth` skill's paste-from-devtools flow, then continue. On a 401 mid-flow, the client invalidates the affected token automatically — re-prompt via the same paste flow.

## What this skill does

1. Identifies which sim's data to use (by ID).
2. Resolves the sim's target org and its associated services/fleets.
3. Queries Analytics V2 cubes for BPVH, trip counts, and (optionally) OTP.
4. Writes the metrics to a `sim_handoff v1` YAML file.
5. Tells the user to invoke `encore:se-analysis-report` with that file (natural-language invocation — e.g. "run encore's se-analysis-report with `<file>`"). There is no CLI command to run.

## What this skill does NOT do

- Generate the ROI report itself. That's `encore:se-analysis-report`'s job — it owns the methodology, the PDF template, the agency research workflow, all of it.
- Estimate metrics that aren't in the sim. Things like NTD baseline (current cost-per-trip), agency-side cost data, demographic projections — those come from the ROI skill's existing research workflow against bundled NTD files.
- Replace the ROI skill's "ask the SE for missing data" step. If a metric isn't in the sim's analytics output, this skill omits or nulls it in the handoff (with a note) and the ROI skill takes over from there.

## Honest caveat — analytics endpoint inferred

The Analytics V2 cube endpoint (`/v1/analytics/queries`) and its measure/dimension names in `lib/analytics_metrics.py` are **inferred from the platform UI's network traffic, not from published docs — verify before trusting the numbers**. If a cube query fails, don't block: ask the SE for the BPVH/trip numbers from the sim results they already have, and treat OTP as optional (see below). The skill must succeed end-to-end with partial data.

## The handoff contract: sim_handoff v1

Encore documents this contract at `se-analysis-report/references/sim-handoff-schema.md`. Emit EXACTLY this schema:

```yaml
schema_version: 1
org_id: 1e0da556-fc8f-426d-bc6b-8716347a750a
org_name: Whitehorse Transit
sim_id: 0ef56948-66d7-4a73-b95b-537691ec0012
date_range:
  start: 2026-04-11
  end: 2026-04-25
day_types:
  - day_type: weekday
    bpvh: 1.78          # boardings per vehicle hour
    trips: 145          # trips simulated per day of this type
    otp_pct: 94.3       # OPTIONAL — omit if unavailable
  - day_type: saturday
    bpvh: 1.42
    trips: 78
    otp_pct: 90.1
  - day_type: sunday
    bpvh: 1.31
    trips: 52
    # otp_pct omitted — not available for this day type
service_params:         # OPTIONAL map — omit the whole key when unavailable
  boarding_time_base_seconds: 90
  show_rate: 0.95
notes: >                # OPTIONAL string
  OTP pulled from the SE's sim run summary, not analytics.
  Sunday ran only once; treat as low-confidence.
```

Rules:

- `schema_version`, `org_id`, `org_name`, `sim_id`, `date_range.start`, `date_range.end`, and `day_types` are required.
- Each `day_types` entry carries `day_type`, `bpvh`, `trips`, and optionally `otp_pct` (a percentage, e.g. `94.3`, not a 0..1 rate).
- `service_params` is an optional map — **omit it entirely** when `fetch_service_parameters` returns `None`.
- `notes` is an optional free-text string — use it to flag gaps, low-confidence numbers, and where OTP came from.

Save to: `<outputs>/<agency-slug>-sim-<sim-id-short>-handoff.yaml`

## Where each metric lives

| Metric | Source | How to fetch |
|---|---|---|
| BPVH by day type | Analytics V2 — Duty Report cube | `fetch_bpvh_by_day_type(client, org_id, start, end)` — one call returns all day types |
| OTP rate (optional) | Analytics V2 — Request cube, "OTP Basis Rate" measure | `fetch_otp_by_day_type(client, org_id, start, end)` — inferred/unverified; on failure, ask the SE for OTP from their sim results and mark optional |
| Trip counts by day type | Analytics V2 — Request cube | `fetch_trip_counts_by_day_type(client, org_id, start, end)` |
| Service parameters (optional) | `/v1/services` via the sim object's `serviceSimulations[]` | `fetch_service_parameters(...)` currently returns `None` — omit `service_params` and let the SE fill it in encore if needed |
| Date range | Sim object | `createdAt` → min(`enabledUntil`, now) |

## Implementation

```python
import sys, time, yaml
from datetime import datetime
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient
from analytics_metrics import (
    AnalyticsClient,
    fetch_bpvh_by_day_type,
    fetch_otp_by_day_type,
    fetch_trip_counts_by_day_type,
    fetch_service_parameters,
)

provider = default_provider()
sim_client = SimcityClient(provider)
analytics = AnalyticsClient(provider)

sim = sim_client.get_simulation(simulation_id)
org_id = sim["organizationId"]

# Date range: from sim creation to now (or to enabledUntil if earlier)
start = datetime.fromtimestamp(sim["createdAt"])
end = datetime.fromtimestamp(min(sim["enabledUntil"], int(time.time())))

# Each fetcher takes (client, org_id, start, end) and returns ALL day types
# in one call — do NOT call per day type.
bpvh = fetch_bpvh_by_day_type(analytics, org_id, start, end)     # {"weekday": 1.78, ...}
trips = fetch_trip_counts_by_day_type(analytics, org_id, start, end)

# OTP is OPTIONAL: the cube measure is inferred/unverified. On failure,
# ask the SE for OTP from the sim results they have, or omit otp_pct.
try:
    otp = fetch_otp_by_day_type(analytics, org_id, start, end)    # rates 0..1 or None
except Exception:
    otp = {"weekday": None, "saturday": None, "sunday": None}

day_types = []
for dt in ("weekday", "saturday", "sunday"):
    entry = {"day_type": dt, "bpvh": bpvh.get(dt), "trips": trips.get(dt)}
    if otp.get(dt) is not None:
        entry["otp_pct"] = round(otp[dt] * 100, 1)   # schema wants a percentage
    day_types.append(entry)

handoff = {
    "schema_version": 1,
    "org_id": org_id,
    "org_name": resolve_agency_name(org_id),
    "sim_id": sim["id"],
    "date_range": {"start": start.date().isoformat(), "end": end.date().isoformat()},
    "day_types": day_types,
}

# service_params is optional — omit entirely when unavailable
service_ids = [s["simulationServiceId"] for s in sim.get("serviceSimulations", [])]
params = fetch_service_parameters(sim_client, org_id, service_ids)  # currently returns None
if params:
    handoff["service_params"] = params

notes = build_notes(bpvh, trips, otp)  # flag gaps / low-confidence numbers
if notes:
    handoff["notes"] = notes

out_path = f"{agency_slug}-sim-{sim['id'][:8]}-handoff.yaml"
with open(out_path, "w") as f:
    yaml.safe_dump(handoff, f, sort_keys=False)
print(f"sim_handoff v1 written to {out_path}")
```

`lib/analytics_metrics.py` owns the cube queries. See that module for which cubes and which measures correspond to which metric.

## Filling gaps

When a metric isn't available (e.g., the sim hasn't run long enough for stable BPVH, or Analytics V2 isn't enabled in the test org), set the value to `null` for that day type and explain in the top-level `notes` field. The ROI skill's "ask the SE" workflow picks up from there. The handoff must always be writable — partial data is fine; a crash is not.

```yaml
day_types:
  - day_type: weekday
    bpvh: null
    trips: 145
notes: "Sim has only run 2 days; insufficient for stable weekday BPVH. Re-run after a week."
```

## Hand-off invocation

After writing the file, tell the user in natural language — there is no CLI form:

> Handoff written to `whitehorse-sim-0ef56948-handoff.yaml` (sim_handoff v1). Next, ask encore to build the report — e.g. "run encore's se-analysis-report with `whitehorse-sim-0ef56948-handoff.yaml`". It'll combine these sim metrics with NTD baseline data and produce the PDF.

Don't auto-chain — `encore:se-analysis-report` has its own questions to ask the SE (TNC contract structure, conservative vs aggressive baseline, agency targets) that this skill shouldn't preempt.
