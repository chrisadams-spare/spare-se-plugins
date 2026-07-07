---
name: fill-rfp-matrix
description: Fill an RFP compliance matrix with Spare-voiced responses, sourced row-by-row from the "Spare General" Google Drive folder (past RFP responses, EAM submissions) and the Spare documentation MCP. Use when the user asks to "fill the RFP matrix," "respond to the compliance matrix," "draft RFP responses," "answer the requirements matrix," "fill out the spec sheet," or references an incoming `.xlsx` or `.csv` compliance matrix from a transit agency RFP. Also trigger when the user uploads a matrix file and asks for help answering it.
---

# Fill RFP Matrix

Draft Spare's responses to a transit-agency RFP compliance matrix. Every verdict and every comment is sourced from live evidence in the `Spare General` Google Drive folder (past RFP responses, EAM submissions) and the Spare documentation MCP. The deliverable is the agency's matrix file, filled in the agency's own schema, with internal columns added for the SE to review before stripping and submitting.

## Status updates

Fills take minutes to tens of minutes; a silent run leaves the user guessing whether something crashed. Post a brief plain-prose progress note at each numbered step boundary, and during long phases report counts periodically (every ~5 files during a corpus walk, every ~25 rows during drafting). Name the current phase (Pre-flight, Drive diff, Parsing, Drafting, Review, Saving), give concrete numbers, and add an estimated time remaining once you have signal. Prefix completed milestones with `✓`. Notable per-row events (an `I` verdict from no precedent, a triggered docs lookup) get a one-line note, summarized at section boundaries rather than flooding. No emojis unless the user has used them first; about one substantive line per 30-60 seconds of work is right.

## Ground truth: what Spare ships

Spare ships a broad product catalog, including a full Enterprise Asset Management (EAM) product. The canonical catalog and Drive precedent pointers live in `references/scope-of-spare.md`; read it before drafting an EAM or unfamiliar-category matrix. If you are tempted to conclude a requirement or category is outside Spare's scope, read Rule 0 in `references/methodology-rules.md` first and check the precedents in Drive.

## Rule 0: Invoking Checkmate means the bid decision is already made

When the user invokes this skill on a matrix, the go/no-go decision has already been made by the SE and their leadership. Your job is to source the best answers from past responses and docs, not to decide whether to bid. Never output "not a Spare deal" language, no-bid recommendations, fit-check summaries, scope-concern warnings, or option menus about whether to proceed; see Rule 0 in `references/methodology-rules.md` for the full list.

If after executing the mandatory search sequence (below) you genuinely cannot find evidence one way or the other for a specific row, the verdict is `I` (Need More Info) in the agency's vocabulary, with reasoning that names the sources searched and what was found. Not a no-bid recommendation.

## Mandatory first action: prepare the precedent corpus

Before opening the matrix, before detecting schema, before anything else. The corpus is cached on disk in the plugin workspace and refreshed incrementally from Drive. Only files that actually changed since the last fill are re-parsed; unchanged Drive = fast path.

Tip: the corpus walk can also run as a scheduled task (e.g. nightly) so the cache is warm and a cold start never delays a fill right before a deadline.

### Spare General is a Google Shared Drive

`Spare General` is a Shared Drive (Team Drive), not a My Drive folder. Its root ID starts with `0A`. Every Drive connector call that searches or lists content inside it MUST pass Shared Drive flags or Google returns zero results silently.

```
Shared Drive name: Spare General
Shared Drive root ID: 0AIjutkwbzFjJUk9PVA
```

When calling any Drive connector search or list tool, pass:

- `supportsAllDrives: true`
- `includeItemsFromAllDrives: true`
- `corpora: "drive"` with `driveId: 0AIjutkwbzFjJUk9PVA` (or `"allDrives"` as broader fallback)

If the root ID ever changes, update this file.

### Cache locations (persistent, per-user)

The corpus and its manifest live inside the plugin workspace folder, which is mapped to the user's real disk and persists across sessions:

- `$CLAUDE_PLUGIN_ROOT/data/cache/precedents.jsonl`, the indexed corpus
- `$CLAUDE_PLUGIN_ROOT/data/cache/state.json`, the manifest: `{"parser_version": "<version>", "last_walk_at": "<ISO>", "files": {<file_id>: <modifiedTime>, ...}}`

