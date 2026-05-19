# Encore

End-to-end ROI analyses for transit prospects, runnable from Cowork or terminal. Self-contained: live NTD lookup against FTA's Socrata API, local 5-lever calculation engine matched to DS-tool to the cent, local PDF renderer that produces a HART-style branded report. Pairs with [showtime](../showtime) for the demo that precedes the deliverable.

> **Beta.** Encore is in active development. Report issues in the SE channel; the maintainer fixes them on the next push.

## What it does

The standard ROI workflow at Spare goes intake -> calculation -> deliverable PDF. Historically that meant logging into the DS tool, pasting NTD aggregates by hand, picking a scenario, then waiting for the PDF render. Encore collapses the whole chain into one chat session.

- *"Start an ROI for Whitehorse Transit"* -> agency-intake walks you through the 5-step setup, looks up the agency in the FTA's National Transit Database, saves a YAML profile, hands off.
- *"Run the midpoint ROI"* -> roi-quick reads the profile, runs all five levers locally, prints the headline numbers in chat in milliseconds.
- *"Give me the PDF"* -> download-report renders a HART-style branded PDF (cover, executive summary, lever breakdown, 5-year projection) to your outputs folder.

## Skills

- **`agency-intake`** - Friendly 5-step intake. Identify the prospect, look up FTA NTD data live, confirm the operational baseline (trips, vehicle hours, call volume, costs), capture strategic priorities, save a YAML profile to `~/.encore/prospects/<slug>.yaml`. Plain language, progress narration, sensible defaults. Designed so first-time users (AE, BDR) can finish without prior Spare knowledge.
- **`roi-quick`** - Headline ROI numbers from a saved profile. Sub-second, offline. Default scenario is Midpoint; supports Conservative / Optimistic / "compare all three." No DS-tool auth required.
- **`roi-detailed`** - Advanced Mode for when an agency provides a CSV of real operational data. Wraps DS tool's column detection + calculation. (DS tool auth still required for this skill until we replicate Advanced Mode locally.)
- **`tune-assumptions`** - Override per-lever assumptions (productivity %, AI Voice eligibility, app adoption rates, etc.) before re-running.
- **`download-report`** - Render the branded PDF locally with the bundled ReportLab renderer. HART-style: navy cover, KPI tiles, executive summary, methodology, lever breakdown, 5-year projection, risk assessment, conclusions, sources, disclaimer.
- **`build-what-we-learned`** - Render the qualitative onsite-diagnosis companion PDF. Driven by a discovery profile YAML (verbatim cover quote, leadership themes, per-workflow observations with attributed heroes, what is working at the agency, how the day changes with Spare). Pre-flight guards flag commitment language and em-dash relics before render. Pairs with `download-report` to produce the post-onsite doc pair. Trigger phrases: *"Build the what we learned doc"*, *"Draft the onsite findings"*, *"Create the discovery diagnosis"*.
- **`auth`** - Capture a DS-tool session token. Only needed for `roi-detailed` (Advanced Mode CSV) and the optional "verify against DS" cross-check.

## Data sources

**NTD lookup** uses FTA's verified Socrata datasets at `data.transportation.gov`:

- `6y83-7vuw` - "NTD Annual Data View - Service (by Agency)" - all-mode rollup
- `4fir-qbim` - "2022-2024 NTD Annual Data - Service (by Mode)" - per-mode breakdown for service-type inference

Live data is cached for 30 days. If FTA is unreachable, encore falls back to a bundled snapshot at `lib/data/ntd_agencies.csv`. Canadian and other non-NTD-reporting agencies live entirely in the bundled snapshot.

**ROI engine** (`lib/roi_engine.py`) is reverse-engineered from real DS-tool API responses across all three scenarios and validated to the cent. Five levers: optimization / dispatching, self-serve rider tools, AI voice, commingling (multi-service), open fleet / TNC. Year-1 figures account for adoption ramp; long-run figures reflect steady state.

