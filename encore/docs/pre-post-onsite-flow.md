# Pre→Post Onsite ROI Flow

How to render an ROI before an onsite, and then re-render the same profile after the onsite with the agency-voiced observations layered in.

## The two states

The same prospect profile can render two different ROI reports depending on whether `metadata.onsite_completed` is set:

| State | Section 1 subsection | Methodology lead-in | Lever-table prose |
|---|---|---|---|
| Pre-onsite (`onsite_completed: false`) | "What the Data Shows for {agency}" — explicitly grounded in operational data + simulation, with a paragraph telling the reader Spare hasn't been onsite yet | "Each one addresses a pattern visible in {agency}'s operational data and the simulation" | Data-driven defaults from `_LEVER_PROSE_PRE_ONSITE`. No claims about workflow observations |
| Post-onsite (`onsite_completed: true`) | "What We Heard at {agency}" — references the companion `What We Learned` qualitative doc | "Each one directly answers a friction point observed during the onsite and named in the **What We Learned** companion" | Per-lever, three-tier priority: (1) `observations.by_lever.<lever>` verbatim if SE populated it, (2) `_LEVER_PROSE_POST_ONSITE` fallback otherwise, (3) generic phrasing if neither |

`build-what-we-learned` gates on the same flag: it refuses to render the qualitative companion PDF unless `metadata.onsite_completed: true` (or `discovery.onsite_date` is populated on legacy profiles).

## The flow

### 1. Pre-onsite render — data + sim only

Agency hasn't had an onsite. They've sent over data (NTD baseline, trip manifests, sim outputs from a Spare Engine run). SE wants a credible projection to send before the day-onsite is scheduled.

```bash
# Profile gets created by start-roi's guided intake. onsite_completed defaults to false.
encore start-roi "Whitehorse Transit"
# Optional: tune assumptions
encore tune-assumptions whitehorse-transit
# Render the data-only ROI (start-roi render-only mode)
encore start-roi whitehorse-transit --render-only
```

Result: a 12-section ROI PDF that says "What the Data Shows for Whitehorse Transit," methodology lead reads as a data-driven projection, lever-table prose stays grounded in what the metrics and simulation imply.

### 2. Run the onsite

Spare team goes onsite. SE captures verbatim observations on the floor (see `onsite_best_practices.md` for the playbook). The SE comes home with:

- Verbatim quotes per workflow
- Specific friction points named by named staff
- Updated metrics the team mentioned that differed from published figures

### 3. Layer the onsite findings onto the profile

Open the prospect profile at `~/.encore/prospects/<slug>.yaml`. Set these fields:

```yaml
metadata:
  onsite_completed: true
  onsite_date: "2026-05-13"

observations:
  by_lever:
    optimization: |
      Joe (Scheduler) showed us his morning rebuild process. Two-and-a-half
      hours each day undoing auto-batch un-matches. Same pattern Mike saw at
      the reservation desk the week prior.
    self_serve: |
      Mike (Reservationist) said 30 percent of his daily call volume is
      change-requests that should be self-serve. The cancel-and-rebook
      requirement in the incumbent makes routine edits a three-step process.
    ai_voice: |
      Where-is-my-ride is the dominant inbound call type per the
      reservation team. Multi-language handling (Arabic, Spanish, Hindi,
      Mandarin) currently routes to a single agent.
    commingling: |
      Scott (Senior Dispatcher) named the dual-app blind spot during
      dispatch — drivers running both modes can only see one app at a time
      and dispatch loses visibility on the switch.
    open_fleet: |
      The 2 to 6pm crunch is recurring — 50 morning drivers compress to
      30 by 2pm and the trips can't be made to fit without manual heroics.
  new_metrics:
    - field: current_otp_pct
      value: 76
      note: "10-minute window per Rich; published OTP of 90% is the 25-min window"
```

Each `observations.by_lever.<lever>` field is the SE's verbatim capture from the floor. Use first-name + role attribution. Keep it short — one to three sentences per lever.

`new_metrics` entries override the corresponding `operational.<field>` value before the engine runs, with the note documenting the source. The post-onsite ROI projection automatically reflects the corrected number.

Also build the discovery profile and render the qualitative companion:

```bash
encore build-what-we-learned whitehorse-transit
```

This refuses to render until `onsite_completed: true`. Once it does, you get the qualitative diagnosis PDF that pairs with the financial ROI.

### 4. Re-render the ROI

```bash
encore start-roi whitehorse-transit --render-only
```

Same agency, same engine, different document. Now reads:

- Section 1 subsection: "What We Heard at Whitehorse Transit" referencing the companion `What We Learned` doc
- Methodology lead-in: "Each one directly answers a friction point observed during the onsite and named in the **What We Learned** companion"
- Lever table: each row's right-column prose is the SE's verbatim observation from `observations.by_lever`

The financial numbers may shift if `new_metrics` updated the baseline. The narrative shape changes from data-projection to onsite-grounded diagnosis.

## The deliverable pair

The post-onsite output is two PDFs that ship together:

1. **`<agency>_What_We_Learned_<date>.pdf`** — qualitative diagnosis, one workflow per page, verbatim cover quote, named heroes from the agency's team. Renders via `build-what-we-learned`.
2. **`<agency>_Spare_Paratransit_ROI_<date>.pdf`** — financial projection with the onsite observations layered in. Renders via start-roi's render-only mode (or `generate_roi_pdf` directly).

Ship them as a pair. The qualitative doc reads first; the financial doc reads second.

## What never gets fabricated

The gate exists because the post-onsite versions of the prose claim Spare made observations on the floor. If the SE renders the post-onsite version without actually going onsite, the report claims observations Spare didn't make.

Specific things that are NEVER permitted pre-onsite:

- The "What We Heard at {agency}" section header
- The "Each one directly answers a friction point observed during the onsite" methodology lead
- Any reference to a `What We Learned` companion document
- Specific workflow observations as if Spare had heard them firsthand

The `build-what-we-learned` skill hard-blocks on this. The ROI render flexes its prose around the flag without blocking, since the data-driven version is a legitimate output.

## Migrating an older profile

Profiles created on schema_version 1 or 2 auto-migrate on load:

- `metadata.onsite_completed` defaults to `false`
- `metadata.onsite_date` defaults to `null`
- `observations.by_lever.*` defaults to `null` for all five levers
- `observations.new_metrics` defaults to `[]`

After migration, the profile renders identically to its previous behavior in the pre-onsite state. If the profile was for a deal where the onsite had happened, the SE flips `onsite_completed: true` manually (and optionally backfills `observations.by_lever` from the onsite notes).

## File locations

- Profile: `~/.encore/prospects/<slug>.yaml`
- Schema reference: `encore/lib/profile.py` (top-of-file docstring)
- Renderer flex points: `encore/mcp-servers/encore-engine/server.py::_build_canonical_report` (search for `onsite_completed_flag`)
- Lever-prose banks: `encore/mcp-servers/encore-engine/server.py::_LEVER_PROSE_PRE_ONSITE` / `_LEVER_PROSE_POST_ONSITE`
- Gate logic: `encore/lib/what_we_learned.py::render` (search for "Onsite-completion gate")
