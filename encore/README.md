# Encore

End-to-end ROI analyses for transit prospects, runnable from Cowork or terminal. Self-contained: live NTD lookup against FTA's Socrata API, local 5-lever calculation engine matched to DS-tool to the cent, local PDF renderer that produces a brand-consistent report. Pairs with [showtime](../showtime) for the demo that precedes the deliverable and with [checkmate](../checkmate) for the RFP response that follows.

## What it does

The standard ROI workflow at Spare goes intake → calculation → deliverable PDF. Historically that meant logging into the DS tool, pasting NTD aggregates by hand, picking a scenario, then waiting for the PDF render. Encore collapses the whole chain into one chat session — and one skill:

- *"Start an ROI for Whitehorse Transit"* → start-roi's guided intake walks through the setup, looks up the agency in the FTA NTD, saves a YAML profile, and continues into the flow.
- *"Give me the headline numbers"* → start-roi's headline mode runs all five levers locally and prints the numbers in chat in milliseconds. No PDF.
- *"Analyze this trip manifest"* → start-roi's CSV branch ingests the file, derives the baseline, and carries it through to the report.
- *"Give me the PDF"* → start-roi's render-only mode produces the brand-consistent ROI PDF from the saved profile.
- *"Build the what we learned doc"* → build-what-we-learned renders the qualitative onsite-diagnosis companion PDF (the two pair together as the post-onsite deliverable).

## Skills

