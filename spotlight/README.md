# spotlight

Spare's brand system as a portable Claude skill. Generates Spare-branded
**HTML, PDF, and editable Google Docs** that look like a senior Spare designer built
them — the 5-color palette, Bricolage Grotesque + Inter type, the white-card /
colored-icon-tile component system, and the light/dark rhythm. Bundles the design
tokens, fonts, and vector logo. The HTML/PDF path renders with no browser and no
connector; the Google Docs path produces a native, editable Doc via a Google connector.

## Install

This plugin lives in the team marketplace repo
[`oskardunklee-spare/spare-se-plugins`](https://github.com/oskardunklee-spare/spare-se-plugins).
In Claude:

```
/plugin marketplace add oskardunklee-spare/spare-se-plugins
/plugin install spotlight
```

## Use

Ask for any Spare-branded deliverable — "make a Spare-branded one-pager / ROI brief /
proof point" — and the skill composes it against the bundled theme:

| Output | Fidelity | Needs |
|---|---|---|
| HTML / PDF | Pixel-faithful — uses the bundled `sl-theme.css` | nothing (standalone) |
| Google Doc (editable) | On-brand interpretation — shaded boxes, brand colors/fonts | a Google connector |

Use **HTML/PDF** for polished final deliverables, **Google Docs** when the customer needs
to edit or collaborate. For a pixel-perfect doc in Drive, render HTML→PDF and upload the
PDF. Scope: decks are made in **Gamma**; editable Word (.docx) is a possible future add.

## Reference it from other skills

Add one line to any consuming skill's `SKILL.md`:

> *Before rendering any customer-facing document, read the `spotlight` skill's
> references and use its theme + recipes.*

Branding then updates from one place — push to this repo and everyone pulls.

## What's inside

```
skills/spotlight/
├── SKILL.md                      entry point + format routing
├── references/                   brand-guidelines · voice-and-tone · per-format recipes
├── assets/theme/                 sl-theme.css + color-tokens.json
├── assets/fonts/                 Bricolage Grotesque + Inter (online by default)
├── assets/logos/                 Spare wordmark (vector svg + white) + SOURCES.md
├── assets/templates/             one-pager.html, dark/feature HTML-slides, gdoc-report.html
└── scripts/                      html_to_pdf.py · brand_lint.py
```

## Render & lint

```
python3 skills/spotlight/scripts/brand_lint.py file.html      # pre-flight checklist
python3 skills/spotlight/scripts/html_to_pdf.py file.html out.pdf [--slide]
```

`html_to_pdf.py` tries Playwright, then a local Chrome/Chromium, then WeasyPrint
(`pip install weasyprint`) — the WeasyPrint path needs no browser and is ideal for
reports. The theme ships px fallbacks so WeasyPrint (which ignores `clamp()`) renders
headings correctly; size each report "page" to fit one sheet.

## Before publishing

- Logo: `assets/logos/spare-logo.svg` is the full vector "spare" wordmark
  (recolorable via `currentColor`), with `spare-logo-white.svg` for dark backgrounds.
  Add the PNG logomark + favicon from `assets/logos/SOURCES.md`.
- Optional: bundle the two `.woff2` fonts for fully-offline rendering (see
  `assets/fonts/README.md`).
- Housekeeping: delete `assets/.DS_Store` and `assets/logos/spare-logo-placeholder.svg`
  before committing (sandbox couldn't remove them), and add `.DS_Store` to `.gitignore`.

## Status

- **v0.1 — HTML/PDF:** theme, references, templates, render + lint scripts. ✅
- **v0.2 — Google Docs:** `gdocs-recipe.md` + `gdoc-report.html` starter, via the
  HTML→Drive-convert method (native, editable, on-brand). ✅
- **Future:** a Google Docs API build (0pt borders, auto font-loading, widow/orphan +
  keep-with-next page flow) for tighter fidelity; possibly an editable Word (.docx)
  recipe. Decks stay in Gamma; PowerPoint generation is intentionally out of scope.

## Provenance

Brand spec synthesized from `sparelabs/sightline` (`presentation-prompts.ts` +
`artifact-runtime.ts`). The CSS theme is a faithful reconstruction of the Sightline
runtime; it can be swapped for the verbatim runtime CSS if exactness is required.
