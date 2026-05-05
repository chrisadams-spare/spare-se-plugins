---
name: create-simulation
description: Set up a new Spare simulation in a test-only org from the terminal or Cowork. Use when the SE says "create a sim", "spin up a simulation", "set up a demo for [agency]", or any variant. Walks through sim type, mode, fleets, services, depot, and distributions. Inline org-prep when the target org is missing fleets/services/zones. Posts and enables, hands back a live-map URL.
---

# Create Simulation

The headline showtime skill. Configures a new simulation in a Spare test-only org and enables it so vehicles appear on the live map for a sales demo.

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


## What this skill does (in one breath)

Asks the SE which test-only org to use, inventories what's already configured (fleets, services, zones), branches into research mode if the org is missing pieces the sim needs to anchor against, walks through sim-type and mode choices, collects per-fleet and per-service config (with sensible defaults), validates the assembled JSON, POSTs to `/v1/simcity/simulations`, flips status to `enabled`, hands back a live-map URL.

## What this skill does NOT do

- Create the test-only org itself. Org provisioning is still a manual UI step. The skill assumes the SE has a test-only org ready and has its `organizationId`.
- Generate trip-level data (rider names, individual request bodies, individual duty assignments). The simcity engine generates these internally from the distribution config you pass it. Don't try to populate them — the sim engine owns that.
- Run on production orgs. Simcity only works in test-only orgs. The skill checks and refuses if the SE points it at a production org.
- Run on production orgs. Simcity only works in test-only orgs.

Org-prep (creating fleets, services, zones, vehicles the sim references) is handled **inline by this skill** using `lib/org_client.py`, not by chaining to the standalone Spare MCP. Showtime is intentionally self-sufficient: the same session JWT that authorizes simcity calls also authorizes standard `/v1/*` operational calls on the same UAT host. No second auth surface, no second plugin to manage.

## Authentication

This skill needs a valid simcity bearer token. Before doing any API work, get a token via the standard provider chain, plus an OrgClient for org-prep:

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient
from org_client import OrgClient

provider = default_provider()
sim_client = SimcityClient(provider)
org_client = OrgClient(provider)  # same provider — same auth, two surfaces
```

If no token is available, the provider triggers the bookmarklet handshake automatically — the SE will see auth setup instructions in their terminal. They click the bookmarklet, the plugin caches the token, and the skill resumes. No manual `showtime auth` step needed for subsequent runs.

## The flow

### 1. Identify the target org

Ask: "Which test-only org are we setting up the sim in?" Default to listing orgs the SE has access to:

```python
orgs = org_client.list_organizations(limit=50)
```

`org_client` lives in `lib/org_client.py` and uses the same session JWT as `sim_client`. Filter `orgs["data"]` for test-only orgs. Present a numbered list. If the SE provides an `organizationId` directly, skip the picker.

**Refuse on production orgs.** If the picked org is not test-only (check the org's `isTestOnly` field or equivalent), stop and tell the SE: "Simcity only runs in test-only orgs. Pick a different org or provision a new test org first."

### 2. Capture agency context (optional)

Ask: "Which real-world agency does this represent? (Used for research-driven defaults if anything's missing in the org.)"

The SE might say "Whitehorse Transit," "Charleston CARTA," "Greater Hartford Transit." Cache the answer; skip if the SE says they don't know or it's not based on a real agency.

### 3. Inventory the org

List what already exists, using the bulk-snapshot helper:

```python
inv = org_client.inventory(org_id)
# inv is {"fleets": [...], "services": [...], "zones": [...], "vehicles": [...], "drivers": [...], "riders": [...]}
```

Summarize the inventory clearly. Example:

> Org has 2 fleets ("Whitehorse Demand Response," "Whitehorse FLEX"), 3 services ("FLEX," "ADA Paratransit," "Senior Shuttle"), and 1 zone covering city limits. The sim needs at least 1 fleet + 1 service to anchor against. Looks complete.

### 4. Branch on completeness

A sim's `serviceSimulations[]` and `fleetSimulations[]` arrays reference fleet and service IDs that **must exist in the target org first**. If the org doesn't have what the SE wants to simulate, create it inline using `org_client`:

**Path A — SE has specs.** Ask: "What fleet/service do you want to add? Provide details (name, capacity, operating hours, zones, etc.)." Then construct the right body and POST:

```python
fleet = org_client.create_fleet({
    "organizationId": org_id,
    "name": "Whitehorse Demand Response",
    "dispatchType": "auto",
    # ...other fields per developers.sparelabs.com/docs/public/fleets
})