Both are gitignored. Each SE has their own copy; nothing is shared via Drive.

### Steps

Execute in order. Walk Drive only via the Cowork Drive connector.

#### 1. Pre-flight connector check

Verify the required connectors are available before doing anything Drive-shaped:

- **Google Drive connector** (required). Call a lightweight Drive tool (e.g., `list_recent_files` with a small pageSize, or `get_file_metadata` on the Shared Drive root) to confirm it responds. If it doesn't, stop and tell the user Checkmate needs the Google Drive connector to walk Spare General, and to install or reconnect it in Cowork Settings → Connectors before trying again.
- **Spare documentation MCP** (recommended). If unavailable, warn the user but continue; per-row docs corroboration degrades to precedent-only sourcing.

#### 2. Install openpyxl in the sandbox

Check first if it's importable; skip the install (and any mention of it) if so, to avoid noise.

```bash
python3 -c "import openpyxl" 2>/dev/null || {
  echo "installing openpyxl..."
  pip install openpyxl --break-system-packages 2>&1 | tail -1
}
```

#### 3. Decide cache status: warm, pre-seeded, or cold

```bash
CACHE="$CLAUDE_PLUGIN_ROOT/data/cache"
mkdir -p "$CACHE"
```

Get the current parser version from the script itself (the script is the source of truth; never hardcode it in prose or messages):

```bash
python3 "$CLAUDE_PLUGIN_ROOT/skills/fill-rfp-matrix/scripts/parse_matrix.py" --version
```

Four branches:

- **Warm start** — `$CACHE/precedents.jsonl` parses, `$CACHE/state.json` is valid JSON, AND `state.json.parser_version` matches the parser's reported version. This is the normal case after the first fill. Proceed to Step 4 (Drive diff).

- **Stale-parser cold start** — `$CACHE/precedents.jsonl` exists but `state.json.parser_version` is older than the parser's reported version, or absent. The corpus was built with a superseded `parse_matrix.py` and may include rows that the current parser would have filtered (internal columns, scratch-note content, etc.). Tell the user the corpus is being rebuilt to apply new filters (expect 15-25 minutes), force a cold start, and skip to Step 5 (full walk).

