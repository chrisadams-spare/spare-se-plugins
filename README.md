# spare-se-plugins

Claude plugins built by and for Spare's Solutions Engineering team.

> **Beta.** The plugins below are in active development. Expect rough edges; report them in the SE channel and the maintainer fixes them on the next push.

## What's here

A shared marketplace of plugins that extend Cowork and Claude Code with SE-specific workflows: RFP response drafting, demo simulations, ROI analysis for transit prospects, deal-strategy coaching, and unified Spare platform (API) access. The marketplace auto-syncs to the team on merge to `main`.

## Plugins in this repo

| Plugin | Version | What it does |
|---|---|---|
| [checkmate](./checkmate) | 1.5.0 | Draft and QA RFP compliance matrices in Spare's voice. Bundled pure-stdlib MCP server (`checkmate-precedents`) performs deterministic per-row TF-IDF search over Spare's past-RFP corpus. Incremental corpus refresh against the `Spare General` Google Shared Drive: a metadata-only Drive list diffs against the local manifest and re-parses only added or changed files, so the first fill walks Drive once and every fill after starts in seconds. Drafting (`fill-rfp-matrix`) → automatic Spare-voice rewrite (`enforce-spare-voice`) → pre-submission QA (`review-rfp-draft`). Every row's Internal Reasoning leads with a source tag (`[PRECEDENT]`/`[DOCS]`/`[NOTION]`/`[GLEAN]`/`[KLUE]`/`[DEAL-CONTEXT]`/`[NO-SOURCE]`); no source means verdict `I` with a blank comment, never an answer drafted from implicit knowledge. Weak (<0.5), stale (>12mo), or product-change-sensitive rows trigger live docs (Mintlify) and Glean corroboration. Pre-flight connector check and automatic row-height fixes on filled cells. Forbids no-bid and scope-judgment outputs. A `fact-check-proposal` skill extends QA beyond matrices to narrative proposal prose (cover letters, approach sections, pain-point tables): every claim verified against live operational metrics, the price book and signed order forms, help-center/Notion docs via Glean, and deal-channel Slack history, with keep/correct/attribute/verify-with-owner verdicts and section-ownership routing. Replaces Responsive for RFP responses. |
| [showtime](./showtime) | 0.8.0 | Spin up Spare SimCity simulations from Cowork or terminal so vehicles show up on the live map for prospect demos. Walks the SE through sim type, mode, fleets, services, depot, and rider distributions; inline org-prep when the target org is missing fleets / services / zones. Multi-token auth (superAdmin + per-org user) captured via paste-from-devtools. Pre-flight audit catches broken duties, missing addresses, and vehicle conflicts before going live. SE-only, scoped to test orgs. |
| [encore](./encore) | 1.5.0 | End-to-end ROI plus onsite-discovery deliverables for transit prospects. Drop in any combination of agency data — trip-requests CSV (Trapeze PASS, RideCo, Via, Adept, Spare, generic), driver-shifts CSV, metrics paste, TDP/SRP PDF, operational-summary URL, or just the agency name — and `start-roi` orchestrates ingest → severity classification (red/amber/green per field) → source-cited suggestions for missing fields → pre-filled Customize Assumptions artifact with a severity-gated Generate-PDF button → structured "anything else to include?" extras step → ONE consulting-grade PDF. The Customize Assumptions tuner exposes every lever (optimization, self-serve, AI voice, commingling, open fleet) plus cost knobs; the local 5-lever engine matches the DS-tool to the cent. Pre-onsite vs post-onsite flow: the same profile produces a data-driven projection or an observation-grounded diagnosis depending on `metadata.onsite_completed`, and `build-what-we-learned` renders the qualitative onsite companion PDF (gated on onsite completion). A `value_mode` setting (operational / dollar / growth / blend) reframes the analysis around Scout and Eligibility pillars with a demand-vs-capacity view, an offline full-year manifest baseline ingester and a peer-figures case-study cache feed the numbers, and `build-deck` produces a Gamma-ready slide deck companion to the PDF. The ROI PDF is fully agency-agnostic — service brand names, incumbent platforms, and regional context flow from the profile — and narrative tags reorder the report to lead with what the agency cares about most. Render-time guards (severity gate, number-consistency audit, NTD code lint, commitment-language detection) and golden-master smoke tests across 5 archetypal agencies. Renders through the canonical template originally authored by [Chris Adams](mailto:chris.adams@spare.com) with Spare brand polish (Poppins typography, purple palette, full-bleed cover). A `roi-launcher` skill renders a clickable front-door widget (goal cards + a not-sure wizard + value_mode framing helper) that routes to the right encore skill with one click. No DS-tool auth required. |
| [spare-platform](./spare-platform) | 1.12.1 | Unified Spare platform access — Core, EAM, Engage (eligibility), and Analytics through a single MCP server (619 operations behind one searchable index, including the `/customSchemas/fields` endpoints that back Engage form fields, plus UAT-pinned org-admin & simulation specs). Superset of, and replacement for, the Core-only `spare-api` plugin; closes the long-standing EAM/Engage coverage gap. The three gateway meta-tools (`endpoint_search` / `endpoint_getDoc` / `endpoint_callByOperationId`, results tagged by product) so existing Spare-MCP skills work unchanged, **plus** server-side bulk: `endpoint_batchCall` (create/update/delete many records — `count`+`body` template, explicit `items`, or `itemsFile`; shared body merges into items) and `endpoint_bulkByQuery` (cancel/delete/archive/update everything matching filters — pages the LIST op and extracts ids itself, dry-run until `confirm:true`). Credentials via `set_api_key` (org `spk_` key, paste-in-chat) and `set_admin_token` (master/superAdmin for admin-scoped specs); `__organizationId` org-scoping. Ships skills: `using-spare-mcp` (now also covers pagination + analytics exports), `bulk-operations`, `engage-eligibility`, `eam-assets`, `rebuild-transit-day` (config-before-requests preflight), `org-snapshot`, `rebase-duties`, `setup-demand-response`, `setup-eligibility`, `setup-eam`, `setup-resolve`, `replicate-from-sample`. Defaults to UAT; non-GET calls to non-UAT hosts are refused unless `SPARE_ALLOW_PROD_WRITES=true` (set `SPARE_API_BASE_URL` for prod); `SPARE_MCP_READONLY=true` blocks writes. Install one, not both `spare-platform` and `spare-api`. |
| [spotlight](./spotlight) | 0.1.0 | Spare's brand system for on-brand HTML/PDF deliverables — canonical palette (Spare Purple #5D1B69, Yellow, Coral, Blue), Bricolage Grotesque + Inter typography, theme CSS, logos, brand lint, and a three-tier HTML→PDF pipeline (Playwright → Chrome → WeasyPrint). Other SE plugins (encore, checkmate) read its references before rendering customer-facing documents. |
| [se-deal-strategy](./se-deal-strategy) | 0.1.0 | Deal strategy and account-planning coach for B2G transit sales. Drop in call transcripts, meeting notes, or voice memos and it synthesizes where the deal stands (leading with the non-obvious), benchmarks your contribution against the DSCI rubric (Discovery Depth / Strategic Influence / Commercial Impact / Risk Management) as coaching rather than a bare score, and returns 3-5 prioritized next steps with the reasoning behind each. Acts as a thinking partner: pushes back on risk, flags discovery and stakeholder gaps, adapts depth to your transit familiarity. Bundles transit-specific references - discovery questions by persona, on-site playbook, MEDDPICC for transit, deal health scorecard, competitive intel (Trapeze, RideCo, Via), reference deployments (MBTA, OCTA, DART, CapMetro, PSTA), Spare product suite by maturity tier, and operational-discovery notes for implementation handoff. |

## Standalone skills

| Skill | What it does |
|---|---|
| [generate-demo-flow](./skills/generate-demo-flow) | Auto-generates a Spare SE demo flow for a transit-agency demo in Oskar's established note style, cross-referencing Apple Notes, the Slack presales channel, Gmail, and Google Drive. Falls back to a markdown file when Apple Notes is unavailable, and offers to execute the rigging checklist via showtime / spare-platform. Install from `skills/generate-demo-flow/` (zip as `.skill` or add via Settings > Capabilities). |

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

`spare-platform` sits underneath all of these — it's the unified Spare API layer (Core / EAM / Engage / Analytics) that the demo and configuration skills call.

Plus `se-deal-strategy` for deal strategy and account-planning coaching across the cycle.

Five plugins, one team, one chat session per phase.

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
