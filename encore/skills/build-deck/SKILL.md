---
name: build-deck
description: Build a Gamma-ready CDTA-shaped slide deck from a prospect profile, as a companion to the ROI PDF. Use when the SE says "build the deck for [agency]", "make a slide deck", "build the Gamma deck", "create the presentation". Produces a markdown file with explicit card breaks and Gamma `preserve` text mode so exact numbers and quotes aren't rewritten by Gamma's prose pass. Designed to ship alongside the ROI PDF as the presentation companion. Mirrors the CDTA May 2026 deck flow: cover → onsite quote → 2-3 "What We Learned" slides → capacity numbers → how Spare changes the day → working with Spare → where Spare stands apart → risks → sourcing → demand vs capacity → next steps.
---

# build-deck — Gamma deck generator (v1.3.0)

Produces a deck-ready markdown string for Gamma. The deck mirrors the
CDTA May 2026 flow that landed well at the WTA Whatcom presentation.

## When to use this skill

- SE just produced the ROI PDF via `download-report` / `start-roi` /
  `se-analysis-report` and wants the presentation companion.
- SE explicitly asks for the deck ("build the deck for BRTA," "make a
  slide deck for this prospect," etc.).

## When NOT to use this skill

- The SE hasn't run the ROI flow yet — the deck depends on the same
  profile + computed results that the PDF reads.
- The SE wants a different deck structure — this generator is opinionated
  toward the CDTA-shaped flow.

## The flow

1. **Resolve the profile.** Same logic as `download-report` —
   `profile.resolve_profile(slug)`.

2. **Run the engine.** Call `mcp__encore-engine__generate_roi_pdf` (the
   ROI PDF render writes the same per-scenario results dict to disk via
   the response envelope). Capture the returned `totals` and `audit`
   plus the runway / growth-rate / headroom figures from the response.

3. **Build the deck markdown.** Call the bundled generator:

   ```python
   import sys
   sys.path.insert(0, "<plugin_root>/lib")
   import deck_generator

   md = deck_generator.build_deck_markdown(
       profile=prof,
       results=engine_results,
       runway_years=runway_years,
       growth_rate_pct=growth_rate_pct,
       headroom_trips=headroom_trips,
   )
   ```

4. **Hand to Gamma.** Two paths, depending on whether the user has a
   Gamma MCP connector wired up:

   - **MCP path (preferred):** call the Gamma MCP's
     `generate_from_template` or `generate` tool with `text_mode=preserve`
     and the markdown string as input. Gamma renders the deck and
     returns a shareable URL + an export link for pptx.

   - **Manual path (fallback):** write the markdown to disk via
     `deck_generator.write_markdown_to_file(out_path, ...)` and surface
     the file to the user with a `computer://` link. The SE pastes the
     markdown into Gamma's "Paste in text" import path manually.

5. **Surface both deliverables.** Return `computer://` links to the
   ROI PDF + the deck (markdown or Gamma URL).

## CDTA-shaped slide order

The deck always emits in this order. Slides that don't apply (e.g., no
onsite quote when `onsite_completed=False`) are skipped, not blank-padded.

1. Cover — agency + Year-1 headroom + demand runway
2. Cover quote (onsite only) — verbatim, with attribution
3. What We Learned synthesis (onsite only)
4. Themes from leadership (onsite only)
5. What we saw at each desk (onsite only) — top 4 workflows
6. **What it means: the capacity math** — table with today vs midpoint
7-9. How Spare changes the day — one slide per top-3 lever or pillar
     by midpoint Y1 contribution; SE observations injected when onsite
10. Working with Spare — post-launch support cadence
11. Where Spare Stands Apart — top 3 bullets
12. Risks + Mitigations — table
13. How We Got the Numbers — sourcing summary
14. Next Steps — action items

## Gamma `preserve` text mode

Gamma defaults to rewriting input prose. For an SE deliverable that
must preserve exact agency numbers, quotes, and SE-authored
observations, the `preserve` mode is mandatory. The generator emits
explicit card breaks (`---`) so Gamma respects slide boundaries.

When using the Gamma MCP, pass `text_mode=preserve` (or the equivalent
flag for the MCP version in use). If the connector doesn't expose that
flag, generate the deck manually using Gamma's web UI with "Paste in
text" → "Free-form" → "Preserve content."

## Hard rules

- **No prose Gamma generates from thin air.** Every number, quote, and
  named individual in the deck must come from the profile (which means
  it came from the SE during intake / onsite). If a slide would have a
  blank value, drop the slide.
- **The cover quote is verbatim.** Same source as the What We Learned
  PDF: `discovery.cover.quote` + `discovery.cover.attribution`.
- **Top-3 levers, not all of them.** A deck with 5 lever slides is
  unreadable. The generator sorts by midpoint Y1 contribution and takes
  the top 3.

## Companion skill

The deck pairs with `download-report` (the financial ROI PDF) and
`build-what-we-learned` (the qualitative onsite companion). All three
read the same profile; the deck is the third deliverable in the trio.
