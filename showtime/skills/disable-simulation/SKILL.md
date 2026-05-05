---
name: disable-simulation
description: Stop a running simulation by flipping its status to "disabled". Use when the SE says "kill the demo", "stop the simulation", "disable sim X", "turn off the demo", "the demo is over". Wraps the read-modify-PUT cycle that flips status. Optionally also resets duties and requests if the SE wants a clean slate before re-enabling later.
---

# Disable Simulation

Stop a simulation from publishing live messages and generating duties. The simulation object stays around (so the SE can re-enable it later or use it as a template), but vehicles disappear from the live map within ~30 seconds.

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

- "Kill the Whitehorse demo"
- "The prospect call is over, stop the sim"
- "Disable simulation X"
- "Turn off all my running sims" (across all orgs the SE has access to)

## What it does

1. Resolves the simulation ID (from explicit input, or by listing the SE's enabled sims and asking).
2. Reads the current simulation.
3. Sets `status: "disabled"`.
4. PUTs the full object back.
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

The `client.disable()` helper handles the read-modify-write cycle.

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

## Naming

If the SE later wants to disable + delete the simulation entirely, use the simcity client's `delete_simulation` method directly — but this skill stops short of deletion because deletes are destructive and reversible-only-by-recreation. A separate `delete-simulation` skill is intentionally not provided in v1; the SE can use the platform UI for that, or call `client.delete_simulation(id)` via the auth skill's ad-hoc Python access.
