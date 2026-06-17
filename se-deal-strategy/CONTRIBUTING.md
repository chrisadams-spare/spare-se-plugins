# Contributing to se-deal-strategy

This skill gets sharper every time an SE runs a real deal through it. The coaching is only as good as the reference material behind it — the competitive intel, the reference deployments, the discovery frameworks, and the DSCI rubric. Those stay accurate only if the team feeds learnings back. This doc explains how.

## The post-deal feedback ritual

After a deal moves a meaningful step — a discovery call that taught you something, a competitive loss or win, a reference that landed (or didn't) — take ten minutes and update the relevant reference file:

### 1. Competitive intel — `skills/se-deal-strategy/references/competitive.md`

If you learned something new about how Trapeze, RideCo, Via (or a new entrant) showed up in a deal — a pricing move, a sim tactic, a weakness a prospect surfaced, a differentiation play that worked — add it. Cite the deal name so the next SE knows the source.

### 2. Reference deployments — `skills/se-deal-strategy/references/deployments.md`

If a reference agency (MBTA, OCTA, DART, CapMetro, PSTA, …) hit a new outcome worth citing, or a new deployment becomes a citable reference, add it with the outcome and the context in which it's most persuasive.

### 3. Discovery frameworks & DSCI — `skills/se-deal-strategy/references/frameworks.md`

If a discovery question consistently unlocked a deal (or a persona needed a question that isn't there), add it. If the DSCI rubric mis-scored a real situation — too generous, too harsh, missing a dimension — recalibrate it. The rubric only stays useful if it reflects what actually moves deals.

### 4. Product positioning — `skills/se-deal-strategy/references/product-suite.md`

If a product graduated a maturity tier, or you found a better way to sequence what to lead with vs. introduce later, update it.

## How to contribute

This plugin lives in [oskardunklee-spare/spare-se-plugins](https://github.com/oskardunklee-spare/spare-se-plugins). To propose a change:

1. Branch off `main` (`git switch -c se-deal-strategy-<short-description>`)
2. Make the update in `SKILL.md` or the relevant reference file
3. Bump the version in `.claude-plugin/plugin.json` per semver
4. Open a PR; the SE team lead reviews and merges

If you're unsure whether a learning belongs in the skill, err on the side of adding it. A reference file with one more hard-won data point is better than one missing the thing that would have made the next deal review sharper.

## What not to add

- **Customer-identifying or confidential data without permission.** This plugin ships publicly with the marketplace. Do not add contract values, internal projections, or anything a prospect or competitor would object to seeing. Reference outcomes in general terms unless the customer has approved naming.
- **Speculative competitive claims.** Only add competitive intel you observed or can source to a real deal. Cite it.
- **Deal-specific narrative in `SKILL.md`.** Keep the skill instructions general; per-deal context comes from the inputs the SE pastes in, not from hardcoded examples.

## Versioning

se-deal-strategy uses semver:

- **Patch** (0.1.1, 0.1.2) for reference-file updates, intel refreshes, doc fixes, small wording changes
- **Minor** (0.2.0, 0.3.0) for new reference files, new framework sections, meaningful changes to how the skill coaches
- **Major** (1.0.0) when the skill's structure or output contract changes in a backwards-incompatible way

Update the version in `.claude-plugin/plugin.json` when you cut a release.

## Owner

se-deal-strategy is owned by Spare's Solutions Engineering team. Questions and proposed updates go to the SE team lead.
