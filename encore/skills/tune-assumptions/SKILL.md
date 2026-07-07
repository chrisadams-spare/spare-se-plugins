---
name: tune-assumptions
description: Opens the interactive Customize Assumptions tuner as a Spare-branded Cowork artifact — sliders for cost/VH, cost/call, OTP window, penalize-early-arrivals, plus per-lever Conservative/Midpoint/Optimistic knobs. Runs a live multi-scenario calculation in the panel; the Generate-PDF button calls the encore-engine MCP server directly to render the canonical report. Use when the user wants to tune or customize ROI assumptions, open the ROI tuner, adjust lever sliders, or explore a live ROI calculator. For a full ROI flow, quick headline numbers, or a one-shot PDF without tuning, route to start-roi instead.
---

# Tune Assumptions

Opens an interactive Customize Assumptions panel as a Cowork artifact. The user can adjust every cost parameter and per-lever knob and watch all three scenarios (Conservative / Midpoint / Optimistic) update live. When ready, one click renders the full canonical 12-section ROI PDF.

Mirrors the DS-tool "Customize Assumptions" surface.

## What the artifact contains

- **Agency identity inputs**: name, short name, NTD ID, city, state, competitor, document title, service-type selector.
- **Operational baseline**: annual ridership, vehicle hours, call volume, current OTP %.
- **Cost & OTP parameters**: cost per vehicle hour, cost per call, OTP window (min), penalize-early-arrivals checkbox.
- **Live scenario tiles**: 3 cards showing Year-1, long-run, and 5-year cumulative for each scenario, updating in real time.
- **Per-lever bar chart** (Chart.js): Year-1 contribution by lever × scenario.
- **Per-lever knob rows**: levers × 3 scenarios. Knobs cover productivity-improvement %, app adoption, AI eligibility, AI resolution rate, fleet reduction %, TNC cost per trip, commingling efficiency.
- **Preset pills**: one-click reset / aggressive midpoint / conservative midpoint.
- **Severity banner + extras section**: populated live from the encore-engine MCP tools (`classify_severity`, `list_extras_prompts`); the Generate-PDF button is gated while critical fields are missing.
- **Generated YAML output**: copy-paste ready for `~/.encore/prospects/<slug>.yaml`.
- **Sticky action bar**: current Midpoint figures and a `Generate Branded PDF` button.

## The flow

### 1. Resolve the prospect and pre-fill

If the user has an existing profile, load it first:

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
import profile

prof = profile.resolve_profile(prospect_query) or {}
```

The artifact HTML contains a pre-fill injection block near the top of the body:

```html
<script id="profile-data" type="application/json">{}</script>
```

**Before creating the artifact**, copy `skills/tune-assumptions/assets/customize_assumptions.html` into your scratch space and replace the `{}` body of that script tag with the profile serialized as JSON (the `agency`, `operational`, `strategic`, and `assumptions` blocks, including `assumptions.lever_overrides`). The artifact parses the block at init, fills every identity/baseline/cost input, and merges lever overrides into the scenario knobs. When the block is left as `{}` (no profile), the panel falls back to its built-in generic defaults.

### 2. Create the artifact

Call the Cowork artifact tool with the path to your edited copy — the tool takes a path to an HTML file you have written, not raw HTML and not the read-only plugin asset:

```
mcp__cowork__create_artifact(
    id="encore-customize-assumptions",
    html_path="<scratch>/customize_assumptions.html",   # the pre-filled copy
    description="Encore Customize Assumptions tuner - live multi-scenario ROI calc with generate-PDF button.",
    mcp_tools=["mcp__encore-engine__generate_roi_pdf",
               "mcp__encore-engine__classify_severity",
               "mcp__encore-engine__list_extras_prompts"],
)
```

The artifact is self-contained: all CSS and JS are inlined; only Chart.js loads from the Cowork-approved CDN with integrity hash.

### 3. User adjusts assumptions

Live, in the panel. Every change updates the scenario tiles, the per-lever chart, the generated YAML, and the sticky action bar, and re-runs the severity check (debounced).

### 4. Generate the branded PDF (or save the YAML)

When the user clicks **Generate Branded PDF**, the artifact calls the encore-engine MCP server directly from the panel:

```js
const result = await window.cowork.callMcpTool(
  "mcp__encore-engine__generate_roi_pdf",
  { profile_yaml: yamlBlob }
);
```

The server runs the severity gate, the engine across all three scenarios, and the canonical template render; the panel shows the resulting `computer://` PDF link inline. No chat round-trip is involved.

Alternatively the user can click **Copy YAML** to paste the assumptions block into a profile manually.

## What the YAML output contains

```yaml
agency:
  name: ...
  short_name: ...
  ntd_id: ...
  service_types: [...]
operational:
  annual_ridership: ...
  annual_vehicle_hours: ...
  annual_call_volume: ...
  cost_per_vehicle_hour: ...
  cost_per_call: ...
  current_otp_pct: ...
strategic:
  competitor: ...
assumptions:
  cost_per_vehicle_hour: ...
  cost_per_call: ...
  otp_window_minutes: ...
  penalize_early_arrivals: true|false
  lever_overrides:
    optimization: { improvement_percent: { conservative: 5, midpoint: 10, optimistic: 15 } }
    self_serve:   { app_adoption_long_run: { conservative: 0.30, midpoint: 0.45, optimistic: 0.60 } }
    ai_voice:     { ai_eligible_percent: { ... }, resolution_rate_long_run: { ... } }
    open_fleet:   { fleet_reduction_percent: { ... }, tnc_cost_per_trip: { ... } }
```

## Architecture notes

- The artifact's JS engine is a faithful port of `encore/lib/roi_engine.py`. Same lever formulas, same ramp factors (0.8 for optimization, 0.5 for open fleet), same applicability rules. Live calc is identical to what the Python engine would produce.
- The Generate-PDF, severity, and extras features talk to the bundled encore-engine server via `window.cowork.callMcpTool`; the PDF that comes back is the same canonical render `start-roi` produces.
- The artifact persists across sessions; the user can come back and pick up where they left off.

## Common failure modes

- **Generate-PDF button downloads a YAML file instead**: the panel is running outside Cowork (no `window.cowork` bridge), so it falls back to downloading the assumptions YAML. Render it yourself with `mcp__encore-engine__generate_roi_pdf`, or run the plugin inside Cowork.
- **YAML doesn't paste cleanly into a profile**: the artifact emits a flat assumptions block; if the existing profile has additional metadata, merge by hand.
- **Per-lever knobs out of plausible range**: the artifact accepts any value; the engine's output is correct but may be unrealistic. The user owns calibration; Spare's standard scenario presets are the floor / ceiling.

## What this skill does NOT do

- Compute the live calculation server-side — the panel's JS engine handles that. Only the final PDF render goes through the MCP server.
- Persist values to a profile YAML automatically. The user copies the generated YAML into the profile of their choice.
- Run a Spare Engine simulation. For sim-driven OTP / BPVH figures, use showtime's `roi-from-simulation` skill and `se-analysis-report`.

## Attribution

The Customize Assumptions surface mirrors DS-tool's interactive panel. The bundled report template that powers the Generate-PDF flow was originally authored by **Chris Adams** (chris.adams@spare.com); the Spare-brand polish (Poppins typography, purple palette, full-bleed cover) was added later.
