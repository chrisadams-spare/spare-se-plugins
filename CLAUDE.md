# CLAUDE.md — spare-se-plugins playbook

Conventions and workflows for this repo. Future Claude sessions: read this in full before adding, modifying, or releasing a plugin.

## What this repo is

A Cowork plugin marketplace owned by Spare's Solutions Engineering team. Each top-level folder is one plugin. `.claude-plugin/marketplace.json` registers them so Cowork picks them up.

Owner: Oskar Dunklee (SE). Stewardship questions go to him in `#se-team`.

## Repo layout

```
spare-se-plugins/
├── .claude-plugin/
│   └── marketplace.json          # registers every plugin in the repo
├── .gitignore
├── CLAUDE.md                     # this file
├── README.md                     # top-level marketplace docs
├── checkmate/                    # one folder per plugin (lowercase-hyphenated)
│   ├── .claude-plugin/plugin.json
│   ├── README.md
│   ├── CONTRIBUTING.md
│   ├── skills/<skill-name>/SKILL.md
│   ├── lib/                      # python libraries the skills import
│   ├── mcp-servers/              # (optional) bundled MCP servers
│   └── data/                     # (optional) bundled data files
├── showtime/
└── encore/
```

## Adding a new plugin — the full ritual

When the user says "add a plugin called X" or similar, all of these have to happen. Don't skip the Notion or marketplace.json step — those are how SEs actually discover the plugin.

### 1. Branch off main

```bash
cd <repo>
git checkout main
git pull
git checkout -b <plugin-name>-init
```

Plugin names are lowercase-hyphenated, no underscores.

### 2. Scaffold the plugin folder

Mirror the structure of `checkmate/`, `showtime/`, or `encore/`:

```
<plugin-name>/
├── .claude-plugin/plugin.json    # required, see below
├── README.md                     # required, see below
├── CONTRIBUTING.md               # required, see below
├── skills/<skill-name>/SKILL.md  # at least one
├── lib/                          # if the skills need shared Python
└── assets/                       # if the plugin ships static files
```

`.claude-plugin/plugin.json`:

```json
{
  "name": "<plugin-name>",
  "version": "0.1.0",
  "description": "One-paragraph description. Lead with the problem the plugin solves, not the implementation.",
  "author": {
    "name": "<Author Name> (SE)",
    "email": "<author>@spare.com"
  },
  "keywords": ["solutions-engineering", "spare", "<other tags>"]
}
```

ASCII-only frontmatter. No em-dashes, no folded YAML scalars (`description: >`), no `__pycache__`, no `.DS_Store`. Cowork's plugin validator rejects all of those.

### 3. Register in marketplace.json

Edit `.claude-plugin/marketplace.json` and append the new plugin to the `plugins` array. Match the shape of existing entries:

```json
{
  "name": "<plugin-name>",
  "source": "./<plugin-name>",
  "description": "Same wording as plugin.json's description.",
  "version": "0.1.0",
  "category": "solutions-engineering",
  "keywords": ["..."]
}
```

### 4. Update the top-level README

Add a row to the **Plugins in this repo** table with the plugin name (linked to its folder), version, and a one-paragraph description. Keep the column order consistent with existing rows.

### 5. Write the plugin's README.md

The per-plugin README mirrors `checkmate/README.md`'s structure:

- Lede paragraph (problem-first, not implementation-first)
- Beta callout if the plugin isn't 1.0.0 yet (`> **Beta.** ... in active development. Report issues in #se-team; fixes typically land within a few days.`)
- "What's inside" section: one bullet per skill, shaped as `**\`skill-name\`**, one-sentence purpose. Trigger phrases.`
- "Install and set up" section
- "How to use" section with example user phrases
- Auth model section if the plugin captures any tokens
- Companion-plugin section if relevant (e.g., showtime <-> encore)

### 6. Write the plugin's CONTRIBUTING.md

Mirror `checkmate/CONTRIBUTING.md`'s shape:

