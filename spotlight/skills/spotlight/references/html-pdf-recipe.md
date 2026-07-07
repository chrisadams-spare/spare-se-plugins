# HTML / PDF Recipe

The highest-fidelity path. Generated HTML uses the bundled `sl-theme.css` and renders
exactly like native Sightline output. Export to PDF with the included script.

## 1. Start from the stylesheet

Link or inline the theme in the `<head>`:

```html
<link rel="stylesheet" href="../assets/theme/sl-theme.css">
```

For a fully portable single file (email, hand-off), inline the CSS instead:
paste the contents of `sl-theme.css` inside a `<style>` tag.

> **Template note:** the starters in `assets/templates/` link the theme *relatively*
> (`href="../theme/sl-theme.css"`) — a copy of a template placed anywhere outside
> `assets/templates/` will render unstyled unless you inline the full CSS in a
> `<style>` tag (or correct the href).

The theme imports Bricolage Grotesque + Inter from Google Fonts, so fonts need
network access at render time. For **offline** PDF rendering, download the two
font families into `assets/fonts/` and switch the `@import` to the ready-made
`@font-face` block in `sl-theme.css` (see `assets/fonts/README.md`).

## 2. Choose the document shape

**Report / one-pager / ROI brief / proof point** → use the report system:

```html
<div data-sl-root>
  <span data-sl-eyebrow>Platform Health · Q2 2026</span>
  <h1>Performance <em>Overview</em></h1>
  <p data-sl-lead>Key metrics across the dedicated fleet for the quarter.</p>

  <div data-sl-grid data-cols="3">
    <div data-sl-kpi data-accent="1">
      <div data-sl-kpi-label>Completed Boardings</div>
      <div data-sl-kpi-value>48,312</div>
      <div data-sl-kpi-delta data-trend="up">+14% vs Q1</div>
    </div>
    <!-- rotate data-accent 1..5 across tiles -->
  </div>
</div>
```

**Slide / deck** → use the 1920×1080 shell with `.pnl` cards:

```html
<div data-sl-unstyled style="width:1920px;height:1080px;position:relative;
  display:flex;flex-direction:column;justify-content:flex-start;
  padding:110px 96px 96px;background:hsl(var(--sl-theme-bg));
  color:hsl(var(--sl-theme-fg));font-family:var(--sl-theme-body);overflow:hidden;">
  <span class="scount">04 / 09</span>
  <!-- content -->
</div>
```

Add `data-sl-theme="dark"` to the shell for dark slides — the purple gradient applies
automatically. Covers, closers, and section dividers are always dark.

## 3. Build content from white cards

Never tint a whole card. Rotate the icon-tile color across a grid: purple → blue →
coral → green → yellow. Use at most ONE tinted `.pnl.ac/.wm/...` panel per layout as
the bottom-line callout.

```html
<div class="g3 ai ad2">
  <div class="pnl">
    <span class="ico purple"><svg viewBox="0 0 24 24" fill="none"
      stroke="currentColor" stroke-width="2"><path d="M3 3v18h18"/><path d="M7 14l4-4 4 4 5-6"/></svg></span>
    <div class="pnl-t" style="margin-top:24px;">App Self-Serve Push</div>
    <div class="pnl-body">Close the gap from 38% to 55% — deflects ~1,700 calls a month.</div>
    <div style="margin-top:20px;"><span class="chip purple">~$8,500/mo saved</span></div>
  </div>
  <!-- ico coral, ico blue ... -->
</div>
```

## 4. Animate (slides only)

Add `.ai` to each meaningful element and stagger with `.ad0..ad6` in reading order
(`ad0` eyebrow, `ad1` headline, `ad2` body, `ad3+` cards). The theme handles the
motion; never script it. Animations auto-disable in print/PDF.

## 5. Icons

Use inline SVG with `viewBox="0 0 24 24" fill="none" stroke="currentColor"
stroke-width="2"` (Lucide-style stroke icons inherit the tile color). Never emoji,
never raw `<img>` for icons.

## 6. Render to PDF

```
python3 scripts/html_to_pdf.py path/to/file.html path/to/out.pdf

# deck slides (1920×1080) — add --slide:
python3 scripts/html_to_pdf.py slide.html slide.pdf --slide
```

The script tries Playwright, then a local Chrome/Chromium, then WeasyPrint
(pure-Python, no browser) — the first available wins. Slides print one 1920×1080
page (`--slide`); reports print Letter flow. Run `brand_lint.py` first.

## 7. Pre-flight

```
python3 scripts/brand_lint.py path/to/file.html
```

Fix every flagged issue. The lint enforces the §15 checklist: no hardcoded brand hex,
no monospace stats, no emoji, no fully-tinted card grids, no forbidden decorations.
(Circles inside Lucide-style icon SVGs are fine; only bare decorative `<circle>`
elements fail.)

## Common mistakes

- Setting `flex:1` / `height:100%` / `min-height` on a `.pnl` → empty boxes. Put
  `flex:1` only on the group wrapper.
- Yellow text on a light slide → illegible. Yellow is dark-slide only.
- More than 3 cards per row (4 only for one-line stat tiles, never 5).
- A grid of tinted panels → looks like a cheap infographic. Keep cards white.
- Purple text on a dark purple slide → disappears. Use white or yellow.
