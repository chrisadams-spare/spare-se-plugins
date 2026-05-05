---
name: audit-simulation
description: Run a pre-flight health check on a simulation and its target org to catch problems before going live in front of a prospect. Use when the SE says "audit my sim", "check my simulation for issues", "run a health check", "is my demo broken", "validate the sim before the demo". Reports missing addresses, vehicle conflicts, services missing zones, depots outside zones, and other failure modes.
---

# Audit Simulation

A pre-flight diagnostic that scans a simulation and its target org for the failure modes that ruin demos. Run this before going live — much better to find a missing zone or a duty conflict 5 minutes before the call than to watch the live map sit empty during it.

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


## When to invoke

- Right after `create-simulation`, before enabling for the first time. (`create-simulation` should chain into this automatically; the SE can also run it standalone.)
- Whenever a demo started but vehicles aren't moving, or the wrong number of trips are showing up, or the live map is half-blank.
- After editing a sim — to confirm the edit didn't break anything.
- Periodically while a long-running demo is enabled, just to surface drift (e.g., a fleet got disabled mid-run).

## What it checks

The skill runs a battery of checks across the simulation object, the target org's data, and the sim's generated output (when present). Each check is independent and reports its own findings; nothing is fatal — the SE decides what to fix.

### Simulation-level checks

- **Status sanity** — sim is `enabled`, `enabledUntil` is in the future, `simulationType` is `demo` for live-map use cases.
- **Live messages on for demo** — every fleet sim has `simulateLiveMessages: true`. If `false`, vehicles won't render on the map even though duties are scheduled.
- **Distribution sums** — manual-mode `requestsDistribution` sums to ~100, `dutiesDistribution` sums to ~100. Off-sum distributions cause unpredictable trip counts.
- **Depot inside zone** — for manual fleet sims, the depot lat/lng falls inside at least one zone the sim's services cover. A depot in a different city causes the routing engine to issue zero-mile trips.
- **Date sanity for copyDay** — `dateToCopy` is a real day with real trips on the production side; `dateToStartScheduling` is in the future or today; production org/fleet/service IDs resolve.

### Org-level checks (for fleet/service IDs the sim references)

- **Fleet has vehicles** — every `simulationFleetId` resolves to a fleet that has at least one active vehicle. A fleet with no vehicles produces zero duties regardless of how big `dutiesPerDay` is.
- **Service has a zone** — every `simulationServiceId` has at least one zone associated. A service with no zone won't accept any requests.
- **Zone polygons are valid** — zones have real polygon geometry (not empty / not malformed). A zone with `[]` coordinates also blocks requests.
- **Service has time rules** — at least one operating window covering the hours the sim's `requestsDistribution` actually generates trips at. Mismatch = trips bookd but immediately cancelled by the engine for being out of service hours.
- **Riders exist** — at least a handful of riders in the org. The sim engine will create demo riders if missing, but having a few seeded ahead of time makes the demo feel more real.
- **Drivers exist** — at least one driver per fleet. Without drivers, duties stay unassigned.

### Generated-output checks (only when the sim is currently enabled)

These query the test org's regular API for the data the sim has produced, looking for the failure modes that actually break demos:

- **Requests missing pickup/dropoff coordinates or addresses** — query `/v1/requests?organizationId=X` (or the simulated-requests subset), check `requestedPickupLocation` and `requestedDropoffLocation` for null/empty values.
- **Duties with vehicle conflicts** — list duties in the relevant time window; for each vehicle, check whether it's assigned to overlapping duties. The simcity engine shouldn't produce conflicts but bugs happen, especially in copyDay mode pulling a messy production day.
- **Duties without vehicles** — duties scheduled with no vehicle assigned. These won't move on the map.
- **Duties without drivers** — same idea.
- **Misbookings exceeding the configured percentage** — if `misbookingsPercentage: 5` is configured, but the actual misbooked count is 30%, something's wrong with the sim configuration or the production data being copied (in copyDay mode).
- **Cancellations exceeding configured percentages** — same logic.

### copyDay-specific checks

- **Source date had trips** — if the production day being copied was a holiday or service was suspended, the sim has nothing to replay. Verify `dateToCopy` against the source service's actual ridership data.
- **Source fleet/service still exists** — copyDay references production org IDs. If the source has been deleted or renamed, the copy fails silently.
- **Schedule offset reasonable** — `dateToStartScheduling - dateToCopy` is a sensible offset (typically days, not months). Long offsets confuse the engine's date math.

## Output format

Produce a structured report grouped by severity:

```
Audit: Whitehorse Demo Simulation (0ef56948...)
  Status: enabled  | Type: demo | Org: Whitehorse Demo (UAT)
  Audited at: 2026-04-25 21:45 UTC

  CRITICAL — sim won't show vehicles
    [✗] Fleet "Whitehorse FLEX" has no active vehicles. dutiesPerDay=15
        produces 0 duties.
    [✗] Service "FLEX" has no zone polygons. All requests fail at booking.

  WARNING — sim will run but with quirks
    [!] Manual fleet sim simulateLiveMessages=false. Live-map vehicles won't
        render even though duties exist. (Demo type expects this to be true.)
    [!] requestsDistribution sums to 99.4 (expected ~100). Trip counts will
        run slightly under target.

  INFO — passed
    [✓] Depot (-122.4485, 48.7878) inside service zone "City Limits"
    [✓] Service has time rules covering 06:00-22:00
    [✓] Sim enabledUntil 2026-05-09 (14 days from now)
    [✓] No duty vehicle conflicts in current generated output

Suggested next steps:
  - Add at least one vehicle to "Whitehorse FLEX" via `org_client.create_vehicle()`
  - Import zones for "FLEX" via `org_client.create_zone()`
  - Re-run audit-simulation after fixing
```

## Implementation skeleton

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient
from org_client import OrgClient
from audit_checks import run_all_checks

provider = default_provider()
sim_client = SimcityClient(provider)
org_client = OrgClient(provider)

sim = sim_client.get_simulation(simulation_id)

# Org-level data — one bulk inventory call covers everything the audit needs
org_data = org_client.inventory(sim["organizationId"])

# Generated output (only if sim is currently enabled)
generated = {}
if sim["status"] == "enabled":
    generated = {
        "requests": list(org_client.list_all_requests(sim["organizationId"])),
        "duties": list(org_client.list_all_duties(sim["organizationId"])),
    }

findings = run_all_checks(sim=sim, org=org_data, generated=generated)
print_audit_report(findings)
```

`audit_checks.py` (in `lib/`) implements each individual check as a small function that returns a `Finding` (severity, message, suggested_fix). The orchestrator collects them and groups by severity for the report.

## What NOT to do

- Don't auto-fix. The skill reports; the SE chooses what to fix and how. Auto-fixing is the wrong default for a tool that runs against test orgs an SE may have set up by hand for specific reasons.
- Don't run blocking checks against production-side data when in copyDay mode. The check on "source date had trips" should be a single quick read, not a full walk of the production org's request history.
- Don't fail the audit on warnings. Only critical findings should produce a non-zero exit. Warnings inform; they don't block.

## Chaining

If `audit-simulation` is invoked from `create-simulation` and finds critical issues, offer to chain into the relevant fix skills (`org_client.create_fleet()`, ``org_client.create_zone()``, etc.) before re-running the audit. Don't auto-chain — present the finding, suggest the fix, ask before proceeding.