- "The post-deal ritual" — what an SE should do after a real run that produced value (drop deliverable in Drive, update reference files)
- "How to contribute" — branching, semver bump, PR
- "What not to add" — deal-specific data, customer-identifying info, speculation
- "Keeping the plugin honest" — invariants the plugin must preserve
- "Versioning" — patch / minor / major rules
- "Owner" — point of contact

### 7. Skills

Each `skills/<skill-name>/SKILL.md` starts with YAML frontmatter:

```markdown
---
name: <skill-name>
description: One-sentence purpose. List specific user phrases that should trigger it. Mention file types if file uploads matter. Under 200 words.
---

# <Skill Title>

<body>
```

The `description` is the most load-bearing line — Claude uses it to decide whether to fire the skill. Be specific about user phrases.

### 8. Local test

Before pushing, side-load the plugin in Cowork:
- `/plugin install /path/to/spare-se-plugins/<plugin-name>` in a Cowork session, or
- Zip the plugin folder to `<plugin-name>.plugin` and use Cowork's "Install from file"

Trigger one skill end-to-end with a real-ish prompt. Iterate on `description` if the skill doesn't fire.

### 9. Commit and push

```bash
git add .
git commit -m "Add <plugin-name> plugin v0.1.0

Short description of the workflow it enables or replaces."
git push -u origin <plugin-name>-init
```

Open a PR on GitHub, get review, **squash and merge to main**. Cowork's marketplace auto-syncs from main; SEs see the new plugin on their next Discover-tab refresh.

### 10. Notion documentation — DO NOT SKIP

Cowork users discover plugins via Notion before they install them. Every plugin needs:

