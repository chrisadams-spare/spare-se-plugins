# start-roi modes: headline, render-only, CSV branch

Detailed behavior for the three non-default modes (formerly separate skills,
now modes of `start-roi` — see the migration note in the plugin README).

---

## Headline mode — chat numbers only, no PDF

For fast exploration against a saved profile. Sub-second, offline, no PDF
render. Use when the user asks for "headline numbers", "the midpoint",
"show me the ROI" with no CSV attached and no PDF requested.

### Flow

1. **Resolve the prospect.**

   ```python
   import sys
   sys.path.insert(0, '<plugin_root>/lib')
   import profile

   prof = profile.resolve_profile(user_input)
   ```

   If `prof is None`, offer to run the guided intake first (see
   `references/intake.md`) — never re-prompt for inputs intake would have
   captured.

2. **Pick the scenario.** Default `midpoint`. Honor explicit choice:
   "conservative" / "optimistic" / "run all three" (comparison table).

3. **Run the calculation locally.**

   ```python
   import roi_engine, scenarios

   inputs = profile.calculation_inputs(prof)
   levers = scenarios.get_scenario(scenario_name)
   result = roi_engine.calculate(**inputs, levers=levers)
   ```

   Apply any persisted lever overrides:

   ```python
   from lever_schema import merge_lever_overrides
   if lever_overrides:
       levers = merge_lever_overrides(levers, lever_overrides)
   ```

4. **Present the headline numbers** with the canonical formatter:

   ```python
   from results import format_calculation_summary
   print(format_calculation_summary(result,
                                    agency_name=prof['agency']['name'],
                                    scenario=scenario_name))
   ```

   Output shape:

   > **Whitehorse Transit ROI - Midpoint Scenario**
   >
   > **Year 1:** $2.82M
   > **Long-run:** $4.26M
   >
   > **Year-1 contribution breakdown:**
   > - Optimization / Dispatching: $988K (35%)
   > - Self-Serve Tools (Rider App): $785K (28%)
   > - AI Voice: $604K (21%)
   > - Open Fleet / TNC Utilization: $445K (16%)
   >
   > **Not applicable:**
   > - Commingling - requires multiple service types

5. **Offer next steps**: branded PDF (switch to render-only mode below),
   scenario comparison, or assumption tuning (`tune-assumptions`).

### Comparison mode

```python
results = {s: roi_engine.calculate(**inputs, levers=scenarios.get_scenario(s))
           for s in ['conservative', 'midpoint', 'optimistic']}
```

| Scenario | Year 1 | Long-run |
|---|---|---|
| Conservative | $X | $Y |
| Midpoint | $X | $Y |
| Optimistic | $X | $Y |

### Failure modes

- **No profile** — hand off to guided intake.
- **Profile missing required fields** — `profile.missing_required_fields(prof)`
  returns the list; ask only for those.
- **Unknown scenario name** — default to midpoint and say so.

Headline mode never persists results; each run is fresh from the profile.

---

## Render-only mode — PDF from an existing profile

For when a profile already exists and the user just wants the deliverable
("give me the PDF", "render it", "save the analysis as a PDF"). Skips
intake, ingest, and the artifact entirely.

### Flow

1. **Resolve the prospect** (`profile.resolve_profile`). If no profile
   exists, run guided intake instead — don't try to render.

2. **Call the MCP tool.**

   ```python
   import yaml
   result = mcp("generate_roi_pdf", {
       "profile_yaml": yaml.safe_dump(prof),
       "out_dir": "<optional explicit dir>",
   })
   ```

   The server runs the severity gate (refuses to render if critical fields
   are missing), runs the engine across Conservative / Midpoint /
   Optimistic, and renders through the canonical template.

3. **Surface the file** with a `computer://` link plus the headline numbers
   from the response envelope's `totals`. Keep the postamble short.

### Agency-specific narrative without hardcoded prose

The renderer pulls service brand names, incumbent platform names, rider-call
language mix, and regional regulatory context from the profile's optional
`strategic.naming` block:

