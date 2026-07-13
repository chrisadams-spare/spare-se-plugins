# Google Docs Recipe

Produce a **native, editable, Spare-branded Google Doc** — shaded boxes, brand colors,
brand fonts — that colleagues can edit and comment on in Drive.

> **Requires a Google connector.** Unlike the HTML/PDF path (which is fully standalone),
> this needs a connected Google Drive / Workspace connector with write access. It is not
> offline-capable. If no Google connector is available, deliver HTML→PDF instead.

## Fidelity: what this is (and isn't)

Google Docs is a flowing word-processor, not a design canvas, so this is a faithful
*interpretation*, not a pixel match. Set expectations accordingly.

**Carries over well:** cell background shading (cover band, KPI tiles, callouts), brand
colors on text and numbers, big display type, headings, tables, the light/dark contrast.

**Does not translate:** rounded corners, drop shadows, gradients (the dark cover becomes
a flat purple band), free-floating shapes/icon-tiles, and CSS grid precision. Tables also
import with a faint default border, and the brand fonts render only if they're added to
the user's Docs font list (see below).

For a true pixel match, use HTML→PDF and upload the PDF to Drive instead.

## Method (validated): build brand HTML, let Drive convert it

The reliable path is to compose the document as **inline-styled HTML tables**, then upload
it to Drive with conversion enabled so it lands as a native Google Doc.

1. **Build the HTML** from `assets/templates/gdoc-report.html` (a working starter). Rules
   that survive the import cleanly:
   - Every section is a **table**; put background color on the `<td>` (`bgcolor` or
     `style="background-color:"`) — that's how you get shaded boxes.
   - Style **inline on every element** (color, font-family, font-size, font-weight,
     margins). Docs import ignores `<style>` blocks and external CSS.
   - Fonts: set `font-family:'Bricolage Grotesque','Inter',Arial,sans-serif` on display
     text and `'Inter',Arial,sans-serif` on body. (See font note below.)
   - Colors: use the brand hexes directly here (Purple `#5D1B69`, Yellow `#FFC01F`,
     Coral `#FFA070`, Blue `#2D7DD2`); Docs has no CSS-variable equivalent.
   - Use styled `<p>` with big bold spans for "headlines" rather than `<h1>`/`<h2>` —
     Docs applies its own heading styles that would override your color/size.

2. **Upload with conversion.** Use the Google Drive connector's file-create tool with:
   - `contentMimeType: "text/html"`
   - `textContent`: the HTML string (no base64 needed — it's text)
   - leave conversion to Google types **enabled** (do not disable it)
   The result is a native `application/vnd.google-apps.document`. Return the doc URL.

3. **Verify.** Read the doc back to confirm the tables/text imported. Pagination can't be
   measured from the API — see spacing discipline below to avoid orphaned lines.

## Spacing discipline (this matters as much as the styling)

The look people liked is **roomy**: full box padding and big type. But roomy content
overflows page boundaries and strands single lines on the next page, which looks broken.
Balance it like this:

- Keep generous **padding inside** the colored boxes and the large display sizes — that's
  the premium feel; don't shrink these.
- Reclaim height from the **gaps between** sections (top margins on blocks) and from a
  trailing footnote's lead-in margin — trimming these is nearly invisible but pulls a
  stray last line back onto the page.
- Never let a **single line orphan** onto a new page. If content lands a hair over,
  tighten inter-section gaps before touching box padding or font size.
- Size each logical "page" of content to fit one sheet (~9in of usable height on Letter
  with default 1in margins).

## Known follow-up: the Docs-API build

This HTML-import route is quick and standalone-ish, but can't suppress the faint table
borders, can't auto-load the brand fonts, and can't enforce page flow. A future upgrade
that drives the **Google Docs API (batchUpdate)** directly would fix all three: 0pt table
borders, programmatic font application, and real **widow/orphan + keep-with-next** control
so headings never separate from their content and lines never strand. Until then, apply
the spacing discipline above by hand.

## Before handing a Google Doc to a customer

- Tell the recipient to add **Bricolage Grotesque** and **Inter** via the Docs font menu
  (Add fonts) if the type looks wrong — otherwise it falls back to a default.
- Optionally remove table borders: select each table → border width **0pt**.
- Spot-check that no single line stranded onto a new page.
