# spare-se-plugins

Claude plugins built by and for Spare's Solutions Engineering team.

> **Beta.** All three plugins below are in active development. Expect rough edges; report them in the SE channel and the maintainer fixes them on the next push.

## What's here

A shared marketplace of plugins that extend Cowork and Claude Code with SE-specific workflows: RFP response drafting, demo simulations, and ROI analysis for transit prospects. The marketplace auto-syncs to the team on merge to `main`.

## Plugins in this repo

| Plugin | Version | What it does |
|---|---|---|
| [checkmate](./checkmate) | 1.4.2 | Draft and QA RFP compliance matrices in Spare's voice. Bundled pure-stdlib MCP server (`checkmate-precedents`) performs deterministic per-row TF-IDF search over Spare's past-RFP corpus. Persistent per-user local cache with change-detection against the `Spare General` Google Shared Drive: first fill walks Drive once (~20 min), every fill after starts in seconds unless Drive content has changed. Pre-flight connector check and automatic row-height fixes on filled cells. Every row cites a returned precedent; hallucinated citations are blocked at review. Forbids no-bid and scope-judgment outputs. Replaces Responsive for RFP responses. |
| [showtime](./showtime) | 0.7.0 | Spin up Spare SimCity simulations from Cowork or terminal so vehicles show up on the live map for prospect demos. Walks the SE through sim type, mode, fleets, services, depot, and rider distributions; inline org-prep when the target org is missing fleets / services / zones. Multi-token auth (superAdmin + per-org user) captured via paste-from-devtools. Pre-flight audit catches broken duties, missing addresses, and vehicle conflicts before going live. SE-only, scoped to test orgs. |
| [encore](./encore) | 0.13.0 | End-to-end ROI analyses for transit prospects. Drop in any combination of agency data — trip-requests CSV (Trapeze PASS, RideCo, Via, Adept, Spare, generic), driver-shifts CSV, metrics paste, TDP/SRP PDF, operational-summary URL, or just the agency name — and `start-roi` orchestrates ingest → severity classification (red/amber/green per field) → source-cited suggestions for missing fields (NTD lookup, agency-site scraping, TDP regex extraction, all with explicit SE confirmation) → pre-filled Customize Assumptions artifact with severity-gated Generate-PDF button → structured "anything else to include?" extras step → ONE consulting-grade PDF. Every figure cited inline or asterisked-and-explained in the appendix. Local 5-lever engine matched to DS-tool to the cent. Renders through the canonical template originally authored by [Chris Adams](mailto:chris.adams@spare.com) with Spare brand polish (Poppins typography, purple palette, full-bleed cover). No DS-tool auth required. |

## How the SE workflow lines up

```
prospect call coming up
  |
  +-> showtime: spin up the SimCity sim, demo the live map
  |
  +-> encore: drop whatever you have (CSV, PDF, paste, URL, name)
  |           start-roi -> ingest -> severity check -> fetch
  |           suggestions -> artifact -> extras -> ONE PDF
  |                                                  |
  |                                                  +-> branded PDF
  |
  +-> checkmate: when the prospect's RFP comes back,
                 fill the compliance matrix from Spare General
```

Three plugins, one team, one chat session per phase.

## Using these plugins

This repo is connected to Spare's Cowork organization as a plugin marketplace. Plugins auto-sync to the team on merge to `main`; you'll see them in Cowork under **Settings → Plugins**.

To install manually from a local checkout (e.g., for development on a not-yet-merged branch), drop the plugin folder into your Cowork plugins directory or zip it into a `.plugin` file and side-load it.

## Contributing

1. Branch off `main` (`git switch -c <plugin>-<short-description>`)
2. Add or update the plugin folder at the repo root (lowercase-hyphenated name)
3. If adding a new plugin, register it in `.claude-plugin/marketplace.json`
4. Bump the version in the plugin's `.claude-plugin/plugin.json` per semver
5. Update the plugin's `CONTRIBUTING.md` if the change affects the post-deal feedback ritual
6. Open a PR; SE team lead (or whoever owns plugin stewardship) reviews and merges

See each plugin's own `README.md` and `CONTRIBUTING.md` for usage and the per-plugin feedback ritual.

## Owner

This marketplace is owned by Spare's Solutions Engineering team. Questions and proposed updates go to the SE team lead.
