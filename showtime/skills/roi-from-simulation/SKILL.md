---
name: roi-from-simulation
description: Pull simulation results from a running or completed sim, package them into the format the bundled se-analysis-report skill expects, then hand off. Use when the SE says "build an ROI from my sim", "create an ROI report based on this demo", "run roi-from-simulation". Queries Analytics V2 cubes for BPVH, OTP, and trip counts; writes a structured handoff doc.
---

# ROI From Simulation

Bridge between a running showtime simulation and the existing `showtime:se-analysis-report` skill. Pulls the metrics the ROI skill expects from the sim's target org's Analytics V2 cubes, formats them as a structured handoff document, and chains into the ROI skill.

## Step 0 — Ensure auth (transparent precondition)

Before doing anything else: check whether the plugin has the tokens it needs
to talk to Spare. If they're missing or expired, run the auth flow **inline,
without asking the user to invoke it explicitly**. The user said *"do this
thing"* — they didn't say *"first authenticate, then do this thing."* Auth is
infrastructure, not a step the user needs to think about.

Concretely:

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider, TokenProviderError

provider = default_provider()

# Probe — does a quick token lookup work, or do we need to acquire?
try:
    provider.get_superadmin_token()
    # If you already know the target org, also probe its user token:
    # provider.get_user_token(target_org_id)
    needs_auth = False
except TokenProviderError:
    needs_auth = True

if needs_auth:
    # Trigger the auth flow inline. Read skills/auth/SKILL.md.
    #
    # The default path is paste-from-devtools — works deterministically
    # in any environment (terminal, Cowork, CI). Tell the user how to
    # grab their bearer token(s) from platform.sparelabs.com DevTools
    # (Network tab > any /v1/ request > Authorization header), use
    # AskUserQuestion to collect the paste, then call:
    #
    #   from token_store import ingest_paste
    #   ingest_paste(blob)
    #
    # The parser finds JWT-shaped strings in the paste, decodes each,
    # classifies as superAdmin or user-by-org, persists to ~/.showtime
    # /tokens.json (chmod 0600). Subsequent runs read from there.
    #
    # Don't lead with the bookmarklet flow or Claude-in-Chrome — those
    # are alternatives documented in skills/auth/SKILL.md, not the
    # default.
    pass
```

The skill should communicate to the user what's happening but **not require
them to type a separate command**. Something like:

> "I need to auth with Spare first — opening your browser to capture the
>  session tokens. This takes about 30 seconds."

Then run the flow, then continue with whatever the user actually asked for.

If the user explicitly invoked `auth` as their top-level intent, that's the
re-acquire path — drop any cached tokens first, then run the flow.


## What this skill does

1. Identifies which sim's data to use (by ID).
2. Resolves the sim's target org and its associated services/fleets.
3. Queries Analytics V2 cubes for the metrics the ROI skill expects.
4. Writes the metrics to a structured handoff file the ROI skill consumes.
5. Invokes (or recommends invoking) the `showtime:se-analysis-report` skill with that file as input.

## What this skill does NOT do

- Generate the ROI report itself. That's `showtime:se-analysis-report`'s job — it owns the methodology, the PDF template, the agency research workflow, all of it.
- Estimate metrics that aren't in the sim. Things like NTD baseline (current cost-per-trip), agency-side cost data, demographic projections — those come from the ROI skill's existing research workflow against bundled NTD files.
- Replace the ROI skill's "ask the SE for missing data" step. If a metric isn't in the sim's analytics output, this skill marks it `null` in the handoff and the ROI skill takes over from there.

## What the existing ROI skill expects

From the existing `se-roi-report` skill's contract (the section "What the SE Must Always Provide"):

- BPVH results by day type (weekday, Saturday, Sunday)
- OTP results (achieved on-time-performance percentage)
- Trip counts per day type
- Number of simulation runs (multiple runs per day type increase credibility)
- Fleet configuration used (vehicles + operators)
- Service parameters (boarding times, show rate, negotiation window, service hours)

The first three are in the test org's analytics. The last three are in the simulation object itself (which showtime already has).

## Where each metric lives

| Metric | Source | How to fetch |
|---|---|---|
| BPVH (boardings per vehicle hour) | Analytics V2 — Duty Report cube or Ridership Report cube | Query `/v1/cubes/...` filtered by org + date range |
| OTP rate | Analytics V2 — Request cube, "OTP Basis Rate" measure | Query Request cube with org filter |
| Trip counts by day type | Analytics V2 — Request cube, dimension by `dayOfWeek` | Same cube, group by day type |
| Number of sim runs | Inferred from `daysToSchedule` * the sim's age | Sim object has `daysToSchedule` and `createdAt` |
| Fleet configuration | Sim object's `fleetSimulations[]` | Already in the sim object |
| Service parameters | Sim object's `serviceSimulations[]` + the underlying services | Sim has the boarding %s; full service config from `/v1/services/{id}` |

## The handoff document

Write a single YAML/JSON file the ROI skill can read. Structure:

```yaml
source:
  simulationId: 0ef56948-66d7-4a73-b95b-537691ec0012
  organizationId: 1e0da556-fc8f-426d-bc6b-8716347a750a
  agencyName: Whitehorse Transit
  generatedAt: 2026-04-25T22:00:00Z

