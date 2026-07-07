---
name: start-roi
description: Builds a transit-agency ROI from whatever the user has — nothing at all, just an agency name, CSV trip manifests or driver shifts, a metrics paste block, a TDP PDF, or an existing saved profile. The single entry point for ROI work, whether the user wants to start or run an ROI for an agency, get quick headline numbers in chat (no PDF), analyze an uploaded CSV or trip manifest, build or update a prospect profile, or just render/download the branded PDF from an existing profile. Modes: guided intake when no data exists; CSV ingest branch for agency-provided data; headline mode for chat-only numbers; render-only mode to (re)generate the PDF from a saved profile. Orchestrates ingest, severity classification, source suggestions for missing fields, a pre-filled Customize Assumptions artifact, a structured extras step, and one final PDF. Route elsewhere only when the user wants just the interactive tuner (tune-assumptions) or a sim-grounded consulting report (se-analysis-report).
---

# start-roi

One skill, one flow, one PDF. Every ROI request lands here first.

## Pick the mode

Classify the request before doing anything else:

| Situation | Mode |
|---|---|
| No data, or just an agency name, or "build a profile" | **Guided intake** (Step 0 below, then the full flow) |
| CSV upload (trip manifest, driver shifts, metrics export) + ROI request | **CSV branch** — ingest first (Step 1), then the full flow |
| Saved profile exists and the user wants numbers in chat, no PDF ("headline numbers", "what's the midpoint look like") | **Headline mode** — run the engine locally, print the summary, stop. See `references/modes.md` |
| Saved profile exists and the user just wants the PDF ("give me the PDF", "render the deliverable") | **Render-only mode** — call `generate_roi_pdf` directly, skip intake/ingest. See `references/modes.md` |

Headline and render-only modes are documented in detail (output format, scenario handling, `strategic.naming` fallbacks, failure modes) in `references/modes.md`. The rest of this file is the full orchestrated flow.

## Step 0: Interview the user before ingesting anything

Do not assume the framing. Before any ingest, classify_severity, or render call, open with `AskUserQuestion` covering the nine intake questions below (4 per call, so 2-3 batches). Skip questions whose answer is already obvious from the first message. Persist the answers into the in-progress profile, then move to Step 1.

1. **Deliverable.** ROI/capacity report · "What We Learned" companion · slide deck · combination?
2. **How to measure improvement.** Dollar savings · operational capacity (trips / vehicles / FTEs) · growth runway · blend. Default for public agencies: operational capacity + growth, dollars notional only. Maps to `value_mode` (`operational | dollar | growth | blend`).
3. **Primary theme.** Cost reduction · efficiency · growth-accommodation · modernization/reliability · headcount-neutral reinvestment.
4. **Audience.** Agency executives · board · procurement · operations.
5. **Levers in scope** (multi-select). optimization/dispatch · self-serve · AI Voice · eligibility · Scout/analytics · EAM · fixed route · open-fleet/TNC · commingling. Ask explicitly which to **exclude** — open-fleet/TNC and commingling are commonly out of scope for small public agencies.
6. **Cost basis.** Avoidable/marginal $/VRH available · fully-allocated as a value-of-capacity proxy. Maps to `assumptions.cost_basis` (`avoidable | fully_allocated`).
7. **Data on hand.** NTD baseline · trip manifest (single day vs full year) · call-center export · eligibility volumes · run-cut/schedule · fleet counts. Multi-select.
8. **Simulation prominence.** Live engine replay (writes to a UAT org) · offline full-year analysis · neither. Maps to `metadata.sim_weight` (`primary | corroborating | none`; default corroborating).
9. **Onsite completed?** Yes · no. If yes, also collect the cover quote + per-lever observations later (`metadata.onsite_completed: true` and `observations.by_lever.*`).

Write the answers into the profile (top-level + `assumptions` + `metadata` + `levers` blocks) before any other step. Disabled levers go into `levers.<name>: false` so the engine drops them everywhere.

When the user has no data at all, run the conversational guided intake documented in `references/intake.md` — plain-language questions, live NTD lookup with narrated progress, sensible defaults, saved YAML profile. That reference also covers updating an existing profile and NTD failure modes.

### When the user supplies a trip manifest

Call `mcp__encore-engine__ingest_data` against the manifest path AND, if the manifest is full-year (>= 60 distinct days), `lib/ingest/manifest_baseline.py::ingest_manifest()`. The latter computes:

- `operational.annual_ridership` (counted from completed trips)
- `operational.demand_growth_q1_q4_pct` (derived: ((Q4 - Q1) / Q1) × 100)
- A `sources` block tagged correctly (`agency_provided` for counted figures, `derived` for the growth rate).

The growth rate flows into the cover RUNWAY tile and the Demand-vs-Capacity table automatically. Single-day manifests are flagged with an `error` and not accepted as a full-year baseline — use the live replay or ask for a longer export. Column-role detection, the assumptions confirmation step, and CSV failure modes are documented in `references/modes.md`.

## What the flow does

The user drops any combination of:
- A trip-requests CSV (clean schema, Trapeze PASS event-rows, RideCo, Via, Adept)
- A driver-shifts CSV
- A metrics paste block ("STAR Ridership: 367,862" etc.)
- A TDP / SRP / agency-published PDF
- An agency operational-summary URL
- Just an agency name

