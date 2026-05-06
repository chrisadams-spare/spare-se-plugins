---
name: tune-assumptions
description: Open the interactive Customize Assumptions tuner — a Spare-branded Cowork artifact with sliders for cost/VH, cost/call, OTP window, penalize-early-arrivals, plus per-lever Conservative/Midpoint/Optimistic knobs (productivity, app adoption, AI eligibility, fleet reduction, TNC cost). Live multi-scenario ROI updates as the user slides; bar chart shows per-lever Year-1 contribution. Generate-PDF button triggers the full canonical 12-section ROI report. Use when the user says "tune assumptions", "customize the assumptions", "open the ROI tuner", "I want sliders for the levers", "let me change the productivity %", "show the live ROI calculator". Mirrors DS-tool's Customize Assumptions surface.
---

# Tune Assumptions

Opens an interactive Customize Assumptions panel as a Cowork artifact. The SE can adjust every cost parameter and per-lever knob with sliders/inputs and watch all three scenarios (Conservative / Midpoint / Optimistic) update live. When ready, one click triggers the full canonical 12-section ROI PDF.

Mirrors the DS-tool "Customize Assumptions" surface.

## What the artifact contains

- **Agency identity inputs**: name, short name, NTD ID, city, state, competitor, document title, service-type selector (paratransit / paratransit + fixed_route / paratransit + microtransit / all three).
- **Operational baseline**: annual ridership, vehicle hours, call volume, current OTP %.
- **Cost & OTP parameters**: cost per vehicle hour, cost per call, OTP window (min), penalize-early-arrivals checkbox.
- **Live scenario tiles**: 3 cards showing Year-1, long-run, and 5-year cumulative for each scenario, updating in real time as inputs change.
- **Per-lever bar chart** (Chart.js): Year-1 contribution by lever × scenario.
- **Per-lever knob rows**: 6 levers × 3 scenarios = 18 inputs. Knobs cover productivity-improvement %, app adoption, AI eligibility, AI resolution rate, fleet reduction %, TNC cost per trip.
- **Preset pills**: one-click reset / aggressive midpoint / conservative midpoint.
- **Generated YAML output**: copy-paste ready for `~/.encore/prospects/<slug>.yaml`.
- **Sticky action bar** at the bottom: shows current Midpoint figures and a `Generate Branded PDF` button that asks Claude to render the full canonical report.

## The flow

### 1. Resolve the prospect (optional)

If the user has an existing profile, pre-load its values:

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
import profile

prof = profile.resolve_profile(prospect_query) or {}
```

The artifact loads HART defaults if no profile is provided; otherwise the SE can edit them in-artifact.

### 2. Open the artifact

The artifact HTML lives at `encore/skills/tune-assumptions/assets/customize_assumptions.html`. Invoke `mcp__cowork__create_artifact` with that file path:

```python
plugin_root = Path("<plugin path>")
artifact_html = plugin_root / "skills/tune-assumptions/assets/customize_assumptions.html"

# Call the cowork artifact tool
mcp__cowork__create_artifact(
    id="encore-customize-assumptions",
    html_path=str(artifact_html),
    description=("Encore Customize Assumptions tuner - Spare-branded interactive panel "
                 "mirroring DS-tool's Customize Assumptions surface. Live multi-scenario "
                 "calc, generate-PDF button."),
)
```

The artifact is self-contained: all CSS and JS are inlined, only Chart.js loads from CDN (per Cowork artifact constraints). It uses `window.cowork.sendPrompt()` for the Generate-PDF button.

### 3. SE adjusts assumptions

Live, in the artifact panel. Every change updates:
- The 3 scenario tiles (Year-1 / long-run / 5-year cumulative)
- The per-lever bar chart
- The generated YAML at the bottom
- The sticky action bar

### 4. Generate the branded PDF (or save the YAML)

When the SE clicks **Generate Branded PDF**, the artifact calls `window.cowork.sendPrompt()` with a request like:

> Generate a Spare-branded paratransit ROI PDF for [Agency] using the canonical 12-section structure and Chris Adams' bundled report template. Use the following YAML profile + assumption overrides verbatim: ```yaml ... ```

Claude (in the same chat) reads the YAML, runs the engine for all three scenarios, and renders the full 12-section deliverable using `encore/skills/se-analysis-report` (the canonical `se-analysis-report` skill with Chris's template + Spare brand polish). PDF lands in the user's outputs folder.

Alternatively the SE can click **Copy YAML** to paste the assumptions block into a profile manually.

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
- Chart.js v4 is the only external dependency, loaded from the Cowork-approved CDN with integrity hash.
- The artifact persists across sessions; the same SE can come back to it and pick up where they left off.

## Common failure modes

- **Generate-PDF button does nothing**: the SE is not in Cowork (e.g., running the plugin from terminal Claude Code without artifact support). Fall back to copy-YAML + run the report manually.
- **YAML doesn't paste cleanly into a profile**: the artifact emits a flat assumptions block; if the existing profile has additional metadata, merge by hand.
- **Per-lever knobs out of plausible range**: the artifact accepts any value; the engine's output is correct but may be unrealistic. The SE owns calibration; Spare's standard scenario presets are the floor / ceiling.

## What this skill does NOT do

- Compute the calculation server-side. The artifact's JS engine handles live calc. The PDF render happens via `se-analysis-report` (Chris's canonical skill) when the SE clicks Generate.
- Persist values to a profile YAML automatically. The SE copies the generated YAML to the profile of their choice. (A future v0.11 enhancement is direct write-back via an MCP tool.)
- Run a Spare Engine simulation. For sim-driven OTP / BPVH figures, use `showtime`'s `roi-from-simulation` skill.

## Attribution

The Customize Assumptions surface mirrors DS-tool's interactive panel. The bundled report template that powers the Generate-PDF flow was originally authored by **Chris Adams** (chris.adams@spare.com); the Spare-brand polish (Poppins typography, purple palette, full-bleed cover) was added in encore v0.7.0-0.7.2.
