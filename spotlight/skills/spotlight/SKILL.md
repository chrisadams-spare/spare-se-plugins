---
name: spotlight
description: Spare's brand system for generating on-brand documents as HTML, PDF, and editable Google Docs — one-pagers, proof points, ROI briefs, investigations, case studies, reports, and HTML slides. Use whenever building a Spare-branded deliverable, or any time the user asks for something to "look like Spare," "match Spare branding," "on-brand," or "Spare-styled." Provides the canonical color palette (Spare Purple #5D1B69, Yellow, Coral, Blue), Bricolage Grotesque + Inter typography, the white-card / colored-icon-tile component system, the light/dark rhythm, and the bundled CSS theme, fonts, and vector logo. Renders to PDF with no browser required via WeasyPrint; produces native, editable Google Docs via a Google connector. Other SE skills (encore, checkmate, se-roi-report) can read this skill's references before rendering any customer-facing document. The HTML/PDF path is fully standalone (no connector); the Google Docs path needs a connected Google Drive/Workspace connector.
---

# Spare Brand

The single source of truth for what a Spare document looks and sounds like. This
skill turns any output into something a senior Spare designer would recognize as
on-brand. It bundles the real Sightline design tokens, the two brand fonts, and
the logo, so it works offline with no platform dependency.

## Core philosophy (read first, applies to every format)

- **Editorial, confident, purposeful.** Hierarchy comes from **size + weight +
  spacing + rhythm**, never from flooding the layout with color.
- **One bold gesture per section.** A single dominant element (giant number, bold
  headline, hero panel) beats five equal elements.
- **White cards, colored tiles — the #1 rule.** Build content from clean white
  cards. Each card gets its color identity from a small colored *icon tile* and a
  bold *purple title* — NOT from tinting the whole card. A grid of fully-tinted
  pastel cards is the single thing that makes Spare output look cheap. Never do it.

The complete spec is in `references/brand-guidelines.md`. The copy/tone rules are
in `references/voice-and-tone.md`. Read both before producing anything customer-facing.

## Pick the output for the job

| Output | Read this | Notes |
|---|---|---|
| HTML / PDF | `references/html-pdf-recipe.md` | Pixel-faithful — composed against the bundled `sl-theme.css`, exported via `scripts/html_to_pdf.py`. Fully standalone. |
| Google Doc (editable) | `references/gdocs-recipe.md` | Native, editable, on-brand — shaded boxes, brand colors/fonts. A faithful interpretation, not a pixel match. **Requires a Google connector.** |

Default to **HTML/PDF** for polished, final deliverables. Use **Google Docs** when the
customer needs to edit or collaborate on the document. For a pixel-perfect doc in Drive,
render HTML→PDF and upload the PDF rather than using the Docs route.

> **Scope:** decks are made in **Gamma**, not generated here. Editable **Word (.docx)**
> is a possible future addition.

## Assets in this skill

- `assets/theme/sl-theme.css` — the full brand stylesheet (tokens + components).
- `assets/theme/color-tokens.json` — machine-readable palette, scales, rules.
- `assets/logos/` — full Spare wordmark in vector: `spare-logo.svg` (fill
  `currentColor`, so it adapts to light/dark from a CSS token) and
  `spare-logo-white.svg` (for dark backgrounds). Embed inline so the path inherits
  color. PNG logomark/favicon variants are listed in `assets/logos/SOURCES.md`.
- `assets/templates/` — ready-to-copy starters: `one-pager.html` (report layout),
  `dark-cover-slide.html` and `feature-columns-slide.html` (HTML slides), and
  `gdoc-report.html` (Google Docs starter — upload with conversion on).

## Scripts

- `scripts/html_to_pdf.py` — render branded HTML to PDF. Tries Playwright, then a
  local Chrome/Chromium, then WeasyPrint (pure-Python, no browser needed).
  Usage: `python3 scripts/html_to_pdf.py input.html output.pdf [--slide]`
- `scripts/brand_lint.py` — pre-flight check against the brand rules (no hardcoded
  hex, no monospace stats, no emoji, no fully-tinted card grids, etc.).
  Usage: `python3 scripts/brand_lint.py file.html`

## How other skills use this

Add one line to the consuming skill's SKILL.md:

> *Before rendering any customer-facing document, read the `spotlight` skill's
> references and use its theme + recipes.*

Then load `sl-theme.css` into generated HTML, follow the matching recipe, and run
`brand_lint.py` before delivering. Branding updates ship from this skill alone.

## The non-negotiables (full checklist in brand-guidelines.md §15)

1. No hardcoded hex — CSS variables only.
2. No monospace for numbers or stats — Bricolage Grotesque (`.stat-num`/`.stat-lg`).
3. No emoji — use SVG icons.
4. Cards are white — color only on icon tiles and titles.
5. Max ONE tinted panel per layout section.
6. No decorative circles, orbits, blobs, glassmorphism, or neon glows (they export as black blobs).
7. Yellow text only on dark/purple backgrounds.
8. Every customer statistic has a verified source.
9. Presentation slides animate content in with `.ai` + `.ad0..ad6`.