…and gets ONE consulting-grade ROI PDF back, with every figure either sourced (cited inline) or asterisked-and-explained in the appendix.

## The flow

### 1. Inventory what was dropped

Inspect the user's message + uploads:
- Each `.csv` file -> call `mcp__encore-engine__ingest_data` with its path.
- Each `.pdf` file -> extract text via `fetch.tdp_pdf.extract_text_from_pdf` (or the equivalent bash one-liner with `pdfplumber`), keep the text in memory for fetch-suggestion calls.
- Each agency-website URL -> use WebFetch.
- Each paste block -> heuristic-parse for `STAR Ridership: X`-style key:value lines.

Build an initial profile dict by merging every ingest's `derived` map.

### 2. Classify severity

Call `mcp__encore-engine__classify_severity` with the in-progress profile YAML. The report tells you exactly which fields are red/amber/green.

For each red (critical missing) and amber (important missing) field:
- Call `mcp__encore-engine__fetch_field_suggestions` with the field name, the profile YAML, the agency's NTD ID (if known), the agency's website domain (if known), and the TDP PDF text (if uploaded).
- Surface the suggestions in chat as a numbered list:

  > **Annual paratransit ridership** — needed for the engine. Three sources:
  > 1. NTD 2024 by-Mode dataset: 479,518 trips ([FTA NTD](https://...))
  > 2. Agency operational summary: "STAR Ridership: 367,862" ([cdta.org](https://cdta.org/about/by-the-numbers))
  > 3. TDP page 32: "average monthly STAR ridership 30,655" -> ~367,860 annualized
  >
  > Which one? (1/2/3, or paste your own value)

Each accepted suggestion writes the value AND its source citation into the profile.

### 3. Launch the Customize Assumptions artifact, pre-filled

Once the severity report has zero red fields (or the user accepts proceeding with reds — the PDF generation will still block until they're filled), open the artifact pre-filled with the profile.

**Pre-fill is mandatory, not optional.** The artifact HTML at `skills/tune-assumptions/assets/customize_assumptions.html` contains an injection block:

```html
<script id="profile-data" type="application/json">{}</script>
```

Before creating the artifact: copy the HTML to your scratch space, replace the `{}` body of that script tag with the current profile as JSON (agency, operational, strategic, assumptions incl. `lever_overrides`), then call `mcp__cowork__create_artifact` with `html_path` pointing at the edited copy and `mcp_tools` listing the encore-engine tools the artifact calls (`generate_roi_pdf`, `classify_severity`, `list_extras_prompts`). The artifact reads the block at init and falls back to its built-in generic defaults when the block is empty.

The artifact:
- Shows the severity banner sticky at the top: counts of red/amber/green.
- Each field row has a colored badge (green = sourced, amber = defaulted or user-entered, red = critical missing).
- Source URLs / citations are shown inline.
- The Generate-PDF button is disabled while any red badges remain.

Tell the user: "Tune any of the assumptions you want, then click Generate Branded PDF."

### 4. Extras prompts

The artifact's "Anything else to include?" section is populated from `mcp__encore-engine__list_extras_prompts`. Prompt the user in chat if they haven't filled any extras after a beat:

> Any deal-specific adders to include? Common ones: on-prem server costs being retired, separate microtransit/IVR software licenses being retired, dispatch FTE consolidation, fleet-electrification incentives.

The user fills the extras inline in the artifact. The values are passed alongside the profile when Generate-PDF is clicked.

### 5. Generate ONE PDF

The artifact's Generate-PDF button calls `mcp__encore-engine__generate_roi_pdf` directly via the Cowork MCP bridge. The server runs severity gate -> calc -> PDF render. If anything fails the user sees the error inline. Outside Cowork, the button falls back to downloading the YAML; render it yourself with the same tool.

Return the PDF path to the user. ONE pdf per start-roi invocation.

## Hard rules

1. ONE start-roi invocation produces ONE PDF. If the user wants variants, they re-tune assumptions in the artifact and click Generate again (which produces a second PDF, distinct filename).
2. Every fetched value gets explicit user confirmation before populating. Never silently write a fetched value into the profile.
3. Never generate a PDF while critical fields are missing. The severity gate in the MCP server is the enforcement point; this skill is the UX layer.
4. When the user only provides an agency name, drive the flow through `mcp__encore-engine__fetch_field_suggestions` for every field rather than asking 15 questions in chat.
5. If a CSV ingest returns vendor_confidence < 50%, ask before proceeding: "I couldn't auto-detect the vendor for this CSV (headers: ..., A, B, C). Should I treat it as Trapeze PASS / RideCo / Via / Adept / generic?"

## Skill routing

start-roi is the only general entry point; guided intake, headline numbers, CSV analysis, and render-only PDF generation are all modes of this skill. Other skills remain for specific jobs:
- `tune-assumptions` when the user explicitly wants only the interactive tuner artifact.
- `se-analysis-report` when the user has Spare Engine simulation outputs and wants the consulting-grade sim-grounded report.
- `build-deck` / `build-what-we-learned` for the presentation and qualitative onsite companions.

## Output

A single `<agency_short>_Spare_Paratransit_ROI_<date>.pdf` in `~/encore-reports/` (or `$ENCORE_OUTPUT_DIR`). The MCP server returns the absolute path; surface it as a `computer://` link.
