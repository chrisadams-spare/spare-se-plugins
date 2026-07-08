---
name: roi-launcher
description: Visual front door for the encore plugin. Use when the user says "open the ROI launcher," "help me with an ROI," "what can encore do," "I need an ROI but I'm not sure where to start," "encore home," "show me my ROI options," or expresses an ROI-related goal that doesn't cleanly match another encore skill's exact trigger phrases. Renders a clickable UI of goals (full ROI from any data, assumption tuner, sim report, onsite doc pair, slide deck) where each card routes to the correct encore skill with one click. Never runs a calculation itself — it only routes.
---

# ROI Launcher

Render a visual launcher so the SE picks what they're trying to accomplish instead of memorizing which encore skill wants which trigger phrase. This skill only routes; it never ingests data or renders PDFs itself.

## How to render

Use the visualize widget tools (`read_me` with module `interactive`, then `show_widget`). Build an HTML card grid. Each card has: a title (the goal), a "You need" line, a "You get" line, and a button whose `onclick` calls `sendPrompt('<exact routing phrase>')`. Keep the background transparent, use CSS variables for theming, and keep it to one screen.

If widget tools are unavailable in the session, fall back to a single AskUserQuestion with the same options.

## The cards (exact routing phrases matter — they hit each skill's triggers)

| Goal | You need | You get | Routing phrase (sendPrompt) |
|---|---|---|---|
| Full ROI from whatever I have | Anything: agency name, trip CSV, shifts CSV, metrics paste, TDP/SRP PDF, URL — or nothing | Orchestrated ingest → severity check → pre-filled tuner → ONE consulting-grade PDF | `start an ROI for [agency]` |
| Tune assumptions with sliders | An existing profile (or a fresh start-roi run) | Live multi-scenario Customize Assumptions artifact with severity-gated Generate-PDF button | `open the ROI tuner for [agency]` |
| Sim-results report | Spare Engine sim outputs (BPVH per day type, OTP, trip counts) | Consulting-grade simulation analysis PDF | `build a sim report for [agency]` |
| Post-onsite doc pair | Discovery profile with `metadata.onsite_completed` | "What We Learned" qualitative PDF (reads first, pairs with the ROI PDF) | `build the what we learned doc for [agency]` |
| Slide deck companion | A prospect profile | Gamma-ready CDTA-shaped deck markdown | `build the deck for [agency]` |

Before rendering, replace `[agency]` in each phrase: if the conversation names an agency, bake it in; otherwise render a small text input at the top of the widget and interpolate its value into each button's phrase (fall back to the literal `[agency]` placeholder, which the receiving skill will ask about).

## Not-sure wizard

Below the grid, add a compact 3-question row that highlights the right card as the user toggles:

1. **What data do you have?** nothing / agency name / CSVs or PDFs / sim outputs / saved profile
2. **Has the onsite happened?** yes / no / n-a
3. **What's the deliverable?** ROI PDF / doc pair / deck / just exploring

Routing logic: sim outputs → sim report; onsite done + doc pair → what-we-learned (then the ROI PDF via start-roi's render step); saved profile + tweaks → tuner; deck → build-deck; everything else → start-roi (it handles any input mix, including nothing).

## Framing helper (value_mode)

Add a small footnote to the launcher: the profile's `value_mode` setting reframes the whole analysis — **operational** (capacity returned, FTE-equivalent supervisor/dispatch time; never "headcount reduction"), **dollar** (cost savings via cost/VH and cost/call levers), **growth** (Scout/Eligibility demand pillars), or **blend**. Suggest operational when the agency is service-constrained or hiring-frozen, dollar when budget-pressured. The mode is set inside the downstream skill, not here.
