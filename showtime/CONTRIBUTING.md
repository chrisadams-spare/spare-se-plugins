# Contributing to Showtime

Showtime gets better every time an SE uses it for a real demo. The value compounds only if the team feeds learnings back into the plugin. This doc explains how.

## The post-demo ritual

After every prospect demo that used showtime, two things happen:

### 1. Disable the sim, archive the org if test-only

Run `disable-simulation` (or the chat equivalent) so the simulated vehicles stop animating on the live map. If the demo used a one-off test org that nobody else needs, archive it through the standard Spare admin flow. Showtime is scoped to test-only orgs by design; leaving disabled sims around clutters list-simulations for the next SE.

### 2. Update reference files (5-10 minutes)

1. **`skills/audit-simulation/`**, if a new failure mode showed up in the demo (vehicle collision, depot outside zone, address geocoding fails). Add the check to the audit so the next SE catches it before going live.
2. **`skills/create-simulation/`**, if a new sim configuration pattern emerged that should be a default option (e.g., "for paratransit demos with multi-zone services, use copy-day mode with X distribution").
3. **`lib/sim_config_schema.py`**, if a Spare API contract changed (new field, deprecated mode, renamed status). Schema mismatches cause the most painful demo-day failures.
4. **`skills/auth/`**, if the auth flow broke or got easier. Multi-token auth is the most-common failure point; document any new steps.

## How to contribute

This plugin is checked into [oskardunklee-spare/spare-se-plugins](https://github.com/oskardunklee-spare/spare-se-plugins). To propose changes:

1. Branch off `main`
2. Make the update in the relevant skill or library file
3. Bump the version in `.claude-plugin/plugin.json` per semver
4. Open a PR; SE team lead reviews and merges

If you're not sure whether a learning belongs in the plugin, err on the side of adding it. A skill with too much detail is better than a skill that's missing the thing that would have saved the next SE thirty minutes of demo-day stress.

## What not to add

- **Production-org write paths**. Showtime is scoped to test-only orgs by design. Any new endpoint or write capability that could affect a customer's production data does not belong in this plugin; route it through Spare's normal admin tooling instead.
- **Hard-coded tokens or org IDs**. Auth captures live; sim configs reference orgs by ID at runtime. Never check in a token, never commit a default org ID that points to anything real.
- **Demo-specific mock data**. If a particular demo needed a specific rider name or address, that's deal-specific; it belongs in your scratch notes, not the plugin.

## Keeping the plugin honest

The whole point of showtime is to put trustworthy vehicles on a real prospect's screen during a real call. That requires the plugin itself to be trustworthy. Two things matter here:

- **Pre-flight audit must catch the failure modes that have actually happened.** Every "the demo broke at the worst possible moment" story should result in a new audit check, not a slack apology.
- **API schema mismatches are the most common silent failures.** When Spare ships a backwards-incompatible change to `/v1/simcity/*`, update `sim_config_schema.py` on the same cycle.

## Versioning

Showtime uses semver:

- **Patch** (0.6.1, 0.6.2) for audit-check additions, error-message clarifications, doc updates
- **Minor** (0.7.0, 0.8.0) for new skills, new sim modes, new auth paths
- **Major** (1.0.0) when the plugin architecture changes in a backwards-incompatible way (e.g., dropping bookmarklet auth)

Update the version in `.claude-plugin/plugin.json` when you cut a new release.

## Owner

Showtime is owned by Spare's Solutions Engineering team. Maintainer: Oskar Dunklee. Questions and proposed updates go to the SE team lead or the plugin's author.
