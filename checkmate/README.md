# Checkmate

Fill and review RFP compliance matrices for Spare's Solutions Engineering team. Replaces Responsive with a workflow tuned to Spare's voice, backed by deterministic per-row precedent lookup built fresh from Spare's full past-RFP corpus at the start of every fill session.

## What's inside

- **`extract-deal-context`**, runs once at the start of a new RFP workflow. Reads the agency's RFP PDF and produces a structured `<agency>-deal-context.md` artifact (agency identity, fleet snapshot, adjacent systems, timeline, scope restrictions, competitive signals, regulatory framework notes) that subsequent drafting sessions reference. Facts only; no fit assessments or no-bid recommendations.
- **`fill-rfp-matrix`**, core skill. First action is an in-session corpus refresh (incremental walk of `Spare General` via the Drive connector, only re-parsing changed files). Then for every row: calls the bundled `search_precedents` tool to retrieve matching past-RFP precedents, drafts the Spare-voiced comment grounded in those precedents, and tags the Internal Reasoning column with the source category (`[PRECEDENT]`, `[DOCS]`, `[NOTION]`, `[GLEAN]`, `[KLUE]`, `[DEAL-CONTEXT]`, or `[NO-SOURCE]`). Verdict is `I` (Need More Info) and comment is blank when no source exists. Triggered docs/Glean corroboration on rows with weak/stale precedent or product-change-sensitive keywords (integration, security, eligibility, roadmap).
- **`enforce-spare-voice`**, automatic post-drafting pass. Rewrites every comment that reads as generic enterprise-vendor boilerplate into actual Spare voice (active verbs, short sentences, no hedge filler, no vendor-register phrases, varied openers). Preserves verdicts and citations. Also runnable standalone on any filled matrix: *"Rewrite this matrix in Spare voice."*
- **`review-rfp-draft`**, companion QA skill. Validates that every cited precedent actually came from `search_precedents` for that row's requirement, catches cross-row comment repetition (>55% text similarity), flags vendor-register phrases as blockers, catches quoted-requirement splices, flags monotonous openers, flags third-party system names not in the deal-context artifact, and flags legal/over-disclosure risks.
- **`mcp-servers/precedent-search/`**, a pure-stdlib Python MCP server bundled with the plugin. Loads the local session corpus and exposes `search_precedents` and `corpus_stats` tools. TF-IDF + cosine similarity, zero third-party dependencies, hot-reloads on mtime change.

## Install and set up

1. Install the plugin via the Spare SE Plugins marketplace in Cowork.
2. Confirm the Google Drive connector is installed and authenticated in Cowork (Settings, Connectors). No additional auth or Google Cloud setup required.

That's it. No separate corpus-building step, no shared file to manage, no weekly schedule to configure. The first time you fill a matrix, Checkmate walks Spare General (15-25 minutes) and caches the result locally at `checkmate/data/cache/precedents.jsonl` inside the plugin workspace folder on your Mac. Every subsequent fill does a quick metadata-only diff against Drive (seconds) and re-parses only files that actually changed.

The cache is per-user, never shared, and gitignored. Each SE's first fill pays the one-time cost; after that, fills start in seconds unless Spare General content changes. The fill skill also supports running the corpus walk as a scheduled task so the cache is warm before a deadline fill.

The plugin ships with a 10-row sample `precedents.jsonl` for smoke-testing the install; real fills never use it.

## How to use

- **Start a new RFP**: drop the agency's RFP PDF into Cowork and ask *"Extract the deal context from this RFP."*
- **Fill the matrix**: drop the compliance matrix file in and ask *"Fill this RFP matrix."* The flow runs draft → automatic Spare-voice enforcement → review.
- **Address blockers**: if review surfaces issues, fix them and re-run review.
- **After submission**: drop the submitted matrix into `Spare General`. The next SE's fill picks it up automatically via change detection.

Standalone uses:

- *"Rewrite this matrix in Spare voice"* — invokes `enforce-spare-voice` on any existing matrix.
- *"Review my RFP draft before I submit"* — invokes `review-rfp-draft` standalone.

## How the deterministic lookup works

