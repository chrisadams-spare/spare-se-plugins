# Logo assets

## In this folder (vector — primary)

| File | Use |
|---|---|
| `spare-logo.svg` | Full "spare" wordmark, inherits `currentColor` (light/dark). **Inline it** so the path takes color. |
| `spare-logo-white.svg` | Same wordmark, hard-set white, for dark backgrounds. |

Prefer the SVGs for documents: they scale without blur, recolor via CSS, and are tiny.

## To add from the marketing Drive folder (raster — official exports)

Source: Marketing logo folder
`https://drive.google.com/drive/folders/1ngEziQ9vCbeIOJG3daWzJrgdJAqZxmw0`

Download each and save into this folder under the target filename below.

**Recommended (logomark + favicon — not available as vector):**

| Save as | Drive file | Use |
|---|---|---|
| `spare-icon-purple.png` | Spare-Icon-Purple.png | Compact logomark on light backgrounds |
| `spare-icon-gradient.png` | Spare-Icon-Gradient.png | Hi-res logomark / hero icon |
| `favicon.png` | Admin Panel Favicon.png | HTML report `<link rel="icon">` |

**Optional raster wordmark fallbacks:**

| Save as | Drive file |
|---|---|
| `spare-logo.png` | Spare Logo.png (default) |
| `spare-logo-white.png` | Spare Logo - White.png |
| `spare-logo-black.png` | Spare Logo - Black.png |
| `spare-logo-burgundy.png` | Spare Logo - Burgundy.png |

**Skip:** Spare-App-Icon-1024 (mobile app icon — not document-relevant).

## Embedding

- HTML/PDF wordmark: inline `spare-logo.svg` inside a sized `<span>` (see
  `references/brand-guidelines.md` §10).
- HTML favicon: `<link rel="icon" href="../assets/logos/favicon.png">`.
- Word/PowerPoint: insert the PNG export at the desired size (vector SVG import is
  inconsistent across Office versions).