- A new page under [SE Plugin Marketplace](https://www.notion.so/34be9a7769a681e5a655f5f9615759a3), created by duplicating the [📋 New Plugin Page Template](https://www.notion.so/34be9a7769a68186801dfc6d31b345e5)
- Link the new page under the marketplace's **Installed Plugins** section (in the same list as checkmate, showtime, encore)
- If the plugin is in beta (version <1.0.0), add a `🚧` suffix to the page title — e.g. `<plugin-name> 🚧`. Stable plugins (1.0.0+) get no suffix.
- Pick a unique page icon that's not 🚧 — that emoji is reserved for the beta marker. Examples: ♟️ (checkmate), 🎬 (showtime), 📊 (encore).

Per-plugin Notion page sections (mirror checkmate, showtime, encore):
- Lede paragraph + Beta callout if applicable
- Status table: Plugin name / Owner / Source / Status / Required connectors / Recommended connectors
- Background — what was the workflow before this plugin existed
- Design principles — invariants the plugin upholds
- What it does — the happy-path flow from the SE's perspective
- Skills — one subsection per skill with trigger phrases and produced artifact
- How to use it — minimal SE-facing happy path
- Architecture notes — anything an SE would want to know about the design
- Known quirks — surprises that would otherwise confuse new users
- Reporting bugs and contributing improvements
- Repo links
- Version history table

Also: refresh the example `marketplace.json` snippet inside [Creating / Adding a New SE Plugin](https://www.notion.so/34ce9a7769a681edacaeeef2fe82c601) to include the new plugin so that doc stays accurate.

### 11. Plugin-adding hygiene

- Always verify `git status` is clean before unzipping anything on top of an existing checkout. The repo has had stale `git rm --cached` state in the past; reset to `origin/main` first if you see weirdness.
- Never commit `__pycache__/`, `.DS_Store`, `.encore_test*`, or local cache files. Update `.gitignore` if a new plugin needs it.
- If the plugin ships a Python library, keep dependencies stdlib-only when possible. When that's not possible, document `pip install --break-system-packages` in the skill's setup notes — Cowork's sandbox needs that flag.

## Versioning rules (semver)

- **Patch** (0.1.1, 1.4.2): reference-file updates, typo fixes, error-message clarifications, bundled-data refresh
- **Minor** (0.2.0, 1.5.0): new skills, new rules, new output formats, new lever logic
- **Major** (1.0.0, 2.0.0): breaking changes to the plugin's public contract, profile schema changes, dropping a major dependency

Bump both `plugin.json` and `marketplace.json` in the same commit.

## Voice and style notes

- No em-dashes anywhere — Cowork's plugin validator rejects them in YAML frontmatter, and Spare's writing guide bans them in customer-facing text. Use `--` or rephrase.
- Plugin descriptions in `plugin.json` and `marketplace.json` should match. Describe the problem the plugin solves and the workflow it enables. Lead with the user value, not the implementation.
- Per-plugin READMEs and Notion pages are the discovery surface. Keep them skimmable. Use the existing checkmate/showtime/encore pages as canonical templates.
- The Notion marketplace page has a 🚧 yellow-background callout at the top declaring the whole marketplace is in beta. Don't remove that until at least two of the three current plugins are at 1.0.0+.

## Useful one-liners

```bash
# Find all plugin manifests
find . -path '*/.claude-plugin/plugin.json' -not -path './.git/*'

# Show every plugin and its current version
for p in */.claude-plugin/plugin.json; do
  jq -r '"\(.name) \(.version)"' "$p"
done

# Check marketplace registration matches each plugin's manifest
jq -r '.plugins[] | "\(.name) \(.version) \(.source)"' .claude-plugin/marketplace.json

# Side-load a plugin into Cowork for local testing
zip -r <plugin-name>.plugin <plugin-name>/ -x '*__pycache__*' '*.pyc' '*.DS_Store'
```

## Companion plugin handoffs

The current three plugins compose into one SE workflow:

```
prospect call coming up
  |
  +-> showtime: spin up the SimCity sim, demo the live map
  |
  +-> encore: agency-intake -> profile -> roi-quick -> download-report
  |                                                      |
  |                                                      +-> branded PDF
  |
  +-> checkmate: when the prospect's RFP comes back, fill the matrix
```

When adding a fourth plugin, think about whether it slots into this chain or starts a new one. Document the handoff in both READMEs and both Notion pages.

## Branded PDF rendering — one canonical template, no custom code

Every PDF this repo generates routes through one canonical template:

    encore/skills/se-analysis-report/assets/report-template/report_template.py

That template was originally authored by **Chris Adams** (chris.adams@spare.com), developed through the real HART (Hillsborough Area Regional Transit) engagement that produced the HART Simulation Report V8 visual benchmark. It encodes Spare's exact brand colors, typography, table styles, callout boxes, KPI rows, and cover-page layout.

**Hard rule for any new plugin or skill that produces a branded PDF:**

1. Import the canonical template via `encore/lib/pdf_report.py`'s loader pattern, or directly with `sys.path.insert(0, '<plugin>/skills/se-analysis-report/assets/report-template')`.
2. Use ONLY the template's building blocks: `create_document`, `cover_page_template`, `interior_page_template`, `build_cover_page`, `section_heading`, `section_divider`, `body_text`, `bullet_list`, `build_data_table`, `build_callout_box`, `build_math_callout`, `build_kpi_row`, `build_kpi_comparison_row`, `build_rfp_traceability_table`, `build_day_type_table`, `source_attribution`.
3. Do NOT define your own ReportLab styles, colors, page templates, headers, or footers anywhere in the repo. If the canonical template doesn't have what you need, extend the template (in a PR that bumps encore's version), don't bypass it.
4. Always credit Chris Adams in the renderer's docstring, the skill's frontmatter description, the per-plugin README's attribution section, and the Notion page for the plugin.

**Why this is non-negotiable:** every report that goes to a Spare prospect must be visually consistent. Custom ReportLab code has produced inconsistent, off-brand output every time it's been tried. The template is the single source of visual truth.

When adding a new top-level plugin that produces PDFs, your two options are:
- Depend on encore (require it to be installed alongside) and call `encore.lib.pdf_report.render_report`
- Copy the template into your plugin's assets folder under the same path structure (and credit Chris in your plugin's README + Notion page)

The first is preferred for any plugin that lives inside this marketplace; the second is only for plugins distributed outside the marketplace where encore can't be assumed.

## Voice and brand