1. At the start of every fill, `fill-rfp-matrix` does a metadata-only Drive list of `Spare General` (Shared Drive root ID `0AIjutkwbzFjJUk9PVA`), diffs against the local manifest, and re-parses only files that have been added or changed. By default it filters to files modified in the past 18 months.
2. Every discovered `.xlsx`, `.csv`, or Google Sheet is downloaded and parsed by a bundled Python script. The parser excludes internal columns (`Internal Confidence`, `Internal Reasoning / Sources (strip before submit)`, etc.) and rows with obvious scratch-note content (`TBD`, `might not want`, etc.).
3. Every answered row is extracted as a `(requirement, verdict, comment)` tuple with source metadata.
4. The extracted rows merge into the per-user cache at `$CLAUDE_PLUGIN_ROOT/data/cache/precedents.jsonl` (installs from older releases may still serve a corpus from the legacy `~/.cache/checkmate/` path).
5. The `checkmate-precedents` MCP server hot-reloads the corpus into memory and indexes it with TF-IDF vectors.
6. For each matrix row, `fill-rfp-matrix` calls `search_precedents(requirement_text=<row>)`. The tool returns the top-3 nearest matches with similarity scores, verdicts, comment text, and citations.
7. The drafted comment derives from one of the returned matches. No match above threshold (default 0.3) means the verdict is `I` and the comment is blank.
8. When precedent coverage is weak (similarity < 0.5), stale (> 12 months), or in a product-change-sensitive category (integration, security, eligibility, roadmap), the fill skill also consults Spare docs (Mintlify) and Glean (for Klue battlecards and competitive intel), citing those sources alongside the precedent.
9. `enforce-spare-voice` runs next: rewrites every comment in Spare voice (active verbs, short sentences, no hedge filler, no vendor-register phrases, varied openers).
10. `review-rfp-draft` runs last: re-runs the precedent search on each filled row, verifies citations, catches repetition, flags blockers, and produces a triage report.

Rule 2 (source every row live) is enforced in code rather than in prose.

## Why local cache + change detection instead of a shared corpus?

Spare General content can change during the day. Checkmate detects changes via a metadata-only Drive list at the start of every fill, re-parses only the files that actually changed, and keeps the rest of the cache as-is. That gives you "always fresh" without paying the cost of a full rebuild on every session. It also eliminates an entire category of plumbing (shared folder permissions, Drive publish step, scheduled refresh jobs) that earlier architectures struggled with. Each SE's cache is their own, per-user, gitignored, and never shared.

## Connectors this plugin expects you to have installed

- **Google Drive**, required. Used to walk `Spare General` at the start of every fill.
- **Spare documentation MCP**, recommended. Current product-state confirmation triggered by Rule 25 (weak/stale precedents or product-change-sensitive keywords).
- **Notion**, optional. Roadmap and internal context.
- **Glean**, optional. Klue battlecards and tribal knowledge.

## Design principles

The full methodology lives in `skills/fill-rfp-matrix/references/methodology-rules.md`. Short version:

- Invoking Checkmate means the bid decision is already made. No no-bid recommendations or fit-check summaries.
- Every fill starts with a change-detection pass against `Spare General`. No stale caches.
- Every row's first action is a `search_precedents` tool call.
- Every row's Internal Reasoning column leads with a source tag (`[PRECEDENT]`, `[DOCS]`, `[NOTION]`, `[GLEAN]`, `[KLUE]`, `[DEAL-CONTEXT]`, or `[NO-SOURCE]`).
- No source = verdict `I` + blank/stub comment + Low confidence. No drafting answers from implicit knowledge.
- Every customer-facing comment leads with Spare prominently in the opening clause; rotate opener patterns so the matrix doesn't read as a stamped template.
- No copy-paste across rows; the review skill flags >55% similar comments.
- No quoted-requirement preamble + colon-intro construction.
- No third-party system names not in the deal-context artifact (every integration category: ERP, fare, telematics, scheduling, CRM, etc.).
- Spare voice (active verbs, short sentences, no hedge filler, no vendor-register phrases) enforced by `enforce-spare-voice` as a dedicated post-drafting pass.
- Honest about gaps only when the gap is sourced. Never from speculation.
- No em dashes.

## Known gaps disclosed consistently

See `skills/fill-rfp-matrix/references/known-gaps.md`. This file documents the disclosure patterns, not specific cached gap claims. Specific gaps come from the live per-session corpus.

## Competitive positioning

See `skills/fill-rfp-matrix/references/competitive-positioning.md`.

## Contributing

See `CONTRIBUTING.md` for the post-RFP feedback ritual.