dayTypes:
  weekday:
    bpvh: 1.78        # boardings per vehicle hour
    otp: 0.943        # 94.3% on-time performance
    tripCount: 145    # trips simulated per weekday
    runs: 7           # weekdays simulated
  saturday:
    bpvh: 1.42
    otp: 0.901
    tripCount: 78
    runs: 2
  sunday:
    bpvh: 1.31
    otp: 0.882
    tripCount: 52
    runs: 1

fleet:
  totalVehicles: 8
  totalOperators: 12   # estimated from dutiesPerDay across the sim period
  fleetIds:
    - 9b42ed3b-3731-49cb-819a-10b83d779c6a
    - dfc08d74-2231-423b-bea7-26812497def8

service:
  boardingTime:
    base: 90          # seconds, from underlying service config
    extra: 30
  fastBoardingTimePercentage: 10
  slowBoardingTimePercentage: 10
  showRate: 0.95
  negotiationWindow: 1800   # seconds
  serviceHours:
    weekday: { start: "06:00", end: "22:00" }
    saturday: { start: "08:00", end: "20:00" }
    sunday: { start: "09:00", end: "18:00" }

simulationConfig:
  type: demo
  mode: manual
  enabledUntil: 2026-05-09T00:00:00Z
  daysToSchedule: 14
  serviceSimulationIds:
    - 4d73a6d1-129f-4ac8-b35b-47bed0c7c952
  fleetSimulationIds:
    - 9b42ed3b-3731-49cb-819a-10b83d779c6a
```

Save to: `<outputs>/<agency-slug>-sim-<sim-id-short>-roi-input.yaml`

## Implementation

```python
import sys, yaml
from datetime import datetime
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient
from analytics_metrics import (
    fetch_bpvh_by_day_type,
    fetch_otp,
    fetch_trip_counts_by_day_type,
    fetch_service_parameters,
)

client = SimcityClient(default_provider())
sim = client.get_simulation(simulation_id)
org_id = sim["organizationId"]

# Date range: from sim creation to now (or to enabledUntil if disabled)
start = datetime.fromtimestamp(sim["createdAt"])
end = datetime.fromtimestamp(min(sim["enabledUntil"], int(time.time())))

handoff = {
    "source": {
        "simulationId": sim["id"],
        "organizationId": org_id,
        "agencyName": resolve_agency_name(org_id),
        "generatedAt": datetime.utcnow().isoformat() + "Z",
    },
    "dayTypes": {
        "weekday": {
            "bpvh": fetch_bpvh_by_day_type(org_id, "weekday", start, end),
            "otp": fetch_otp(org_id, "weekday", start, end),
            "tripCount": fetch_trip_counts_by_day_type(org_id, "weekday", start, end),
            "runs": count_weekdays(start, end),
        },
        # ... saturday, sunday
    },
    # ... fleet, service, simulationConfig
}

out_path = write_handoff(handoff, agency_slug, sim["id"])
print(f"ROI handoff written to {out_path}")
print()
print("Next step: invoke showtime:se-analysis-report with this file.")
print("It'll combine these sim metrics with NTD baseline data and produce the PDF.")
```

`lib/analytics_metrics.py` owns the cube queries. See that module for which cubes and which measures correspond to which metric.

## Filling gaps

When a metric isn't available (e.g., the sim hasn't run long enough to have meaningful BPVH data, or analytics V2 isn't enabled in the test org), set the value to `null` in the handoff and add a `_notes` field explaining the gap. The ROI skill's "ask the SE" workflow will pick up from there.

```yaml
dayTypes:
  weekday:
    bpvh: null
    _notes: "Sim has only run 2 days; insufficient for stable BPVH. Re-run after a week."
```

## Hand-off invocation

After writing the file, suggest the explicit invocation:

> Handoff written to `whitehorse-sim-0ef56948-roi-input.yaml`. Run the ROI skill with this file: `claude showtime:se-analysis-report --simulation-input whitehorse-sim-0ef56948-roi-input.yaml`

Don't auto-chain — the ROI skill has its own questions to ask the SE (TNC contract structure, conservative vs aggressive baseline, agency targets) that this skill shouldn't preempt.