service = org_client.create_service({
    "organizationId": org_id,
    "name": "Whitehorse Paratransit",
    "zoneIds": [zone_id],
    # ...service config per the OpenAPI docs
})
```

Always reference the OpenAPI at `https://developers.sparelabs.com/` to confirm the exact body shape — the doc is the source of truth, the SKILL prompt translates SE intent into a valid payload.

**Path B — SE doesn't have specs, asks for research.** Run the research module (see `references/research-module.md`):

1. Search the agency's website for service overview pages, GTFS feed locations, ADA paratransit info.
2. Cross-reference with `transit.land` or the `transitfeeds.com` registry to find their published GTFS feed.
3. If GTFS exists, parse routes and stops to derive zones. POST to `/v1/zones` via `org_client.create_zone()` with a proposed polygon.
4. Parse the agency's about/services page for fleet size, vehicle types, hours of operation. Show the SE a proposed config: "Found `Whitehorse Transit` with ~12 vehicles, demand-response service Mon-Sat 6am-9pm, paratransit covering city limits. Should I create a fleet + service matching this?"
5. Do not auto-create — always show the proposed config and wait for explicit confirmation, then POST via `org_client`.

**Path C — SE wants to skip and just use what's there.** Trim down the sim's fleet/service list to whatever's already in the org. Move on.

### 5. Pick the simulation type

Ask: "Demo or Load Test?"

- **demo** — Vehicles render on the live map. This is what you want for sales screenshares. Sets `simulationType: "demo"` and `simulateLiveMessages: true` on every fleet sim.
- **loadTest** — Stress-tests the engine. No live-map vehicle rendering by default. Sets `simulationType: "loadTest"`.

Default to **demo** for the sales-demo workflow.

### 6. Pick the simulation mode

Ask: "Manual configuration (set distributions from scratch) or Copy from Historical Day (replay a real production day)?"

- **manual** — Configure request and duty distributions hour-by-hour, fleet sizes, depot locations, etc. Defaults are sensible (HART-style request curve, mid-density duty curve). Best when the SE is making something up or working from prose specs.
- **copyDay** — Mirror a real production day from a real org. SE provides a production org ID, fleet/service IDs in that production org, and dates. Best when the SE wants the demo to look exactly like an existing customer.

Default to **manual**. See `references/manual-mode.md` and `references/copyday-mode.md` for the full per-mode question lists.

### 7. Iterate fleets and services

For each fleet the SE wants to simulate:

```python
from sim_config_schema import build_fleet_simulation_manual, build_fleet_simulation_copyday

# manual mode
fleet_sim = build_fleet_simulation_manual(
    simulation_fleet_id=picked_fleet_id,
    duties_per_day=int_from_se,
    duty_duration_seconds=hours_from_se * 3600,
    depot_lat_lng=(lat, lng),  # the helper flips to GeoJSON [lng, lat]
    duties_distribution=dist or DEFAULT_DUTY_DISTRIBUTION,
    simulate_live_messages=True,  # always true for demo type
)
```

For each service, similar — `build_service_simulation_manual` or `build_service_simulation_copyday`.

Default values come from `sim_config_schema.DEFAULT_*`. Override via SE prompts only when they care about the value. Don't ask all 24 hourly distribution slots one-by-one — show the default curve, ask "use default request distribution? [y/n]," let them override the whole thing only if they say no.

