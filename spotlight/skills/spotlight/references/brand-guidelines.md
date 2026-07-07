# Spare Brand Guidelines

The complete brand spec. Synthesized from `sparelabs/sightline`
(`presentation-prompts.ts` + `artifact-runtime.ts`). Use as the reference for any
Spare-branded document, one-pager, ROI brief, proof point, or investigation.

---

## 1. Core philosophy

The Spare brand is editorial, confident, and purposeful. Every document should look
like a senior Spare designer composed it by hand.

- **Hierarchy principle:** hierarchy comes from SIZE + WEIGHT + SPACING + RHYTHM —
  never from flooding layouts with color.
- **One bold gesture per slide/section:** a single dominant element (giant number,
  bold headline, hero panel) beats five equal elements every time.
- **White cards, colored tiles (the #1 rule):** build content from clean white
  cards. Each card gets its color identity from a small colored icon tile and a bold
  purple title — NOT from tinting the whole card. A grid of fully-tinted pastel cards
  is the single thing that makes Spare output look like a cheap infographic. Don't.

## 2. Color system

Use CSS variables whenever possible. Never hardcode hex.

**Brand colors (5-color system)**

| Role | Name | Hex | CSS Variable | Usage |
|---|---|---|---|---|
| Primary | Spare Purple | `#5D1B69` | `--sl-theme-accent` | Card titles, big stats, emphasis |
| Accent | Spare Yellow | `#FFC01F` | `--sl-theme-warm` | Dark-slide headlines, eyebrow ticks |
| Secondary | Coral | `#FFA070` | `--sl-theme-coral` | Icon tiles, accent bars |
| Info | Blue | `#2D7DD2` | `--sl-theme-info` | Icon tiles, chips |
| Success | Green | — | `--sl-theme-success` | Status, positive indicators |
| Danger | Red | — | `--sl-theme-danger` | Status, negative indicators |

**UI tokens (reports/artifacts)** — light / dark HSL: `--sl-bg` (220 30% 99% / 224 71% 4%),
`--sl-fg` (222 47% 9% / 210 20% 98%), `--sl-primary` (222 84% 56% / 222 95% 70%),
`--sl-accent` (252 74% 60% / 252 84% 75%), `--sl-success` (158 64% 42%),
`--sl-warning` (32 95% 50%), `--sl-danger` (0 72% 51%). Plus `--sl-fg-subtle`,
`--sl-muted`, `--sl-muted-fg`, `--sl-card`, `--sl-border`.

**Chart palette (8-color, in order):** blue `222 84% 56%`, violet `252 74% 60%`,
green `158 64% 42%`, amber `32 95% 50%`, rose `339 82% 56%`, teal `188 84% 42%`,
purple `280 65% 60%`, orange `18 87% 56%`. Access via `Sightline.chartColors()` in JS.

**Slide/presentation tokens:** `--sl-theme-bg`, `--sl-theme-fg`,
`--sl-theme-fg-secondary`, `--sl-theme-fg-muted`, `--sl-theme-accent` (purple),
`--sl-theme-accent-surface`, `--sl-theme-warm` (yellow), `--sl-theme-coral`,
`--sl-theme-info`, `--sl-theme-surface`, `--sl-theme-card`, `--sl-theme-ivory`,
`--sl-theme-obsidian`.

**Color-coding parallel items (the Spare way):** for 3–6 parallel items, keep cards
WHITE and rotate colors on the small icon tile: **purple → blue → coral → green →
yellow**. Also: left accent bars `.pnl.bar-l-accent|coral|info|success|warm|danger`;
chips `.chip.purple|yellow|coral|blue|green`; dots `.dot.accent|warm|coral|blue|danger`.

**Tinted panels (use sparingly — ONE per layout max):** `.pnl.ac` (purple),
`.pnl.wm` (yellow), `.pnl.co` (coral), `.pnl.in` (blue), `.pnl.su` (green),
`.pnl.al` (red). For ONE "bottom line" callout — never a whole grid.

**Light vs dark.** On light: dark-ink headlines with a `<span class="accent">`
(purple) highlight; yellow text is illegible on white — never use it; white cards
with colored icon tiles + bold purple titles. On dark: white or yellow headlines
(`.head.warm`); never purple text on dark purple; keep dark sections sparse.

## 3. Typography

| Role | Font | Fallback | CSS Variable |
|---|---|---|---|
| Display / Headlines / Stats | Bricolage Grotesque | Inter, ui-sans-serif | `--sl-theme-display` / `--sl-font-display` |
| Body / Labels / UI | Inter | ui-sans-serif, system-ui | `--sl-theme-body` / `--sl-font-sans` |
| Mono | ui-monospace | SF Mono, Menlo, Consolas | `--sl-font-mono` |

**Critical:** monospace is RETIRED for numbers, stats, and card labels. Big numbers
always use Bricolage Grotesque (`.stat-num`, `.stat-lg`, `.stat-xl`).

**Type scale (presentation):** `.display` 84–104px (hero/cover), `.head` ~56px
(section/content), `.stat-xl` 200px (one focal hero number, never in grids),
`.stat-lg` 132px (hero number / wide bento lead), `.stat-num` 60px (KPI figures in
grids), `.body-l` 26px (lead), `.body` 22px, `.body-s` 16px (captions),
`.eyebrow` small caps (kicker above headline), `.quote` display weight.

**Type scale (report/artifact):** h1 clamp(2.25rem, 3.5rem) weight 600 ls -0.035em;
h2 clamp(1.5rem, 1.875rem) weight 600 ls -0.025em; h3 1.25rem ls -0.02em; h4
1.0625rem; body 15px line-height 1.6; small 0.85em muted.

**Rules:** headlines use `text-wrap: balance`; one accent word per headline via
`<span class="accent">` (light) or `<span class="warm">` (dark); avoid walls of
bullets (>5 → cards or numbered rows); never lower text alpha manually — use
`--sl-fg-secondary` / `--sl-fg-muted`; avoid tiny low-contrast uppercase gray labels.

## 4. Layout system

**Spacing (4+8 rhythm):** `--sl-space-1`=4 … `-2`=8, `-3`=12, `-4`=16, `-5`=20,
`-6`=24, `-8`=32, `-10`=40, `-12`=48, `-16`=64.
**Radius:** `--sl-radius-sm` 8, `--sl-radius` 14, `--sl-radius-lg` 20, `--sl-radius-xl` 28.
**Shadow:** `--sl-shadow-sm` (cards at rest), `--sl-shadow` (hover), `--sl-shadow-lg` (modals).

**Layout classes (presentation):** `.wrap` (max 1640px), `.split`, `.split.lopsided`
(1:1.15 — preferred over 50/50), `.g2`/`.g3`/`.g4`, `.row`, `.col-stack`,
`.head-block` / `.head-block.center`, `.flex-c`.

**Report components:** root `<div data-sl-root>` (max 1180px); card
`<div data-sl-card>` (+ `data-tone="primary|success|warning|danger"`);
interactive card `data-interactive`; KPI tile `<div data-sl-kpi>` (+ `data-accent="2..5"`);
`data-sl-kpi-label`, `data-sl-kpi-value`, `data-sl-kpi-delta data-trend="up|down|flat"`;
grid `<div data-sl-grid data-cols="2|3|4">`; section `<section data-sl-section>`;
badge `<span data-sl-badge data-tone="...">`; stat row `<div data-sl-stat>`;
button `<button data-sl-button>` (+ `data-variant="ghost"`); eyebrow
`<span data-sl-eyebrow>`; lead `<p data-sl-lead>`.

## 5. White card system (presentation)

```html
<div class="pnl">
  <span class="ico purple"><svg ...icon... /></span>
  <div class="pnl-label">KICKER TEXT</div>
  <div class="pnl-t">Bold Purple Title</div>
  <div class="pnl-body">Supporting body text here.</div>
</div>
```

- Cards are ALWAYS white — color comes from the `.ico` tile and `.pnl-t` title.
- NEVER set `flex:1`, `height:100%`, or `min-height` on a card — creates empty boxes.
- Max 3 cards per row (4 only for compact one-line stat tiles, NEVER 5).
- Cards in the same row must be within ~1 line of each other in copy length.

**Icon tiles (`.ico`):** color modifiers `.purple` / `.blue` / `.coral` / `.green` /
`.yellow`. Always rotate purple → blue → coral → green → yellow across a grid.

**Chips & pills:** `.chip.purple|yellow|coral|blue|green|on`, size `.chip.lg`,
dots `.dot.warm|coral|blue|danger|accent|static`.

**Premium accents (export-safe):** `.numeral-bg` (oversized faded background numeral),
`.glow` (ONE soft halo per dark slide), `.rule-grad` (gradient hairline under an
eyebrow), `.pnl-hero` (large gradient feature panel — bento lead tile), `.layer`
(dark stacked bars for architecture diagrams). **Never** use circles, orbit rings,
SVG `<circle>` decoration, radial-gradient blobs, scattered dots, glassmorphism, neon
glows, or particle effects — they render as black blobs on export. (This ban is on
*decorative* circles; `<circle>` inside a Lucide-style icon SVG is fine.)

## 6. Light/dark rhythm (presentation)

Spare decks alternate light and dark slides — core to the brand.

- Cover: ALWAYS dark. Closing: ALWAYS dark. Section dividers: ALWAYS dark. Big
  statement slides: dark. Content slides (cards, data, KPIs): light.
- Target 40–50% of slides dark — never more than ~2 light slides in a row without a
  dark beat.
- **Dark slides:** deep purple gradient background (auto-applied via
  `data-sl-theme="dark"`); white or yellow headlines; no circle/orbit/ring
  decoration; sparse — statements and section breaks only.
- **Light slides:** white background; dark-ink headlines with `<span class="accent">`;
  white cards with colored icon tiles + bold purple titles; never add background
  shapes or gradients manually.

## 7. The 16 standard slide types

| # | Type | Scheme | Purpose |
|---|---|---|---|
| 1 | cover | DARK | Opener with full-bleed hero image placeholder |
| 2 | cover-text | DARK | Text-only opener |
| 3 | section | DARK | Chapter divider / statement |
| 4 | agenda | DARK or LIGHT | What we'll cover |
| 5 | team | LIGHT | Intros / headshots |
| 6 | image-grid | LIGHT or DARK | 3–4 images with captions |
| 7 | split-feature | LIGHT | Copy left, screenshot right |
| 8 | feature-columns | LIGHT | 3 icon columns, no image — workhorse |
| 9 | image-cards | LIGHT | 3 cards: image + title + description |
| 10 | stat-callouts | LIGHT or DARK | Chart + stats |
| 11 | numbered-rows | LIGHT | Editorial list 01/02/03 |
| 12 | bento | LIGHT | Asymmetric metrics grid |
| 13 | comparison | LIGHT | Before/after, old way vs Spare |
| 14 | quote | LIGHT or DARK | Pull quote, optional headshot |
| 15 | diagram | LIGHT | Layered stack / container+extensions only |
| 16 | closing | DARK | Final statement — mirrors opener's energy |

## 8. Document types (non-presentation)

- **Proof Point** — 1-page customer evidence card. Stat callout (hero number) →
  customer quote → context → products used → CTA. Lead with the strongest number.
  Specific, not promotional ("$X saved" beats "significant savings").
- **ROI Brief** — quantify Spare's value pre-QBR/proposal. Executive summary → lever
  breakdown (Optimization / Self-Serve / AI Voice / Open Fleet) → monthly savings
  table → key assumptions. Surface the total first, then break it down. Show the work.
- **Investigation / Analysis** — deep-dive on a customer situation or opportunity.
  Situation → Data → Findings → Recommendations. Numbered findings, specific data,
  clear recommendations. Not a wall of prose. Consultative, direct.
- **Case Study Draft** — long-form success story. Challenge → solution → quantified
  results → quote → products used. All statistics verified from a source first.

## 9. What to absolutely avoid

**Visual:** emoji (use SVG icons); a grid of fully-tinted pastel panels; monospace
for numbers/stats/labels; decorative circles, orbit rings, radial blobs, scattered
dots; glassmorphism, neon glows, particle effects, looping animations; raw
`<img src>` tags (use placeholders); hardcoded brand hex; overlapping/clipped
elements; dead space (empty top third, content floating low); walls of bullets (>5 →
cards/numbered rows); repeating the same layout pattern.

**Copy/tone:** filler words ("solutions," "synergies," "robust," "leverage"); vague
adjectives instead of specific numbers; "Thank you / Questions?" closers (use a
resonant final statement); sycophancy ("Great question!", "Absolutely!").

## 10. Logo

In presentations the Spare wordmark auto-renders bottom-right — do NOT add it
manually; leave the bottom-right ~160×60px clear. For documents/reports the logo
ships in `assets/logos/`: `spare-logo.svg` — the full vector "spare" wordmark, fill
`currentColor` so it inherits the surrounding text color (works on light or dark) —
and `spare-logo-white.svg` for dark backgrounds. Embed it inline rather than via
`<img>` so the path can take its color. PNG logomark + favicon variants are in
`assets/logos/SOURCES.md`.

Embed example (sized for a report footer / cover):

```html
<span style="display:inline-block;width:120px;color:hsl(var(--sl-theme-accent));">
  <!-- paste contents of spare-logo.svg here; it fills with currentColor -->
</span>
```

## 11. Animation (presentation)

Every slide animates content in on load. Add `class="ai"` to each meaningful element
and stagger with `.ad0`…`.ad6` in reading order: `ad0` eyebrow/kicker, `ad1` headline,
`ad2` body/lead, `ad3+` cards/stats. Never use JS `setTimeout`,
`requestAnimationFrame`, `IntersectionObserver`, or looping/background motion — the
`.ai` + `.ad*` classes are the only method.

## 12. Charts

Use `Sightline.chartColors()` for all Chart.js colors; wrap init in
`Sightline.ready(...)`; never pass raw hex to Chart.js. Prefer CSS bar/panel
primitives for simple comparisons. One-color minimal charts beat rainbow charts. A
highlight bar uses `hsl(var(--sl-theme-accent))` or `hsl(var(--sl-theme-warm))` —
never a dark color.

## 13. Frame & export specs (presentations)

- Slide dimensions: 1920 × 1080px (16:9). Padding: 80px top, 96px sides, 96px bottom.
- Safe content area: max 1640px wide.
- Slide counter: `<span class="scount">03 / 09</span>` top-right on content slides.
- Logo clear zone: bottom-right ~160×60px — keep empty.
- **Frame-filling:** set shell to `justify-content: flex-start`; anchor eyebrow +
  headline near the top; let a group wrapper take `flex:1` and vertically center the
  card group; never put `flex:1` on individual cards — only the group wrapper.

## 14. Worked examples

See `assets/templates/` for copy-paste-ready files:
`dark-cover-slide.html` (dark text cover), `feature-columns-slide.html` (white cards +
colored icon tiles), and `one-pager.html` (report KPI layout).

## 15. Pre-flight checklist

- [ ] No hardcoded hex — CSS variables only
- [ ] No monospace for numbers or stats
- [ ] No emoji — SVG icons only
- [ ] Cards are white — color only on icon tiles and titles
- [ ] Maximum ONE tinted panel per layout section
- [ ] No decorative circles, orbits, or blobs
- [ ] Headlines use size + weight for hierarchy, not color flooding
- [ ] Numbers use Bricolage Grotesque (`.stat-num` / `.stat-lg`)
- [ ] Dark sections are sparse — statements only
- [ ] Yellow text only on dark/purple backgrounds
- [ ] Every customer statistic has a verified source
- [ ] Presentation slides: entry animations on all meaningful elements

---
*Source: sparelabs/sightline — presentation-prompts.ts + artifact-runtime.ts.*
