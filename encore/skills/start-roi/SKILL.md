---
name: start-roi
description: The unified entry point for building an agency ROI from any combination of data the SE has (or none). Triggers when the user drops in agency data (CSV trip rows, CSV driver shifts, CSV metrics, paste-block, TDP PDF, or just an agency name) and asks for an ROI analysis. The skill orchestrates ingest -> severity classification -> source suggestions for missing fields -> Customize Assumptions artifact launch with pre-filled data -> structured "anything else to include?" extras step -> ONE final PDF. Exact trigger phrases include "start an ROI for [agency]", "build an ROI from these files", "I have this agency data, do an ROI", "ROI analysis with what I have", "let's run an ROI on [agency]". DO NOT use this skill when the SE explicitly wants only the tuner (route to tune-assumptions), only headline numbers without a PDF (route to roi-quick), or just wants the PDF from an existing profile (route to download-report).
---

# start-roi — the unified ROI flow

This is the canonical entry point for building an agency ROI. One skill, one PDF.

## What the flow does

The SE drops any combination of:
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
- Surface the suggestions to the SE in chat as a numbered list:

  > **Annual paratransit ridership** — needed for the engine. Three sources:
  > 1. NTD 2024 by-Mode dataset: 479,518 trips ([FTA NTD](https://...))
  > 2. Agency operational summary: "STAR Ridership: 367,862" ([cdta.org](https://cdta.org/about/by-the-numbers))
  > 3. TDP page 32: "average monthly STAR ridership 30,655" -> ~367,860 annualized
  >
  > Which one? (1/2/3, or paste your own value)

Each accepted suggestion writes the value AND its source citation into the profile.

### 3. Launch the Customize Assumptions artifact

Once severity report has zero red fields (or the SE accepts proceeding with reds — though the PDF generation will still block until they're filled), open the artifact pre-filled with the profile. The artifact:
- Shows the severity banner sticky at the top: counts of red/amber/green.
- Each field row has a colored badge (green = sourced, amber = defaulted or user-entered, red = critical missing).
- Source URLs / citations are shown inline.
- The Generate-PDF button is disabled while any red badges remain.

Tell the SE: "Tune any of the assumptions you want, then click Generate Branded PDF."

### 4. Extras prompts

The artifact's "Anything else to include?" section is populated from `mcp__encore-engine__list_extras_prompts`. Prompt the SE in chat if they haven't filled any extras after a beat:

> Any deal-specific adders to include? Common ones: on-prem server costs being retired, separate microtransit/IVR software licenses being retired, dispatch FTE consolidation, fleet-electrification incentives.

The SE fills the extras inline in the artifact. The values are passed alongside the profile when Generate-PDF is clicked.

### 5. Generate ONE PDF

The artifact's Generate-PDF button calls `mcp__encore-engine__generate_roi_pdf`. The server runs severity gate -> calc -> PDF render. If anything fails the SE sees the error inline.

Return the PDF path to the SE. ONE pdf per Start-ROI invocation.

## Hard rules

1. ONE Start-ROI invocation produces ONE PDF. If the SE wants variants, they re-tune assumptions in the artifact and click Generate again (which produces a second PDF, distinct filename).
2. Every fetched value gets explicit SE confirmation before populating. Never silently write a fetched value into the profile.
3. Never generate a PDF while critical fields are missing. The severity gate in the MCP server is the enforcement point; this skill is the UX layer.
4. When the SE only provides an agency name, drive the flow through `mcp__encore-engine__fetch_field_suggestions` for every field rather than asking 15 questions in chat.
5. If a CSV ingest returns vendor_confidence < 50%, ask the SE before proceeding: "I couldn't auto-detect the vendor for this CSV (headers: ..., A, B, C). Should I treat it as Trapeze PASS / RideCo / Via / Adept / generic?"

## Skill routing

This skill supersedes the previous "drop a CSV + ask for ROI -> `roi-detailed`" route. Other skills remain callable for power users:
- `tune-assumptions` if the SE explicitly wants only the tuner.
- `roi-quick` for chat-only headline numbers (no PDF).
- `download-report` for re-rendering a PDF from an existing profile.
- `agency-intake` for a chat-only profile build with no ROI / PDF requested.

## Output

A single `<agency_short>_Spare_Paratransit_ROI_<date>.pdf` in `~/encore-reports/` (or `$ENCORE_OUTPUT_DIR`). The MCP server returns the absolute path; surface it to the SE as a `computer://` link.
