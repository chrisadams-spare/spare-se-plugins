# Adding / updating spotlight in the marketplace

## Updating to v0.2.0 (adds Google Docs output)

spotlight is already in `oskardunklee-spare/spare-se-plugins`. To ship this update:

1. Replace the existing `spotlight/` folder at the repo root with this version.
2. In `.claude-plugin/marketplace.json`, bump the plugin's `version` to `0.2.0` and
   refresh its `description` to match the object below.
3. Commit and push.

Teammates pick up the update with:

```
/plugin marketplace update spare-se-plugins
/plugin install spotlight        # (or it updates in place if already installed)
```

## Marketplace entry (current)

```json
{
  "name": "spotlight",
  "source": "./spotlight",
  "description": "Spare's brand system as a portable skill — generates on-brand HTML, PDF, and editable Google Docs (palette, Bricolage Grotesque + Inter, white-card system, light/dark rhythm). Renders to PDF with no browser via WeasyPrint; Google Docs via a Google connector. Referenceable by other SE skills.",
  "version": "0.2.0"
}
```

## First-time add (only if not already present)

Copy the `spotlight/` folder into the repo root and add the object above to the
`plugins` array in `.claude-plugin/marketplace.json`.