### 8. Pick the duration

Ask: "How long should the sim run? (max 14 days)" Default to 14. Convert to a unix timestamp:

```python
import time
enabled_until = int(time.time()) + days * 24 * 3600
```

### 9. Assemble, validate, confirm

```python
from sim_config_schema import build_simulation, validate_or_raise

sim = build_simulation(
    organization_id=org_id,
    simulation_type=sim_type,
    days_to_schedule=days,
    service_simulations=service_sims,
    fleet_simulations=fleet_sims,
    enabled_until_unix=enabled_until,
)
validate_or_raise(sim)
```

Show the SE the assembled config (pretty-printed JSON or a friendly summary). Ask: "Looks good? Create and enable?"

### 10. Create + enable

```python
created = client.create_simulation(sim)
client.enable(created["id"], enabled_until)
```

The simcity API may already accept the enable flag in the create payload — try setting `status: "enabled"` directly and skip the second call if so. Verify by reading back the created sim.

### 11. Hand off

Print the live-map URL for the target org:

```
Sim created and enabled.
  ID:     0ef56948-66d7-4a73-b95b-537691ec0012
  Org:    Whitehorse Demo (UAT)
  Type:   demo
  Until:  2026-05-09 (14 days from now)

Live map: https://platform.sparelabs.com/{org_slug}/launch/liveMap

Vehicles will start appearing within ~30 seconds of enable. Drop the link
into your Zoom screenshare.
```

Recommend running `audit-simulation` on the new sim before going live to catch any obvious problems. Optionally chain it directly if the SE says yes.

## Config-file fast path

If the SE provides a config file (`--config path/to/sim.yaml`), skip the prompts and use the file directly:

```yaml
agency:
  organizationId: 1e0da556-fc8f-426d-bc6b-8716347a750a
  name: Whitehorse Transit

simulation:
  type: demo
  daysToSchedule: 14
  serviceSimulations:
    - mode: manual
      simulationServiceId: 4d73a6d1-129f-4ac8-b35b-47bed0c7c952
      nextAvailableRequestsPerDay: 38
      leaveAtRequestsPerDay: 90
      arriveByRequestsPerDay: 23
      # ...rest of fields, defaults applied where omitted
  fleetSimulations:
    - mode: manual
      simulationFleetId: 9b42ed3b-3731-49cb-819a-10b83d779c6a
      dutiesPerDay: 30
      dutyDuration: 36000
      depot: { lat: 48.787831, lng: -122.4485498 }
```

The schema mirrors the simcity API shape; partials are allowed and merged with `sim_config_schema.DEFAULT_*` for any field the SE didn't specify.

## What NOT to ask the SE

- Don't ask for things the API or org-prep skills can derive: rider counts, driver names, vehicle license plates. The sim engine generates those.
- Don't ask for trip-level details. The engine generates trips from the distribution.
- Don't ask whether to set `simulateLiveMessages: true` on a `demo`-type sim. Always true. That's what makes vehicles visible.

## Common failure modes (and how to handle)

- **403 missing permission** — the SE's session token doesn't have simcity scope. Tell them this is unexpected (their UI access proves they have it on their user account); ask them to log out + log back in to the platform and re-run. If it persists, ask whoever owns simcity in engineering.
- **404 on a fleet/service ID** — the ID was deleted or belongs to a different org. Re-run the inventory step.
- **Validation error from `sim_config_schema.validate`** — show the error list directly to the SE; it points at the bad field.
- **Sim creates but no vehicles on the live map after a minute** — usually means the fleet has no associated vehicles or the org doesn't have any drivers. Run `audit-simulation` to confirm.

## Hand-off to companion skills

After creating, recommend chaining:

- `audit-simulation <id>` — pre-flight check before going live.
- `disable-simulation <id>` — when the demo's done.
- `roi-from-simulation <id>` — if the SE is going to follow the demo with an ROI deliverable.