**PDF renderer** (`lib/pdf_report.py`) uses ReportLab to produce a HART-style branded report. Layout matches Chris Adams' canonical SE deliverable: navy cover with agency name + 4 KPI tiles, executive summary with 5-tile KPI strip, current state analysis, methodology, lever breakdown, 5-year projection, risk assessment, conclusions, sources, disclaimer.

## Profile schema

Every prospect that intake walks through gets one YAML file:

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
metadata:
  intake_completed_at: "2026-05-05T10:24:00"
  ntd_source: fta_live   # fta_live | bundled | manual
  intake_user: oskar.dunklee@spare.com
  schema_version: 1
```

Every other skill reads from this file rather than re-prompting the user.

## Consulting-grade ROI reports (`se-analysis-report`)

For high-stakes deliverables (formal RFP responses, presentations to city officials, deals where the ROI document is itself part of the scoring), encore bundles `se-analysis-report` - a polished, consulting-grade report builder originally authored by [Chris Adams](mailto:chris.adams@spare.com). The skill encodes Spare's exact brand colors, typography, table styles, and visual hierarchy in a bundled ReportLab template (`assets/report-template/report_template.py`) calibrated against the HART Simulation Report V8 visual benchmark.

Two PDF paths now coexist in encore:

- **`download-report`** - quick branded PDF straight from the YAML profile. Good for internal review, scenario comparison, and anything where an SE wants the headline numbers wrapped in a decent-looking deliverable in seconds.
- **`se-analysis-report`** - full consulting-grade report. Use when the prospect is going to submit your output to a board, city council, or formal RFP scoring committee. Typically 14-17 pages, agency-specific data + simulation results + ROI projections + narrative. Trigger phrases: *"Build a simulation report for [agency]"*, *"NTD-driven analysis for [city]"*, *"BPVH analysis for the prospect"*.

Both render against the same baseline data (the YAML profile, the NTD lookup, the 5-lever engine), so the numbers always match.

## Post-onsite doc pair (`build-what-we-learned` + `download-report`)

After a real onsite discovery visit, the SE produces two PDFs that ship together. The qualitative doc reads first, the financial doc reads second:

- **`build-what-we-learned`** captures what Spare observed on the floor: a verbatim cover quote, leadership themes, one workflow per page with named heroes (first name plus role), what is working at the agency today, and how the day changes with Spare. No numeric service-level commitments, no productivity-target promises. The doc observes and diagnoses; it does not project.
- **`download-report`** carries the projection: scenario ranges, five-year outlook, per-lever breakdown, methodology, risk assessment.

The qualitative doc's last paragraph hands off to the financial doc by name. The financial doc's first section references the qualitative diagnosis by name. Together they tell one story: here is what we saw, here is what changes operationally, here is what that produces over time. Both render through the same canonical template (Chris Adams' bundled ReportLab module), so the two PDFs read as a visual pair.

Discovery profile schema lives at `lib/data/discovery_profile_example.yaml`. The CDTA onsite (May 2026) was the first deal to use the doc pair.

## Companion to Showtime

Encore is the post-demo deliverable plugin. Showtime puts vehicles on the live map for the prospect demo; encore turns the data + assumptions into the ROI PDF that follows. Two plugins, one SE workflow.

```
prospect call coming up
  |
  +-> showtime: spin up the SimCity sim, demo the live map
  |
  +-> encore: agency-intake -> profile -> roi-quick -> download-report
                                                          |
                                                          +-> branded PDF
```

## Roadmap

- **v0.5 (current)** - End-to-end NTD -> intake -> calc -> PDF; verified FTA dataset IDs; HART-style local PDF.
- **v0.6** - PPTX output; multi-scenario PDF (Conservative + Midpoint + Optimistic in one document); historical NTD multi-year trend pull.
- **v0.7** - Local Advanced Mode (CSV column detection without DS-tool round-trip); commingling formula calibrated to a real paratransit + microtransit deployment.
- **v1.0** - Full DS-tool feature parity. DS-tool auth becomes optional for power users only.