- **Pre-seeded warm start** — `$CACHE/precedents.jsonl` parses with more than the 10-row sample, but `$CACHE/state.json` is missing or malformed. The corpus was hand-placed (e.g. seeded after a prior session's walk, or restored from backup). Run Step 4's **resolve-the-root** and **list-Drive-metadata** sub-steps only (no downloads, no parsing), write `state.json` from the listed files as though this were an up-to-date walk (Step 6), skip Steps 5 entirely, trust the existing JSONL as-is, and proceed to Step 7.

- **Cold start** — `$CACHE/precedents.jsonl` is missing, empty, or fails to parse. Tell the user the first walk takes 15-25 minutes and that every fill after this will be seconds unless Drive content changes. Skip Step 4 and go straight to Step 5 (full walk).

#### 4. Diff Drive against the cache (fast path)

**Resolve the Shared Drive root:**

- **Primary (by hardcoded ID):** call `get_file_metadata` on `fileId = "0AIjutkwbzFjJUk9PVA"` with `supportsAllDrives: true`. Record as `$DRIVE_ROOT_ID`.
- **Backup (by name):** if the hardcoded ID fails, search by name: `q: "name = 'Spare General' and mimeType = 'application/vnd.google-apps.folder' and trashed = false"` with `corpora: "allDrives"`, `supportsAllDrives: true`, `includeItemsFromAllDrives: true`.
- **If both fail:** stop. Report what was tried. Do not draft from the bundled sample.

**List metadata only** (no downloads) for every `.xlsx`, `.csv`, or Google Sheet under `$DRIVE_ROOT_ID` modified in the past 18 months. On every list call pass `supportsAllDrives: true`, `includeItemsFromAllDrives: true`, `corpora: "drive"`, `driveId: $DRIVE_ROOT_ID`. Return just the `{id, name, mimeType, modifiedTime, webViewLink}` tuples.

**Compare against `state.json`:**

- `added` = Drive file IDs not in `state.json`
- `changed` = Drive file IDs whose `modifiedTime` in Drive is newer than in `state.json`
- `removed` = file IDs in `state.json` not seen in Drive

**Branch:**

- If `added`, `changed`, and `removed` are all empty: nothing to do. Use the cached corpus and skip to Step 7 (corpus_stats confirmation).
- Otherwise: report the deltas concretely to the user, then continue to Step 5 with a **targeted rebuild** over just `added ∪ changed`. Rows whose `source_id` is in `changed ∪ removed` are removed during the merge in Step 5; the rest are kept.

#### 5. Download and parse the target files

Prepare a session scratch dir:

```bash
SCRATCH="$(pwd)/checkmate-rebuild"
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH/downloads"
```

If this is a **cold start**, the target set is every xlsx/csv/Sheet under `$DRIVE_ROOT_ID` modified in the past 18 months (walk it now with BFS, Shared Drive flags as in Step 4). If this is a **targeted rebuild**, the target set is just `added ∪ changed`; also write the rebuild set (`added ∪ changed ∪ removed`, whitespace-separated Drive file IDs) to `$SCRATCH/rebuild_ids.txt`.

For each target file:

1. Download via `download_file_content` (or equivalent) with `supportsAllDrives: true`. Save to `$SCRATCH/downloads/<file_id>.<ext>`. For Google Sheets, export as xlsx.
2. Invoke the parser:

   ```bash
   python3 "$CLAUDE_PLUGIN_ROOT/skills/fill-rfp-matrix/scripts/parse_matrix.py" \
       --input "$SCRATCH/downloads/<file_id>.<ext>" \
       --source-file "<original filename from Drive>" \
       --source-id "<drive file id>" \
       --url "<drive webViewLink if available>" \
       --output "$SCRATCH/new_rows.jsonl"
   ```

3. Exit code 0 means rows were written. Exit code 2 means unrecognized matrix (skip). Exit code 3 means parse error (log filename, continue).

**Merge into the cache** with the bundled merge script (on a cold start, omit `--rebuild-ids` or leave the file absent; nothing is removed):

```bash
python3 "$CLAUDE_PLUGIN_ROOT/skills/fill-rfp-matrix/scripts/merge_cache.py" \
    --cache "$CACHE/precedents.jsonl" \
    --new-rows "$SCRATCH/new_rows.jsonl" \
    --rebuild-ids "$SCRATCH/rebuild_ids.txt"
```

#### 6. Rewrite state.json

Write the Drive file listing from Step 4 (or the full-walk listing on a cold start) to `$SCRATCH/drive_files.json` as a JSON array of `{"id": ..., "modifiedTime": ...}` objects, then:

```bash
python3 "$CLAUDE_PLUGIN_ROOT/skills/fill-rfp-matrix/scripts/write_state.py" \
    --state "$CACHE/state.json" \
    --files-json "$SCRATCH/drive_files.json"
```

The script stamps `parser_version` from `parse_matrix.PARSER_VERSION` automatically. If `parse_matrix.py` gets new filtering logic (new internal column patterns, new content markers, new schema heuristics), bump `PARSER_VERSION` in `parse_matrix.py`; every SE's cache then rebuilds cleanly on the next fill.

#### 7. Confirm the corpus is loaded

Call the `corpus_stats` tool on the `checkmate-precedents` MCP server. The MCP server hot-reloads on mtime change.

If `corpus_stats` returns only the 10-row bundled sample (unique_source_files == 1 AND the sole file name contains "[SAMPLE]"), the cache path wasn't populated. Stop and tell the user. Do not draft from the sample.

Post the grounding note from `corpus_stats` to the user as a single readable line (row count, source files, agencies, year range). Only after `corpus_stats` confirms a real, populated corpus do you begin drafting rows.

## Before drafting any row

### 1. Load deal context

Check the session working directory for a `<agency>-deal-context.md` file produced by the companion `extract-deal-context` skill. If present, load it. If not, run `extract-deal-context` first on the agency's RFP PDF.

### 2. Detect the matrix schema

Identify the requirement column, the verdict column, the comment column, and the agency's verdict vocabulary. Read verdict vocabulary from the file (hidden sheets, header-row blocks, or data-validation dropdowns), never assume. See `references/schema-detection.md`.

### 3. Pre-flight scan for stray values

Scan the verdict and comment columns across the full requirement range for pre-existing agency annotations (numeric scores, draft notes, previous-vendor placeholders). Clear them on every row you will fill and on every row you leave unfilled.

### 4. Isolate template formatting

Every cell you write must explicitly set `Font(bold=False, name="Calibri", size=11)` and `Alignment(wrap_text=True, vertical="top")` on comment cells.

**Clear explicit row heights on every row you fill.** Agency templates sometimes set a fixed row height, which causes wrapped text to clip even with `wrap_text=True`. In openpyxl, setting `ws.row_dimensions[r].height = None` removes the height attribute so Excel auto-fits the row on open:

```python
from openpyxl.worksheet.dimensions import RowDimension
# After writing verdict + comment + internal columns on row r:
ws.row_dimensions[r].height = None
# Defensive: if openpyxl's None-assignment gets normalized back, drop the attribute:
if r in ws.row_dimensions and ws.row_dimensions[r].ht is not None:
    ws.row_dimensions[r].ht = None
    ws.row_dimensions[r].customHeight = False
```

Only clear heights on rows you actually fill; do not touch section-header rows or pre-existing unfilled rows.

### 5. Add the internal review columns

Two columns past the last agency-defined column:

- `Internal Confidence (strip before submit)`, `High` / `Medium` / `Low`, color-coded green/yellow/red
- `Internal Reasoning / Sources (strip before submit)`, structured text with the source tag and identifier

Yellow-highlighted bold headers.

#### Internal Reasoning format

Every row's reasoning column must lead with an explicit **source tag in square brackets**, followed by a concrete identifier. This lets the SE see at a glance where the answer came from without parsing prose. One source category per line; multiple lines if multiple sources were used.

| Tag | When to use | Identifier format |
|---|---|---|
| `[PRECEDENT]` | Answer drafted from a past-RFP precedent returned by `search_precedents` | `<source_file> row <source_row> (<agency> <year>), similarity <score>` |
| `[DOCS]` | Answer corroborated or sourced from Spare documentation (Mintlify) | Full URL of the docs page, ideally with section anchor |
| `[NOTION]` | Answer sourced from a Notion page (internal docs, tribal knowledge) | Page title + URL |
| `[GLEAN]` | Answer sourced via Glean search (often Klue battlecards or cross-source results) | Snippet title + Glean result URL |
| `[KLUE]` | Answer specifically sourced from a Klue battlecard (when accessed directly, not via Glean) | Battlecard title + URL |
| `[DEAL-CONTEXT]` | Specific agency fact pulled from `<agency>-deal-context.md` | Section name of the deal-context artifact |

Example reasoning entries:

```
[PRECEDENT] Laramie RFP - Spare EAM Response Matrix.csv row Sheet1 row 5 (Laramie 2026), similarity 0.78
```

```
[PRECEDENT] Calgary_spareonly.csv row 70 (Calgary 2025), similarity 0.42
[DOCS] https://docs.spare.com/internal-changelog/2026-03-asset-types-update
```

```
[DOCS] https://docs.spare.com/sales-enablement/spare-eam-overview#open-api
[DEAL-CONTEXT] Adjacent systems section (MTD's Dynamics 365)
```

#### Hard rule: no source means no answer

**If you cannot cite at least one concrete source tag with a valid identifier, the row must have:**

- Verdict `I` (Need More Info) in the agency's vocabulary
- Comment column either **blank** OR a brief one-line stub like *"Insufficient sourced evidence; SE review needed."*
- Internal Reasoning column: `[NO-SOURCE]` followed by a one-line note of what was searched, e.g. `[NO-SOURCE] search_precedents returned 0 matches above threshold; docs MCP keywords returned no relevant pages; Glean returned 0 hits.`
- Internal Confidence: `Low` (red)

**Never** draft a `Y` / `N` / `P` / `Comply` / `Partial` verdict with a real answer and "no precedent match" in the reasoning. That pattern means the answer came from implicit knowledge, which violates Rule 2 and is not allowed. The honest move is `I` + blank/stub + `[NO-SOURCE]`.

## Drafting each row

### Mandatory search sequence per row

1. **Call `search_precedents`** (the `checkmate-precedents` MCP server bundled with this plugin) with the row's full `requirement_text`. Per Rule 21, this per-row search is a tool call, not a prose step. The server performs a TF-IDF search over every past Spare RFP answered in the `Spare General` Drive folder and returns the top 3 matches with similarity scores, verdicts, and comment text. The call looks like:

   ```
   search_precedents(requirement_text="<full text from the matrix row>", top_k=3)
   ```

   The result contains a `matches` array. If it is empty, the server returns a `verdict_hint: "I"` and the row's verdict must be `I` (Need More Info) in the agency's equivalent vocabulary, with reasoning naming what was searched. Do not draft a `Y` or `N` verdict when the precedent search returned nothing.

   Every row's Internal Reasoning column must cite at least one of the `source_file` + `source_row` identifiers returned by this call. If you cite a precedent that did not appear in the returned matches, `review-rfp-draft` will flag the row as a blocker.

2. **Spare documentation MCP corroboration (triggered per row, per Rule 25).** Required when ANY of these is true for the row:
   - The top `search_precedents` match has `similarity < 0.5` (weak match; precedents alone probably don't answer the row cleanly)
   - All matching precedents are from more than 12 months ago (staleness risk as product evolves)
   - The requirement falls into a product-change-sensitive category. Scan the requirement text (case-insensitive) for these keyword groups:
     - **Integration / API:** `integration`, `interoperability`, `API`, `interface`, `exchange`, `feed`, `SSO`, `webhook`, `connector`, `import`, `export`
     - **Security / compliance:** `security`, `compliance`, `audit`, `SOC`, `HIPAA`, `PCI`, `FIPS`, `PII`, `encryption`, `access control`, `penetration`
     - **Eligibility / ADA:** `eligibility`, `ADA`, `paratransit` (when in an eligibility / applications / assessment context)
     - **Roadmap / future-state:** `roadmap`, `future`, `planned`, `upcoming`, `next release`, `coming soon`
   
   When triggered: call `search_spare_documentation` with keywords from the row and read relevant `/sales-enablement/*.mdx`, `/customer-enablement/*.mdx`, `/internal-changelog/*.mdx` pages. Use the returned content to confirm or revise the precedent-based answer. Cite any doc URL used in the Internal Reasoning column alongside the precedent citation.
   
   When NOT triggered (precedent is strong, recent, and the requirement is in a category with low drift risk): proceed from the precedent alone. The precedent is the source of truth.

3. **Notion and Glean (triggered per row, per Rule 25).** Required when ANY of these is true:
   - `search_precedents` returned no matches above threshold (the row would otherwise be `I`)
   - The row names a specific competitor or requests competitive positioning (Klue battlecards via Glean)
   - The row asks about internal roadmap, product strategy, or launch timing
   
   When triggered: search via the Glean and Notion connectors. Cite any Klue battlecard or Notion page URL in the Internal Reasoning column.

4. **Verdict is `I` only when** `search_precedents` returned no matches AND (if triggered) the docs MCP and Glean are silent on the specific capability. Never `N` from silence. Never "not a Spare deal" at the row level.

### `corpus_stats` is already your grounding note

The `corpus_stats` call at the end of the in-session rebuild doubles as your grounding note for the user: row count, source files, agencies, year range. If the corpus is empty or the server reports an error, stop and tell the user. Do not continue on the bundled sample corpus.

### Every row cites at least one source

Internal Reasoning must name a specific citation returned by `search_precedents` for that row: the `citation` field of a match, which looks like `"Laramie RFP - Spare EAM Response Matrix (Updated) row Sheet1 row 5 (Laramie 2026)"`. Include the `similarity` score so the reviewer can judge match quality. Optionally add a doc URL from the Spare documentation MCP if one was used.

A reasoning note that does not include a citation returned by `search_precedents` is a bug, caught automatically by `review-rfp-draft`.

### Voice

Drafts must read like Spare wrote them, not like a generic enterprise-software vendor. **Read `references/voice-templates.md` before drafting**; it is the single source for the five tone principles, the before/after examples, the opener-variety patterns, and the full banned-phrase list. The `enforce-spare-voice` skill rewrites violations as a post-draft pass, but aim to produce Spare voice on the first try rather than leaning on that backstop.

Workflow rules that apply while drafting:

- **Spare must be a prominent named entity within the first 5-7 words of the opening clause, but not necessarily the first word (Rule 8).** Rotate the opener patterns from `voice-templates.md` across consecutive rows: in any 5 consecutive rows of the same section, use at least 2 different patterns. Three rows in a row starting with the same two words reads as a stamped template.
- **No em dashes** (`U+2014`).
- **No quoted-requirement preamble + colon-intro** (Rule 28): never write *"Spare [verb] '<requirement>' in Spare EAM: [answer]"*. Just write the answer.
- **No third-party integration names** not in the deal-context artifact (Rule 24). "The agency's ERP" unless deal context names it.
- **Weave in deal context** from the deal-context artifact where it adds signal.

If in doubt, write the draft, then re-read it and ask: *"Does this sound like Spare or any vendor?"* If it could come from any vendor, rewrite.

### Answer registers

- **Capability-first** for short factual requirements.
- **Context-first** for multi-dimensional requirements.

Both lead with Spare prominently in the opening clause per Rule 8.

### Reusable templates

Structural only, see `references/voice-templates.md`. Specific products/numbers inside the templates come from cited sources.

### Verdict selection

- Use the agency's exact vocabulary.
- Verdict comes from sourced evidence. `Y` from a past RFP precedent match. `Y-ND` / `P` / agency equivalent when sourced as partial. `I` when all sources are silent. Never `N` from silence.
- Never output bid/scope judgments at any granularity.

### Confidence scoring

- **High (green)**, direct match in `Spare General` past RFP from the last 12 months, corroborated by current docs
- **Medium (yellow)**, older or single-source match, or wording needs SME verification
- **Low (red)**, constructed from adjacent evidence; flag for SME

## Output checklist

- [ ] Grounding note at the start identifies which `Spare General` precedent files were loaded
- [ ] No output language implying bid/fit/scope concerns (Rule 0)
- [ ] Every filled row cites at least one source in Internal Reasoning
- [ ] Every filled comment names Spare within the first 5-7 words, with opener patterns rotated (Rule 8)
- [ ] Zero em dashes
- [ ] `Font(bold=False)` set explicitly on every written cell
- [ ] Row heights cleared on every filled row so wrapped text auto-fits on open
- [ ] Pre-existing stray values cleared
- [ ] Internal Confidence and Reasoning columns present, color-coded, labeled `(strip before submit)`
- [ ] Section-header rows untouched
- [ ] Agency's verdict vocabulary used exactly
- [ ] Deal context woven in where it adds signal

## Finishing a fill

**The fill is not complete until `enforce-spare-voice` AND `review-rfp-draft` have both run on the output file, in that order, and review has returned a clean triage report.** This is part of the drafting workflow (Rule 20), not a separate optional step.

Invoke `enforce-spare-voice` first on the filled file. That skill scans every comment against Spare tone rules (active verbs, short sentences, no hedge filler, no vendor-register phrases, no quoted-requirement splicing) and rewrites violations in Spare voice. It handles the quality-of-tone layer that the drafting loop can still get wrong despite the inline voice guidance. Relay the voice-enforcement summary to the user when it completes: row counts scanned and rewritten, plus top 3 rewrites.

Then invoke `review-rfp-draft` on the voice-enforced file. This handles structural, citation, and blocker checks (repetition, requirement-splicing, third-party-name leakage, unsourced claims, etc.). Read the triage report and give the user a compact summary of results (blocker / SME-review / style-flag counts).

If there are blockers (especially repetition blockers from Rule 19, rows whose comments share >55% of text with a previous row, or Rule 23/26/27 blockers from requirement-splicing, scratch-note leakage, or broken openers), tell the user the specific fix plan, then rewrite the offending rows and re-run review until the report is clean.

Only then hand the file back to the user, with the file location and what the SE should do next: the Internal Confidence and Internal Reasoning / Sources columns are labeled "strip before submit" and must be removed before sending to the agency.

Do not tell the user "here is your filled matrix, please review" without having run the review skill yourself.

## Reference files

- `references/methodology-rules.md`, the complete rule list (Rule 0 forbids bid/scope judgments; Rule 1 requires the Spare General search anchor)
- `references/voice-templates.md`, Spare voice: tone principles, opener patterns, banned phrases, structural answer patterns
- `references/known-gaps.md`, how to disclose sourced gaps
- `references/scope-of-spare.md`, canonical product catalog and Drive precedent pointers
- `references/competitive-positioning.md`, how to frame against named competitors
- `references/schema-detection.md`, matrix schema detection and observed agency layouts
