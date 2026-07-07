# Fonts

Spare uses two typefaces, both available on Google Fonts:

| Role | Font | CSS var |
|---|---|---|
| Display / Headlines / Stats | **Bricolage Grotesque** | `--sl-theme-display` / `--sl-font-display` |
| Body / Labels / UI | **Inter** | `--sl-theme-body` / `--sl-font-sans` |

**The font files are NOT bundled in this folder.** By default `sl-theme.css`
imports both families from Google Fonts, so rendering needs network access
(including headless-Chrome/Playwright PDF export). Without network, renders fall
back to system fonts and will not be pixel-faithful.

## Online (default)

Nothing to do — the `@import` at the top of `sl-theme.css` pulls the correct
weights whenever the renderer has network access.

## Offline / fully self-contained

For deliverables that must render with no network (air-gapped, deterministic
export), download the two variable `.woff2` files into this folder under these
exact filenames:

| Save as (in this folder) | Family |
|---|---|
| `BricolageGrotesque-Variable.woff2` | Bricolage Grotesque (variable, wght 400–800) |
| `Inter-Variable.woff2` | Inter (variable, wght 400–700) |

Steps:

1. Open the theme's `@import` URL in a browser (or `curl` it with a browser
   User-Agent):
   `https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Inter:wght@400;500;600;700&display=swap`
   The returned CSS lists `https://fonts.gstatic.com/...woff2` URLs — download
   one latin `.woff2` per family and save it under the filename above.
   (Alternative: use https://gwfh.mranftl.com — google-webfonts-helper — which
   serves the same files as direct `.woff2` downloads. The specimen pages
   https://fonts.google.com/specimen/Bricolage+Grotesque and
   https://fonts.google.com/specimen/Inter offer TTF zips; those work too if you
   change the `@font-face` `format()` to `'truetype'` and adjust the filenames.)
2. In `sl-theme.css`, comment out the top `@import url('https://fonts.googleapis.com/...')`
   line and uncomment the ready-made **OFFLINE / AIR-GAPPED FONTS** `@font-face`
   block directly below it — it already points at
   `../fonts/BricolageGrotesque-Variable.woff2` and `../fonts/Inter-Variable.woff2`
   with the correct family names and weight ranges.

Both fonts are licensed under the SIL Open Font License — free to bundle and redistribute.