```yaml
strategic:
  competitor: "Trapeze"
  naming:
    paratransit_service:    "STAR"       # service brand for paratransit
    microtransit_service:   "FLEX"       # service brand for microtransit
    incumbent_paratransit:  "Trapeze"    # current paratransit platform
    incumbent_microtransit: "Moovit"     # current microtransit platform
    call_languages:                       # rider-call language mix
      - "Arabic"
      - "Spanish"
      - "Hindi"
      - "Mandarin"
    regional_descriptor:    "New York"   # for the TNC regulatory paragraph
```

Every field is optional. Absent values fall back to generic phrasing
(`paratransit`, `microtransit`, `the incumbent platform`, `the non-English
calls`, `relevant to the agency's regulatory region`). A CDTA report says
STAR/FLEX/Trapeze/Moovit/New York; a Whitehorse Transit report says
paratransit/microtransit/the incumbent platform; both render through the
same code path. If a prospect has agency-specific vocabulary worth
surfacing, populate the `naming` block during intake or edit the profile
before render.

### Failure modes

- **Severity gate fires** — the tool returns `block_pdf: true` with the
  missing critical fields. Tell the user which fields are missing and
  collect them (fetch suggestions or direct entry) before retrying.
- **`reportlab` not installed** — the tool surfaces the error and install
  command (`pip install reportlab --break-system-packages`).
- **Template not found** — restore
  `skills/se-analysis-report/assets/report-template/report_template.py`
  from the repo. Never fall back to writing custom PDF code; the canonical
  template is the single source of visual truth.

---

## CSV branch — details beyond the main flow

The main SKILL.md covers ingest and the manifest-baseline helper. Extra
detail for trip-manifest CSVs:

### Column-role detection

```python
mapping = csv_ingest.detect_columns(csv_path, llm_resolver=resolve_with_haiku)
```

The heuristic detector (regex + dtype) maps 90%+ of common transit manifest
formats. Required roles: `trip_id`, `rider_id`, `scheduled_pickup_time`,
`actual_pickup_time`, `dropoff_time`, `vehicle_id`. Optional: `driver_id`,
`pickup_address`, `dropoff_address`, `trip_distance_miles`, `rider_no_show`,
`service_type`. If any required role is missing or below 80% confidence, use
a cheap LLM call per ambiguous column, then show the detected mapping (role,
CSV column, confidence) for confirmation before aggregating.

### Assumptions confirmation

Before aggregating, confirm the cost parameters and OTP measurement
settings (mirroring the platform's Customize Assumptions panel): cost per
vehicle hour (default $95), cost per call (default $5), OTP window (default
±15 min), penalize-early-arrivals (default yes). Persist into the profile's
`assumptions` block via `profile.set_assumption`.

### Aggregate and merge

```python
summary = csv_ingest.aggregate_manifest(csv_path, mapping,
                                        cost_per_vh=cost_per_vh,
                                        otp_window_min=otp_window,
                                        penalize_early_arrivals=penalize_early)
prof = csv_ingest.merge_into_profile(prof, summary)
profile.save_profile(prof["_slug"], prof)
```

Show the per-day-type aggregates (trips, VRH, BPVH, OTP), the combined
figures, and the annualization before proceeding to severity
classification. Manifest-derived OTP/BPVH land in
`metadata.manifest_summary` and are used by the report automatically.

### CSV failure modes

- **Missing required columns** — surface which roles couldn't be detected;
  ask the user to identify them by column name.
- **Unrecognized datetime format** — extend `_DT_FORMATS` at the top of
  `csv_ingest.py` and resubmit.
- **Manifest covers < 7 days** — annualization becomes lossy; warn and
  suggest a longer window.
- **Implausible trip durations** — rows with negative or >8h
  pickup-to-dropoff intervals are skipped (logged in the summary); surface
  the skip count if large.

The CSV branch does NOT run a Spare Engine simulation. Manifest ingest
captures the agency's CURRENT state; projected BPVH / OTP come from the
5-lever model. For sim-driven figures, use showtime's `roi-from-simulation`
and `se-analysis-report`.
