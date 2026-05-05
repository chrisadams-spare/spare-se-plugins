# Showtime

Spin up Spare SimCity simulations from Cowork or terminal so vehicles show up on the live map for prospect demos. SE-only, scoped to test orgs. Pairs with [encore](../encore) for the post-demo ROI deliverable.

> **Beta.** Showtime is in active development. Report issues in the SE channel; the maintainer fixes them on the next push.

## What's inside

- **`auth`**, captures the two Spare token types showtime needs (superAdmin + per-org user) via paste-from-devtools, stores them in the OS keychain (with `~/.showtime/tokens.json` as fallback). Run when an authenticated skill returns 401.
- **`create-simulation`**, the headline skill. Walks the SE through sim type, mode, fleets, services, depot, rider distributions, and the `enabledUntil` window. Inline org-prep when the target org is missing fleets / services / zones (creates them, then continues). POSTs the sim, enables it, hands back the live-map URL.
- **`edit-simulation`**, modify an existing sim. Pulls the current object by ID, applies the SE's described changes (natural language or structured), validates, and PUTs the full updated sim back.
- **`disable-simulation`**, flip a sim's status to `disabled` to stop animating vehicles on the live map. Optionally resets duties and requests for a clean slate before re-enabling.
- **`list-simulations`**, tabular summary of sims the SE has access to, filterable by org / status / type / recency. Includes a quick health hint (e.g., "duties out of sync").
- **`audit-simulation`**, pre-flight health check. Walks the sim's target org and reports missing addresses, vehicle conflicts, services without zones, depots outside zones, and other failure modes that have broken demos in the past.

## Install and set up

1. Install via the Spare SE Plugins marketplace in Cowork (Settings, Plugins) or side-load the repo's `showtime/` folder for local development.
2. Run `auth showtime` to capture the superAdmin token (your global Spare admin session). Showtime walks you through pulling the bearer from your browser DevTools.
3. The first time you operate against a new org, showtime captures a per-org user token in the same way. After capture, both tokens persist in the OS keychain.

That's it. No Spare API key provisioning, no Google Cloud setup, no separate config file.

## How to use

- **Set up a demo for an agency**: *"Spin up a paratransit sim for the Whitehorse demo, depot at Whitehorse Transit Centre, 8 vehicles, copy yesterday's request distribution."*
- **Tweak before going live**: *"Increase fleet size on sim X to 12 and shift the enabledUntil to 8pm Pacific."*
- **Pre-flight check**: *"Audit my sim before the demo."* Showtime walks the org and reports any failure modes it would otherwise hit at runtime.
- **End the demo**: *"Disable sim X."* Vehicles stop animating on the live map immediately.

## Auth model

Spare's API uses two token types and showtime captures both:

- **superAdmin** (global Spare admin), used for `/v1/simcity/*` endpoints
- **per-org user** (org-scoped), used for `/v1/{services,fleets,zones,...}/*` endpoints when prepping an org

Tokens are stored (in priority order):

1. `SHOWTIME_SUPERADMIN_TOKEN` and `SHOWTIME_USER_TOKEN_<orgId>` env vars (override)
2. OS keychain entries under `showtime / superadmin` and `showtime / user-<orgId>`
3. `~/.showtime/tokens.json` (file fallback)

## Companion to Encore

Showtime is the demo-day plugin. Encore is the post-demo deliverable plugin. Together they cover one SE workflow:

```
prospect call coming up
  |
  +-> showtime: spin up the SimCity sim, demo the live map
  |
  +-> encore: agency-intake -> profile -> roi-quick -> download-report
                                                          |
                                                          +-> branded PDF
```

Showtime is owned and maintained by Spare's Solutions Engineering team. See `CONTRIBUTING.md` for the post-demo feedback ritual.
