---
name: edit-simulation
description: Modify an existing Spare simulation — status, expiry window, sim type, fleet or service configuration, trip volumes, distributions. Pulls the current simulation by ID, applies the SE's described changes (natural language or structured), validates, and PUTs the full updated object back with a freshness guard against concurrent edits. Handles both top-level field changes and nested service/fleet adjustments.
---

# Edit Simulation

Modify an existing simulation in place. The simcity API uses PUT semantics (full-object replacement, not PATCH), so the skill always reads the current sim, applies the SE's changes to the in-memory object, validates, then writes the whole thing back. The client re-GETs the simulation immediately before the PUT and compares `updatedAt` against the copy the edits were computed from — on mismatch it aborts with a "simulation changed since read — re-read and re-apply" error instead of clobbering a concurrent edit.

## Step 0 — Auth check

Check for cached tokens before making API calls: `default_provider()` reads env vars, the OS keychain, and `~/.showtime/tokens.json`, treating expired tokens as missing. If it raises `TokenProviderError`, direct the user to the showtime `auth` skill's paste-from-devtools flow, then continue. On a 401 mid-flow, the client invalidates the affected token automatically — re-prompt via the same paste flow.

## When to invoke

- "Increase the fleet size on Whitehorse demo to 20 duties per day"
- "Extend the sim by 7 more days"
- "Change the depot for fleet X to [new lat/lng]"
- "Switch the sim from manual to copyDay mode"
- "Add a second service to the simulation"
- "Bump misbookings to 5%"

## What this skill does

1. Resolves which simulation the SE means (by ID, or by listing recently-modified sims and asking).
2. Reads the current simulation via `GET /v1/simcity/simulations/{id}`.
3. Asks the SE what to change (or accepts a structured patch description).
4. Applies the changes to the in-memory simulation object.
5. Validates the updated object (`sim_config_schema.validate_or_raise`).
6. Shows a diff to the SE for confirmation.
7. PUTs the whole object back via `client.update_simulation(id, sim, expected_updated_at=...)` — the freshness guard aborts if the sim changed on the server since step 2.
8. Confirms success and reports the new `updatedAt`.

## Implementation

```python
import sys, copy
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient, StaleSimulationError
from sim_config_schema import validate_or_raise

client = SimcityClient(default_provider())
sim = client.get_simulation(simulation_id)
original = copy.deepcopy(sim)

# Apply SE changes — examples:
sim["enabledUntil"] = new_unix
sim["serviceSimulations"][0]["leaveAtRequestsPerDay"] = 200
sim["fleetSimulations"][0]["dutiesPerDay"] = 30

# Validate before writing
validate_or_raise(sim)

# Show diff (use difflib.unified_diff on json.dumps with sort_keys=True)
show_diff(original, sim)

# Confirm with SE, then PUT (freshness-guarded against concurrent edits)
if confirmed:
    try:
        updated = client.update_simulation(
            simulation_id, sim, expected_updated_at=original.get("updatedAt")
        )
        print(f"Updated. New updatedAt: {updated['updatedAt']}")
    except StaleSimulationError:
        print("Simulation changed since read — re-reading; re-apply the edits and confirm again.")
```

## NL-driven edits

When the SE describes the change in prose ("bump fleet size to 20"), translate into specific field mutations. Be explicit about ambiguity:

> SE: "Add a second service to the sim."
> Skill: "Which service? The org has: 'FLEX', 'ADA Paratransit', 'Senior Shuttle'. Pick one, and tell me whether to use manual or copyDay mode."

Don't guess — ask. The PUT replaces the whole object so a wrong guess silently overwrites the correct config.

## Mode switches

If the SE wants to switch a service simulation from `manual` to `copyDay` (or vice versa), the underlying object shape changes substantially. Don't merge — replace the entire service/fleet simulation entry with a fresh build using `sim_config_schema.build_service_simulation_*`. Preserve only the `simulationServiceId` / `simulationFleetId` (those reference the same Spare resource).

## Common edits and how to handle

| What the SE asks for | What to change |
|---|---|
| "Run for 2 more weeks" | `enabledUntil += 14*86400` (cap at API max) |
| "Stop the sim" | Use `disable-simulation` instead — that skill already handles this cleanly |
| "Add a fleet" | Append to `fleetSimulations[]` after asking which fleet ID |
| "Remove fleet X" | Filter `fleetSimulations[]` by `simulationFleetId != X` |
| "Increase trip volume" | Bump `nextAvailable/leaveAt/arriveBy` proportionally; ask the SE if they want all three or one |
| "Change peak hours" | Replace `requestsDistribution` array; show before/after curve |
| "Switch to weekend distribution" | Provide a few preset curves to pick from |

## After the edit

If the simulation was `enabled` and the SE's edit affects generated data shape (request distribution, fleet size, mode swap), they'll probably want to reset duties and/or requests so the engine regenerates from the new config:

```
The edit changes how the sim generates duties. Should I also reset duties so the engine regenerates them with the new config? [y/n]
```

If yes, chain `client.reset_duties(id)` and/or `client.reset_requests(id)`.

## Hand-off

After a successful edit, recommend `audit-simulation` to confirm the new config doesn't introduce any of the failure modes the auditor catches.
