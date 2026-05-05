---
name: list-simulations
description: Show simulations the SE has access to, filterable by org, status, type, and recency. Use when the SE says "what sims do I have running", "list simulations", "show my demos", "what's enabled", "find sim for [agency]". Returns a tabular summary with sim ID, org, status, type, expiry, fleet/service counts, and a quick health hint when relevant.
---

# List Simulations

Read-only view across the simcity API. Useful as a starting point for any other skill ("which sim do I want to edit?") and as a periodic check ("what's still running that I forgot about?").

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

- "List my simulations"
- "What demos do I have running?"
- "Find the sim for Whitehorse"
- "Show me simulations created this week"
- "Anything still enabled I should disable?"

## What it does

Pulls all simulations the SE's session token can see (across orgs), applies filters, prints a compact table.

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from token_provider import default_provider
from simcity_client import SimcityClient

client = SimcityClient(default_provider())

# Across all accessible orgs
sims = list(client.list_all_simulations())

# Or scope to one org
sims = list(client.list_all_simulations(organization_id=org_id))

# Apply SE filters
filtered = [s for s in sims if matches_filters(s, filters)]
print_table(filtered)
```

## Default output format

```
ID        Org              Status    Type     Mode(s)      Expires       Fleets/Services
0ef56948  Whitehorse UAT   disabled  loadTest manual       2026-05-30    2 / 2
a4cf476b  Penticton UAT    enabled   demo     manual       2026-05-08    1 / 1
cbbdd658  Tampa UAT        enabled   demo     manual       2026-05-08    2 / 2
1d5f5d80  OCTA UAT         enabled   demo     manual       2026-04-30    1 / 1

4 simulations | 3 enabled | 1 disabled
```

Truncate org names and IDs sensibly. Show the org's `name` field (not just the UUID) when available — pull from `/v1/global/organizations/{id}`.

## Useful filters

- **By status**: `enabled` (default for "what's running"), `disabled`, `all`.
- **By type**: `demo`, `loadTest`.
- **By recency**: `--created-since 7d`, `--updated-since 24h`.
- **By org**: `--org <name-or-id>` — partial-match on org name.
- **By expiry**: `--expiring-within 24h` — find sims about to auto-disable.

## Quick health hint

When relevant, append a one-character health hint to each row based on quick checks (no full audit):

- `!` — enabled but `enabledUntil` is within 24 hours
- `?` — enabled but no `simulateLiveMessages: true` on any fleet sim (won't render on map)
- `✓` — passes basic sanity (status matches enable window, type matches purpose)
- `(blank)` — disabled or unknown

The full diagnostic lives in `audit-simulation`; this hint is just enough to spot obvious issues at a glance.

## Sorting

Default sort: `enabled` first, then by `updatedAt` desc (most recently changed). Override with `--sort created`, `--sort expires`, `--sort org`.

## Hand-offs

After listing, the SE often wants to act on one of the rows. Prompt:

> Pick a row to edit, audit, or disable, or run another command. (e.g., `edit 0ef56948`, `audit a4cf476b`, `disable 1d5f5d80`)

Don't auto-chain — wait for the explicit follow-up.
