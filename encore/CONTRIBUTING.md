# Contributing to Encore

Encore gets better every time an SE uses it on a real prospect. The value compounds only if the team feeds learnings back into the plugin. This doc explains how.

## The post-deal ritual

After every ROI you produced with encore, three things happen:

### 1. Drop the final PDF in the deal's Drive folder

The branded PDF should land wherever your deal-tracking convention puts it (Spare General > deals > `<agency>`, or your team's equivalent). The next SE working a similar agency can search for it and learn from how the levers were tuned.

### 2. Update the prospect profile if the agency told you their real numbers

If the prospect confirmed numbers that differ from what NTD reported (or what you estimated), update `~/.encore/prospects/<slug>.yaml` with the corrected values. The next time anyone runs encore for that agency, they start with your validated baseline instead of NTD's. Profiles are per-user, but if a prospect becomes a customer, copy the final profile into Spare's deal record.

### 3. Update reference files (10 minutes)

1. **`lib/scenarios.py`**, if a deployment delivered numbers that systematically beat (or fell short of) one scenario's lever assumptions. The Conservative / Midpoint / Optimistic presets only stay calibrated if the team feeds back actual results.
2. **`lib/roi_engine.py`**, if a lever's formula needs a correction (new ramp factor, new cost structure, mode-specific behavior). Validate against the DS-tool reference responses in `tests/` before merging; the engine matches DS to the cent and that property must not regress.
3. **`lib/data/ntd_agencies.csv`**, if a Canadian / non-NTD-reporting agency you worked with isn't in the bundled fallback. The live FTA fetch covers US agencies; the bundled snapshot is the only path for everyone else. Note the snapshot's data year when refreshing rows.
4. **`skills/se-analysis-report/assets/report-template/report_template.py`**, if the prospect-facing review surfaced a layout issue (a section that confuses readers, a metric that's missing). The HART report is the canonical structural reference; keep the renderer aligned.
5. **`skills/start-roi/references/intake.md`**, if the intake flow surfaced a question worth asking by default (e.g., new strategic priority that comes up in every paratransit deal).

## How to contribute

This plugin is checked into [oskardunklee-spare/spare-se-plugins](https://github.com/oskardunklee-spare/spare-se-plugins). To propose changes:

1. Branch off `main`
2. Make the update in the relevant skill, library file, or reference data
3. Run the golden-master tests: `python3 tests/golden_master.py` should render all archetypal profiles without errors
4. Bump the version in `.claude-plugin/plugin.json` per semver
5. Open a PR; SE team lead reviews and merges

If you're not sure whether a learning belongs in the plugin, err on the side of adding it. A scenarios file with too much detail is better than one that's missing the thing that would have made the next ROI more accurate.

## What not to add

- **Customer-identifying data without permission**. The bundled `ntd_agencies.csv` ships publicly with the plugin. Do not add internal projections, contract values, or anything a prospect or competitor would object to seeing.
- **Speculative lever assumptions**. Only adjust scenario presets when a real deployment produced numbers that justify the change. Cite the source (deal name, results dashboard link) in a code comment when you do.
- **Deal-specific narrative content in the PDF renderer**. The renderer should stay agency-agnostic. Per-deal narrative belongs in the YAML profile's `strategic` block, not in the report template.

## Keeping the plugin honest

The whole point of encore is to produce ROI projections Spare's team can defend in front of a prospect's CFO. That requires the plugin itself to be defensible. Three things matter here:

- **Every formula in `roi_engine.py` should match a DS-tool reference response or a documented Spare deployment.** Cite the source in a code comment when adjusting a constant.
- **Every scenario assumption in `scenarios.py` should be calibrated against in-production deployments.** The whole point of having three scenarios is to bracket reality; if Conservative is consistently wrong-direction-pessimistic, fix it.
- **The "matches DS to the cent" property is load-bearing.** The reference test cases (Conservative / Midpoint / Optimistic for the 500K-trips paratransit-only baseline) must continue to match exactly. Run them on every change.

## Versioning

Encore uses semver:

- **Patch** (0.5.1, 0.5.2) for scenarios calibration tweaks, NTD bundled-data refreshes, PDF layout fixes, doc updates
- **Minor** (0.6.0, 0.7.0) for new skills, new output formats (PPTX), new lever logic
- **Major** (1.0.0) when the plugin architecture changes in a backwards-incompatible way (e.g., switching profile schema, dropping DS-tool dependency entirely)

Update the version in `.claude-plugin/plugin.json` when you cut a new release.

## Owner

Encore is owned by Spare's Solutions Engineering team. Maintainer: Oskar Dunklee. Questions and proposed updates go to the SE team lead or the plugin's author.
