# Fonts

Spare uses two typefaces, both available on Google Fonts:

| Role | Font | CSS var |
|---|---|---|
| Display / Headlines / Stats | **Bricolage Grotesque** | `--sl-theme-display` / `--sl-font-display` |
| Body / Labels / UI | **Inter** | `--sl-theme-body` / `--sl-font-sans` |

## Online (default)

`sl-theme.css` already imports both from Google Fonts. Nothing to do — rendering with
network access (including headless-Chrome PDF export) pulls the correct weights.

## Offline / fully self-contained

For deliverables that must render with no network (air-gapped, deterministic export):

1. Download the families:
   - Bricolage Grotesque: https://fonts.google.com/specimen/Bricolage+Grotesque
   - Inter: https://fonts.google.com/specimen/Inter
2. Drop the `.woff2` files in this folder.
3. In `sl-theme.css`, replace the top `@import url('https://fonts.googleapis.com/...')`
   line with local `@font-face` rules, e.g.:

   ```css
   @font-face { font-family:'Bricolage Grotesque'; font-weight:400 800;
     src:url('../fonts/BricolageGrotesque-Variable.woff2') format('woff2'); }
   @font-face { font-family:'Inter'; font-weight:400 700;
     src:url('../fonts/Inter-Variable.woff2') format('woff2'); }
   ```

Both fonts are licensed under the SIL Open Font License — free to bundle and redistribute.