- Spare brand colors: see `encore/skills/se-analysis-report/assets/brand-style/spare-brand-guide.md`. Steel blue / navy palette is calibrated to HART V8 (the canonical visual benchmark). Spare's general brand guide separately documents the purple palette for non-HART contexts; if a future report is meant to use Spare's purple instead of HART's blue, the canonical template needs a colorway parameter — extend the template, don't fork it.
- Voice rules from the brand guide apply to every customer-facing string the renderer produces. No em-dashes (the YAML frontmatter validator rejects them and the writing guide bans them in customer text). Lead customer-facing comments with `Spare` or `Spare's` where natural.
- The skill body of `se-analysis-report` includes the full prompt-pattern playbook (`encore/skills/se-analysis-report/references/prompt-patterns.md`). Read it when authoring any new content that will be rendered through the template.

## Skill routing for the ROI flow — one skill per user prompt

The ROI flow has six skills that can match a user request. They are intentionally NOT interchangeable. Trigger only ONE per prompt; chain explicitly when handing off.

As of v0.13.0, the canonical entry point is `start-roi`. The older skills remain callable for power-user direct invocation but are no longer the documented first port of call.

| User prompt pattern                            | The ONE skill that fires |
|------------------------------------------------|--------------------------|
| ANY ROI request that drops data (CSV, PDF, paste, URL, agency name) | `start-roi` |
| "Run the ROI" / "headline numbers" (no CSV, no PDF asked) | `roi-quick` |
| "Give me the PDF" / "download the ROI" (existing profile, no CSV) | `download-report` |
| "I have BPVH / sim results from a Spare Engine run" | `se-analysis-report` |
| "Tune the assumptions" / "open the ROI tuner" (existing profile) | `tune-assumptions` |
| "Build a profile for [agency]" with NO ROI/PDF mention | `agency-intake` |
| "Build the what we learned doc" / "draft the onsite findings" / "create the discovery diagnosis" | `build-what-we-learned` |

**Hard rule:** if a user message includes ANY agency-data input (CSV, PDF, paste, URL) AND asks for ROI, the ONLY skill that fires is `start-roi`. It internally chains `ingest_data -> classify_severity -> fetch_field_suggestions (with SE confirmation) -> tune-assumptions artifact -> list_extras_prompts -> generate_roi_pdf` via the bundled MCP server. One prompt produces one PDF.

**Hard rule:** if the bug "multiple PDFs generated for one prompt" appears again, the fix is in the SKILL.md `description` field, not in the skill body. Tighten the description so it has explicit negative triggers ("DO NOT use this skill if...") and an explicit positive trigger list.

**Canonical chains** (each skill knows which one it hands off to):

```
start-roi (v0.13+)     -> ingest_data (CSV / PDF / paste)
                       -> classify_severity
                       -> fetch_field_suggestions (confirmed by SE per-field)
                       -> tune-assumptions artifact (pre-filled, severity-gated)
                       -> list_extras_prompts (anything-else step)
                       -> generate_roi_pdf MCP -> ONE PDF

agency-intake          -> profile saved -> (suggest start-roi or roi-quick)
roi-quick              -> chat output only -> (suggest start-roi for PDF)
download-report        -> generate_roi_pdf MCP (existing profile)
tune-assumptions       -> Cowork artifact -> Generate-PDF button -> generate_roi_pdf MCP
se-analysis-report     -> Chris's full flow, REQUIRES sim data
build-what-we-learned  -> discovery profile YAML -> generate_what_we_learned_pdf MCP -> qualitative companion PDF
```

All financial-PDF paths converge on `encore-engine`'s `generate_roi_pdf` tool. The qualitative companion (the post-onsite "What We Learned" doc) converges on `generate_what_we_learned_pdf`. Both tools render through Chris Adams' canonical template, so the two docs read as a visual pair. The financial doc projects (numbers, scenarios, five-year outlook); the qualitative doc observes (what we saw, who said what, what changes operationally). The two are intended to ship together after an onsite.

**Pair-shipping convention:** after an onsite, the SE produces both PDFs. The qualitative doc reads first (sets the diagnosis), the financial doc reads second (carries the projection). The financial doc's first section references the qualitative doc by name; the qualitative doc's last paragraph hands off to the financial doc by name. Keep that convention intact when editing either renderer.