- **`start-roi`** — The single entry point for any ROI request. Ingests whatever exists (CSV / PDF / paste / agency name / nothing), runs severity classification, walks through sourced suggestions for missing fields, opens the pre-filled Customize Assumptions tuner, renders the PDF. Modes: guided intake (no data), CSV branch, headline-numbers-only (no PDF), and render-only (PDF from an existing profile). See `skills/start-roi/references/` for mode details.
- **`tune-assumptions`** — Customize Assumptions tuner artifact. Sliders for every lever (optimization, self-serve, AI Voice, commingling, open fleet) plus cost/VH, cost/call, OTP window. The Generate-PDF button calls the bundled engine directly.
- **`se-analysis-report`** — Consulting-grade, Claude-authored simulation report. Requires actual Spare Engine simulation data (directly or via showtime's `sim_handoff v1` file — see `skills/se-analysis-report/references/sim-handoff-schema.md`). Shares the canonical PDF template with start-roi.
- **`build-deck`** — Gamma-ready slide deck companion to the ROI PDF, generated from the same profile and engine results.
- **`build-what-we-learned`** — Render the qualitative onsite-diagnosis companion PDF. Pairs with the ROI PDF as the post-onsite doc pair. Gated on `metadata.onsite_completed` so the diagnosis can't be generated before the onsite actually happens.

> **Migration note (v1.4.0):** the formerly separate skills `agency-intake`, `roi-quick`, `roi-detailed`, and `download-report` are now modes of `start-roi` (guided intake, headline mode, CSV branch, and render-only mode respectively). The `auth` skill and the DS-token stack were removed entirely — encore needs no DS-tool authentication.

## Data sources

**NTD lookup** uses FTA's verified Socrata datasets at `data.transportation.gov`:

- `6y83-7vuw` — "NTD Annual Data View - Service (by Agency)" — all-mode rollup
- `4fir-qbim` — "2022-2024 NTD Annual Data - Service (by Mode)" — per-mode breakdown

Live data is cached for 30 days. If FTA is unreachable, encore falls back to a bundled snapshot at `lib/data/ntd_agencies.csv`. Canadian and other non-NTD-reporting agencies live entirely in the bundled snapshot. **The bundled snapshot is dated** — each row carries its data year (currently 2024); refresh it annually by exporting the latest annual CSV from the dataset page (a yearly scheduled task is a good way to remember).

**ROI engine** (`lib/roi_engine.py`) is reverse-engineered from real DS-tool API responses across all three scenarios and validated to the cent. Five levers: optimization / dispatching, self-serve rider tools, AI voice, commingling (multi-service), open fleet / TNC. Year-1 figures account for adoption ramp; long-run figures reflect steady state.

**PDF renderer** routes every report through Chris Adams' canonical template at `skills/se-analysis-report/assets/report-template/report_template.py`. Spare purple palette, Poppins typography, full-bleed cover. Single source of visual truth — start-roi (all modes), `se-analysis-report`, and `tune-assumptions`'s Generate-PDF button all render through it.

## Profile schema (v3)

Every prospect that intake walks through gets one YAML file at `~/.encore/prospects/<slug>.yaml`:

```yaml
agency:
  name: Whitehorse Transit
  ntd_id: "9001"
  city: Whitehorse
  state: YT
  service_types: [paratransit]
operational:
  annual_ridership: 180000
  annual_vehicle_hours: 65000
  annual_call_volume: 1250000
  cost_per_vehicle_hour: 95
  cost_per_call: 5
strategic:
  top_priorities:
    - Improve OTP from 88% to 92%
    - Replace aging Trapeze platform
  competitor: Trapeze
  naming:                                  # per-agency branding
    paratransit_service: "STAR"
    microtransit_service: "FLEX"
    incumbent_paratransit: "Trapeze"
    incumbent_microtransit: "Moovit"
    call_languages: ["Arabic", "Spanish", "Hindi", "Mandarin"]
    regional_descriptor: "New York"
  narrative:                               # lever ordering
    seed: "Free-text capture of what the SE heard at intake."
    tags: ["cost_savings", "partnership"]  # primary-first; valid tags below
assumptions:                               # tunable via tune-assumptions
  cost_per_vehicle_hour: 95
  cost_per_call: 5
  otp_window_minutes: 15
  penalize_early_arrivals: true
  lever_overrides: {}
observations:                              # post-onsite findings
  by_lever:
    optimization:   null    # SE drops verbatim observation here post-onsite
    self_serve:     null
    ai_voice:       null
    commingling:    null
    open_fleet:     null
  new_metrics: []
metadata:
  intake_completed_at: "2026-05-05T10:24:00"
  ntd_source: fta_live                     # fta_live | bundled | manual
  intake_user: oskar.dunklee@spare.com
  schema_version: 3
  onsite_completed: false                  # gates what-we-learned
  onsite_date: null                        # populated when flag flips
```

Old schemas auto-migrate on load.

**Narrative tag catalog** (`lib/narrative.py::TAGS_LABELS`): `cost_savings` (Cost savings / right-sizing), `productivity` (Productivity / PPVH improvement), `rider_experience` (Rider experience), `modernization` (Platform modernization), `partnership` (Long-term partnership), `compliance` (Compliance / ADA). When tags are populated, the lever table and "Where Spare Stands Apart" bullets reorder so the top of each section serves the primary tag first.

## Multi-modal scope

The engine produces a single combined ROI deliverable spanning up to three modules. Modules are gated by `modules.fixed_route` / `modules.eam` flags (or by presence of the top-level `fixed_route` / `eam` block). DR-only profiles render identically to single-module output.

- **Demand Response** (paratransit) — the historical default. Five levers: optimization, self-serve rider app, AI Voice, commingling, open-fleet overflow.
- **Fixed Route** — supervisor/dispatch capacity recovery + route-deviation automation. Inputs (top-level `fixed_route.*`):
  - `annual_revenue_hours` (critical)
  - `cost_per_revenue_hour` (important, benchmark $130/RH when absent)
  - `current_otp_pct` (important)
  - `annual_ridership` (minor)
  - `route_deviations_per_month` (important, benchmark 300/mo when absent)
  - `call_center_is_systemwide` (important, defaults true)

  Two sub-levers: (1) **supervisor + dispatch capacity recovery** valued as FTE-equivalent (0.5 / 0.75 / 1.0 at Conservative / Midpoint / Optimistic) × the loaded dispatcher rate, framed as **capacity returned to operations, not headcount reduction** (agencies are short-staffed and a layoff framing is wrong); (2) **route-deviation automation** = `deviations/mo × 12 × minutes_each × automation_pct × dispatcher_per_minute`. Defaults: 7.5 min/deviation, 50/70/85% automated. AI Voice deflection is NOT modeled here — when `call_center_is_systemwide=true`, the DR AI Voice lever already runs on the combined call volume in `operational.annual_call_volume`. Double-counting is prevented.
- **EAM (Fleet Maintenance)** — `annual_maintenance_spend × efficiency_pct` (uptime/PM-compliance/reactive-repair reduction, NOT labor) + incumbent license retirement. Inputs (top-level `eam.*`):
  - `annual_maintenance_spend` (critical)
  - `fleet_size` (important)
  - `incumbent_license_cost` (important)
  - `efficiency_pct` (minor; scalar or `{conservative, midpoint, optimistic}` dict; benchmark 4/7/10%)
- **Extras** — `extras.software_retiring` (list of `{name, annual_cost}`), `extras.on_prem_server_annual_cost`, `extras.dispatch_headcount_reduction` (`{fte_count, loaded_cost_per_fte}`), `extras.other_savings`. Each flows in as a verbatim line item (no scenario ramp on retirements; 50% Y1 ramp on headcount). Software retirements pair naturally with the EAM/RouteMatch/DS-tool consolidation narrative.

Out of scope (rendered as RFP-spec / compliance notes, **never as $**): automated stop announcements (ABSA), automatic passenger counter (APC) hardware, head-sign automation. These are capital / compliance, not opex.

When FR or EAM is in scope, the cover title flips to "Multi-Modal Software Simulation," the cover badge lists the modules, and the report adds an "Additional Pillars" section with per-module scenario tables (Conservative / Midpoint / Optimistic) plus a verbatim line-item table for extras.

The severity gate scopes its checks per module: FR critical fields only block render when the FR module is in scope; same for EAM. DR-only profiles never hit FR/EAM gates.

## Pre-onsite vs post-onsite renders

The same prospect profile produces two visually consistent but narratively different ROI reports depending on `metadata.onsite_completed`:

- **Pre-onsite**: Section 1 reads "What the Data Shows for {agency}" and tells the reader Spare hasn't been onsite. Methodology lead-in is data-driven. Lever-table prose pulls from `_LEVER_PROSE_PRE_ONSITE` (no claimed observations).
- **Post-onsite**: Section 1 reads "What We Heard at {agency}" and references the companion `What We Learned` doc. Methodology lead-in is observation-grounded. Lever-table prose uses the SE's verbatim observations from `observations.by_lever` when populated, falling back to `_LEVER_PROSE_POST_ONSITE`.

Full walkthrough: `docs/pre-post-onsite-flow.md`.

## Render-time guards

Every PDF render runs through these guards:

- **Severity gate** (`lib/severity.py`). Hard-blocks render if any field marked `severity="critical"` is missing. The block envelope includes per-field actionable next-step text so the SE (or AE / BDR) knows exactly what to ask the agency for.
- **Number consistency audit** (post-render PDF parse). Verifies every canonical engine-output figure (per-scenario year-1, long-run, 5-year cumulative) appears in the rendered PDF. Catches the bug class where one figure is computed once but rendered differently in one of the tables.
- **Voice guards** (`lib/voice_guards.py`). Advisory warnings — never block render — when the profile contains commitment-language phrases ("Spare commits to…", "guaranteed savings") or em-dash relics (`--` between words). Surfaced in the response envelope as `voice_warnings`.
- **NTD code lint**. `operational.tx` → warning to use `operational.pt` per FTA NTD canonical code. Accepts both for back-compat.
- **Acronym auto-insertion** (`lib/acronyms.py`). First occurrence of every glossary acronym expands ("Boardings Per Vehicle Hour (BPVH)"); subsequent occurrences stay bare. Plural-aware.
- **Onsite-completion gate** (`build-what-we-learned`). The qualitative companion PDF refuses to render until the profile shows evidence of a completed onsite.

## Post-onsite doc pair

After a real onsite discovery visit, the SE produces two PDFs that ship together. The qualitative doc reads first, the financial doc reads second:

- **`build-what-we-learned`** captures what Spare observed on the floor: a verbatim cover quote, leadership themes, one workflow per page with named heroes (first name plus role), what is working at the agency today, and how the day changes with Spare. No numeric service-level commitments, no productivity-target promises. The doc observes and diagnoses; it does not project.
- **start-roi's render-only mode** carries the projection: scenario ranges, five-year outlook, per-lever breakdown, methodology, risk assessment.

The qualitative doc's last paragraph hands off to the financial doc by name. The financial doc's first section references the qualitative diagnosis by name. Both render through Chris Adams' canonical template so the two PDFs read as a visual pair.

Discovery profile schema lives at `lib/data/discovery_profile_example.yaml`. The CDTA onsite (May 2026) was the first deal to use the doc pair.

## Companion plugins

Encore sits in the middle of a three-plugin chain that covers the SE workflow end-to-end:

```
prospect call coming up
  |
  ├─> showtime: spin up the SimCity sim, demo the live map
  |               (showtime:create-simulation, showtime:audit-simulation,
  |                showtime:roi-from-simulation hands sim outputs to encore)
  |
  ├─> encore:   start-roi (intake → tuner → PDF)
  |             (after onsite: build-what-we-learned for the doc pair;
  |              sim outputs: se-analysis-report)
  |
  └─> checkmate: respond to the RFP that follows
                 (checkmate:fill-rfp-matrix, checkmate:review-rfp-draft)
```

Each plugin reads from the same prospect profile when possible. The handoff points:

- **Showtime → encore.** `showtime:roi-from-simulation` queries Analytics V2 cubes for BPVH / OTP / trip counts from a completed simulation and writes a `sim_handoff v1` YAML that `encore:se-analysis-report` consumes. The versioned schema lives at `skills/se-analysis-report/references/sim-handoff-schema.md`.
- **Encore → checkmate.** When the prospect's RFP arrives, checkmate reads the encore profile so the RFP responses cite the same operational data and projection as the ROI deliverable.

## Testing

Golden-master smoke tests live at `encore/tests/golden_master.py`. Renders five archetypal profiles (CDTA, Canadian no-NTD agency, fixed-route-only, minimal-profile, CDTA-pre-onsite variant) and verifies invariants on each. Run before any patch ship:

```bash
python3 encore/tests/golden_master.py
```

## Attribution

The canonical PDF template (`report_template.py`), the brand-style guide, the APTA / NTD / demographic reference files, and the HART V8 visual benchmark were originally authored by **Chris Adams** (chris.adams@spare.com). Brand colors and typography swapped to Spare's purple palette and Poppins typography per `assets/brand-style/spare-brand-guide.md` while preserving Chris's calibrated structural choices.

## Version history

| Version | Highlights |
|---------|------------|
| 1.4.0   | Entry-point collapse: start-roi becomes the only general entry point, absorbing the guided intake, headline-numbers, CSV, and render-only flows as modes (see migration note above). DS-token auth stack removed. Customize Assumptions artifact gains real profile pre-fill via an injection block. sim_handoff v1 schema documented for the showtime handoff. se-analysis-report visual guidance reconciled with the actual purple/Poppins template and slimmed via references. |
| 1.1.1   | Schema reworked to match SE intake patterns: top-level `fixed_route.*`, `eam.*`, `modules.*` blocks (v1.1.0 nested-under-operational paths still accepted for back-compat). FR lever model rewritten: supervisor/dispatch FTE-equivalent capacity recovery (0.5/0.75/1.0 at C/M/O, framed as capacity returned NOT headcount reduction) + route-deviation automation (`deviations/mo × 12 × minutes_each × automation_pct × dispatcher_per_minute`). EAM efficiency now reads `eam.efficiency_pct` from the profile (scalar or per-scenario dict). Engine version string bumped to 1.1.1. Plugin description rewritten to name FR + EAM as first-class modules. `apply_minor_defaults` respects pillar scope so DR-only profiles never get FR/EAM defaults written. Acceptance: BRTA midpoint Y1 lands $487K against ~$243K DR-only baseline; software_retiring delta verified at exactly $130K. |
| 1.1.0   | Multi-modal scope (first cut). New Fixed Route + EAM pillars and `extras` line-item channel. Severity gate scopes per-pillar. Multi-modal cover + section structure. BRTA archetype added to golden masters. |
| 1.0.1   | Closed three pre-onsite leaks in the financial ROI: AI Voice "Where Spare Stands Apart" bullet, post-launch support paragraph referencing "the companion What We Learned," and reinvestment-narrative "Throughout the onsite" line. All flex on `onsite_completed` now. Onsite flag accepts `metadata.onsite_completed`, `discovery.onsite_completed`, or `discovery.mode: onsite`. |
| 1.0.0   | Documentation pass + companion-plugin chain documented. Plugin declared stable. |
| 0.16.0  | Narrative-driven lever ordering. `strategic.narrative.seed` + `strategic.narrative.tags` reorder the lever table and "Where Spare Stands Apart" bullets. |
| 0.15.5  | Golden-master smoke tests for 5 archetypal agencies. |
| 0.15.4  | Intake error messages rewritten for non-experts. |
| 0.15.3  | Hard severity gate with per-field actionable prompts. Voice guards (commitment language, em-dash) on the financial report. |
| 0.15.2  | Profile resolver edge cases (NTD ID lookup, slug-collision protection, suggest_close_matches). Tuner gets commingling. |
| 0.15.1  | Render-time validation guards: number-consistency audit, NTD code lint, acronym auto-insertion. |
| 0.15.0  | Pre-onsite vs post-onsite ROI flow. Schema v3 adds `metadata.onsite_completed` + `observations` namespace. `build-what-we-learned` gates on onsite completion. |
| 0.14.1  | ROI PDF fully agency-agnostic. Service brand names, incumbent platforms, call mix, regional descriptor flow from `strategic.naming` with generic fallbacks. |
| 0.14.0  | `build-what-we-learned` skill: qualitative onsite-diagnosis companion PDF. |
| 0.13.x  | Severity engine, 5-lever calculation parity with DS-tool, Customize Assumptions artifact. |
| 0.12.x  | Chris Adams' canonical PDF template adopted as single source of visual truth. |
| 0.11.x  | MCP server for `generate_roi_pdf`. |
| 0.10.x  | NTD live lookup + bundled snapshot fallback. |
