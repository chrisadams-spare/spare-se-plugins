---
name: disable-simulation
description: Stop a running simulation by flipping its status to "disabled" — for ending a demo, turning off a sim that is no longer needed, or cleaning up before re-enabling later. Wraps the read-modify-PUT cycle that flips status, re-fetching the simulation immediately before the write. Optionally also resets duties and requests for a clean slate.
---

# Disable Simulation

Stop a simulation from publishing live messages and generating duties. The simulation object stays around (so the SE can re-enable it later or use it as a template), but vehicles disappear from the live map within ~30 seconds.

The client re-fetches the simulation immediately before flipping status and compares `updatedAt` — if the sim changed since read, the write aborts with a "simulation changed since read — re-read and re-apply" error rather than overwriting a concurrent edit.

## Step 0 — Auth check

Check for cached tokens before making API calls: `default_provider()` reads env vars, the OS keychain, and `~/.showtime/tokens.json`, treating expired tokens as missing. If it raises `TokenProviderError`, direct the user to the showtime `auth` skill's paste-from-devtools flow, then continue. On a 401 mid-flow, the client invalidates the affected token automatically — re-prompt via the same paste flow.

## When to invoke

- "Kill the Whitehorse demo"
- "The prospect call is over, stop the sim"
- "Disable simulation X"
- "Turn off all my running sims" (across all orgs the SE has access to)

## What it does

1. Resolves the simulation ID (from explicit input, or by listing the SE's enabled sims and asking).
2. Re-fetches the current simulation immediately before the write.
3. Sets `status: "disabled"`.
4. PUTs the full object back (freshness-guarded on `updatedAt`).
5. Confirms.

## Implementation

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient

client = SimcityClient(default_provider())

# One sim
client.disable(simulation_id)

# All currently-enabled sims (with confirmation per sim)
for sim in client.list_all_simulations():
    if sim["status"] == "enabled":
        confirm = ask(f"Disable {sim['id']} (org {sim['organizationId']})?")
        if confirm:
            client.disable(sim["id"])
```

The `client.disable()` helper handles the read-modify-write cycle, including the fresh GET before the PUT and the `updatedAt` freshness guard.

## Optional cleanup

After disabling, ask the SE: "Reset generated duties and requests so the next enable starts clean?"

If yes:

```python
client.reset_duties(simulation_id)
client.reset_requests(simulation_id)
```

If no, leave them in place — sometimes the SE wants to re-enable with the same generated data (e.g., for a follow-up demo).

## Edge cases

- **Sim is already disabled.** Skill no-ops gracefully and tells the SE.
- **Sim's `enabledUntil` is in the past.** The status is already effectively disabled (the API auto-flips after the deadline). Skill confirms and exits.
- **Many enabled sims across orgs.** The skill lists them, lets the SE pick which to disable, and confirms each one — never bulk-disables silently.
- **`StaleSimulationError` on the PUT.** Someone (or something) edited the sim between read and write. Re-fetch, confirm the SE still wants to disable, and retry.

## Naming

If the SE later wants to disable + delete the simulation entirely, use the simcity client's `delete_simulation` method directly — but this skill stops short of deletion because deletes are destructive and reversible-only-by-recreation. A separate `delete-simulation` skill is intentionally not provided in v1; the SE can use the platform UI for that, or call `client.delete_simulation(id)` via the auth skill's ad-hoc Python access.
