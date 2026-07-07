---
name: build-deck
description: Builds a Gamma-ready slide deck from a prospect profile, as the presentation companion to the ROI PDF. Use when the user asks to build the deck for an agency, make a slide deck, build the Gamma deck, or create the presentation for a prospect. Produces a markdown file with explicit card breaks and Gamma `preserve` text mode so exact numbers and quotes aren't rewritten by Gamma's prose pass. Ships alongside the ROI PDF; requires the same saved profile and computed engine results the PDF reads.
---

# build-deck — Gamma deck generator

Produces a deck-ready markdown string for Gamma. The slide flow is the one
first proven with the CDTA deal (and reused at WTA Whatcom): cover → onsite
quote → "What We Learned" synthesis → capacity numbers → how Spare changes
the day → working with Spare → where Spare stands apart → risks → sourcing →
demand vs capacity → next steps.

## When to use this skill

- The user just produced the ROI PDF via `start-roi` or `se-analysis-report`
  and wants the presentation companion.
- The user explicitly asks for the deck ("build the deck for BRTA," "make a
  slide deck for this prospect").

If the ROI flow hasn't been run yet, run `start-roi` first — the deck
depends on the same profile + computed results the PDF reads. If the user
wants a differently-structured deck, this opinionated generator isn't the
right tool; build it by hand.

## The flow

1. **Resolve the profile.** `profile.resolve_profile(slug)` from
   `<plugin_root>/lib`.

2. **Get the engine results — without rendering a second PDF.** The deck
   needs the per-scenario results dict plus the runway / growth-rate /
   headroom figures. Source them in this order:

   - **If a PDF was generated earlier in this session**, reuse the `totals`
     and `audit` from that `generate_roi_pdf` response envelope — don't
     re-render.
   - **Otherwise, run the engine locally** against the saved profile — the
     same code path the server uses, no PDF involved:

     ```python
     import sys
     sys.path.insert(0, "<plugin_root>/lib")
     import profile, roi_engine, scenarios

     prof = profile.resolve_profile(slug)
     inputs = profile.calculation_inputs(prof)
     engine_results = {
         sc: roi_engine.calculate(**inputs, levers=scenarios.get_scenario(sc))
         for sc in ("conservative", "midpoint", "optimistic")
     }
     ```

     Runway / growth-rate / headroom come from the profile's
     `operational.demand_growth_q1_q4_pct` and the engine output.

   Never call `generate_roi_pdf` just to fetch numbers — it renders a
   throwaway PDF to disk every time.

3. **Build the deck markdown.**

   ```python
   import deck_generator

   md = deck_generator.build_deck_markdown(
       profile=prof,
       results=engine_results,
       runway_years=runway_years,
       growth_rate_pct=growth_rate_pct,
       headroom_trips=headroom_trips,
   )
   ```

4. **Hand to Gamma.** Two paths:

   - **MCP path (preferred):** call the Gamma MCP's `generate` (or
     `generate_from_template`) tool with `text_mode=preserve` and the
     markdown as input. Gamma returns a shareable URL + pptx export link.
   - **Manual path (fallback):** write the markdown to disk via
     `deck_generator.write_markdown_to_file(out_path, ...)` and surface it
     with a `computer://` link. The user pastes it into Gamma's "Paste in
     text" import.

5. **Surface both deliverables.** Return `computer://` links to the ROI PDF
   + the deck (markdown or Gamma URL).

## Slide order

The deck always emits in this order. Slides that don't apply (e.g., no
onsite quote when `onsite_completed=False`) are skipped, not blank-padded.

1. Cover — agency + Year-1 headroom + demand runway
2. Cover quote (onsite only) — verbatim, with attribution
3. What We Learned synthesis (onsite only)
4. Themes from leadership (onsite only)
5. What we saw at each desk (onsite only) — top 4 workflows
6. **What it means: the capacity math** — table with today vs midpoint
7-9. How Spare changes the day — one slide per top-3 lever or pillar by
     midpoint Y1 contribution; SE observations injected when onsite
10. Working with Spare — post-launch support cadence
11. Where Spare Stands Apart — top 3 bullets
12. Risks + Mitigations — table
13. How We Got the Numbers — sourcing summary
14. Next Steps — action items

## Gamma `preserve` text mode

Gamma defaults to rewriting input prose. For a deliverable that must
preserve exact agency numbers, quotes, and SE-authored observations,
`preserve` mode is mandatory. The generator emits explicit card breaks
(`---`) so Gamma respects slide boundaries.

When using the Gamma MCP, pass `text_mode=preserve` (or the equivalent flag
for the MCP version in use). If the connector doesn't expose that flag,
generate the deck manually via Gamma's web UI: "Paste in text" →
"Free-form" → "Preserve content."

## Hard rules

- **No prose Gamma generates from thin air.** Every number, quote, and named
  individual must come from the profile (i.e., from the user during intake /
  onsite). If a slide would have a blank value, drop the slide.
- **The cover quote is verbatim.** Same source as the What We Learned PDF:
  `discovery.cover.quote` + `discovery.cover.attribution`.
- **Top-3 levers, not all of them.** A deck with 5 lever slides is
  unreadable. The generator sorts by midpoint Y1 contribution and takes the
  top 3.

## Companion skills

The deck pairs with the financial ROI PDF (rendered by `start-roi`) and
`build-what-we-learned` (the qualitative onsite companion). All three read
the same profile; the deck is the third deliverable in the trio.
