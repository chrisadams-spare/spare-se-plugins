---
name: list-simulations
description: Show simulations the SE has access to, filterable by org, status, type, and recency — for finding a specific sim, checking what demos are running, or spotting sims about to expire. Returns a tabular summary with sim ID, org, status, type, expiry, fleet/service counts, and a quick health hint when relevant.
---

# List Simulations

Read-only view across the simcity API. Useful as a starting point for any other skill ("which sim do I want to edit?") and as a periodic check ("what's still running that I forgot about?").

## Step 0 — Auth check

Check for cached tokens before making API calls: `default_provider()` reads env vars, the OS keychain, and `~/.showtime/tokens.json`, treating expired tokens as missing. If it raises `TokenProviderError`, direct the user to the showtime `auth` skill's paste-from-devtools flow, then continue. On a 401 mid-flow, the client invalidates the affected token automatically — re-prompt via the same paste flow.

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

# Across all accessible orgs — pages behind the scenes, and keeps fetching
# while pages come back full even if the API omits `total`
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

In Cowork, this table can also be rendered as a live status artifact instead of plain text — one glanceable card the SE can keep open during demo season.

## Useful filters

Interpret the SE's natural-language request into filters; there are no command-line flags — the SE just describes what they want:

- **By status**: enabled (the default read of "what's running"), disabled, or all.
- **By type**: demo or loadTest.
- **By recency**: created or updated within some window ("created this week", "touched in the last day").
- **By org**: partial-match on org name or an explicit org ID.
- **By expiry**: sims whose `enabledUntil` falls within some window ("expiring in the next 24 hours").

A scheduled task can run this skill periodically to sweep for sims nearing `enabledUntil` and flag them before they auto-disable mid-demo.

## Quick health hint

When relevant, append a one-character health hint to each row based on quick checks (no full audit):

- `!` — enabled but `enabledUntil` is within 24 hours
- `?` — enabled but no `simulateLiveMessages: true` on any fleet sim (won't render on map)
- `✓` — passes basic sanity (status matches enable window, type matches purpose)
- `(blank)` — disabled or unknown

The full diagnostic lives in `audit-simulation`; this hint is just enough to spot obvious issues at a glance.

## Sorting

Default sort: `enabled` first, then by `updatedAt` desc (most recently changed). If the SE asks, sort by creation date, expiry, or org name instead.

## Hand-offs

After listing, the SE often wants to act on one of the rows. Prompt:

> Pick a row to edit, audit, or disable, or run another command. (e.g., `edit 0ef56948`, `audit a4cf476b`, `disable 1d5f5d80`)

Don't auto-chain — wait for the explicit follow-up.
