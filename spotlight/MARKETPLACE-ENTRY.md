# Adding spotlight to the marketplace

1. Copy the `spotlight/` folder into the root of the
   `oskardunklee-spare/spare-se-plugins` repo.

2. Add this object to the `plugins` array in the repo's
   `.claude-plugin/marketplace.json`:

```json
{
  "name": "spotlight",
  "source": "./spotlight",
  "description": "Spare's brand system as a portable skill — generates on-brand HTML and PDF documents (palette, Bricolage Grotesque + Inter, white-card system, light/dark rhythm). Renders to PDF with no browser via WeasyPrint. Fonts load from Google Fonts online; offline @font-face path documented. Referenceable by other SE skills.",
  "version": "0.1.0"
}
```

3. Before committing, delete the two stray files the sandbox couldn't remove:
   `spotlight/skills/spotlight/assets/.DS_Store` and
   `spotlight/skills/spotlight/assets/logos/spare-logo-placeholder.svg`
   (and add `.DS_Store` to `.gitignore`).

4. Commit and push. SEs then run:

```
/plugin marketplace add oskardunklee-spare/spare-se-plugins
/plugin install spotlight
```

(If the marketplace is already added, they run `/plugin marketplace update` first.)
