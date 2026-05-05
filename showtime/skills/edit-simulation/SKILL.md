---
name: edit-simulation
description: Modify an existing Spare simulation. Use when the SE says "edit sim", "change my simulation", "update the sim config", "tweak the demo settings", "increase fleet size on sim X", or similar. Pulls the current simulation by ID, applies the SE's described changes (NL or structured), validates, and PUTs the full updated object back. Handles both top-level field changes (status, enabledUntil, simulationType) and nested service/fleet adjustments.
---

# Edit Simulation

Modify an existing simulation in place. The simcity API uses PUT semantics (full-object replacement, not PATCH), so the skill always reads the current sim, applies the SE's changes to the in-memory object, validates, then writes the whole thing back.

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
7. PUTs the whole object back via `client.update_simulation(id, sim)`.
8. Confirms success and reports the new `updatedAt`.

## Implementation

```python
import sys, copy
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient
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

# Confirm with SE, then PUT
if confirmed:
    updated = client.update_simulation(simulation_id, sim)
    print(f"Updated. New updatedAt: {updated['updatedAt']}")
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
