---
name: build-what-we-learned
description: Build the qualitative 'What We Learned' onsite-diagnosis PDF for a transit agency. Use when the SE has just finished an onsite discovery visit and needs to produce the companion document that pairs with the ROI projection. Triggers on phrases like "build the what we learned doc", "draft the onsite findings", "create the discovery diagnosis", "generate the qualitative companion", "produce the post-onsite report". The doc captures what was observed on the floor: a verbatim cover quote, leadership themes, per-workflow observations with attributed heroes, what's working at the agency, and how the day changes with Spare. Used in tandem with `download-report` or `start-roi` to deliver a doc pair. The What We Learned doc reads first; the ROI doc reads second. Both are agency-agnostic and driven by a discovery profile YAML.
---

# build-what-we-learned

Produces the qualitative companion to the financial ROI doc, capturing what Spare observed during an onsite discovery visit. Same brand template, distinct cover treatment (white pull-quote on Spare-purple), one workflow per page.

## When to use this skill

The SE has just finished an onsite. They have:

- Verbatim quotes from staff
- Specific workflow observations with named people
- Leadership themes (what the room kept coming back to)
- A read on what the agency is doing well, not just what's broken

The "What We Learned" doc presents that diagnosis. It pairs with the financial ROI doc but reads as observation, not pitch. Together they tell one story: *here is what we saw, here is what changes operationally, here is what that produces financially.*

## Inputs

A **discovery profile YAML** following the schema documented in `encore/lib/what_we_learned.py`. The required fields:

```yaml
agency:
  name: "Full Agency Name"
  short_name: "AGCY"        # optional; defaults to first word of name

discovery:
  onsite_date: "May 2026"
  cover:
    quote: "I just react."
    attribution: "Scott · Senior Dispatcher · STAR"
  synthesis: |
    Spare's team spent the day on the floor at AGCY with the people
    who run the operation...
  leadership_themes:
    - title: "Match results, improve workflows"
      body: "Holding the operational metrics that matter today..."
    - title: "Trip denials are technically zero, and that is the problem"
      body: "Leadership called out trip denials..."
    - title: "Automate the manual work, reinvest the time"
      body: "Throughout the day, staff named things..."
  workflows:
    - name: "Eligibility"
      hero: "400 applications a month. The system tracks the deadline. Nothing tells anyone it's coming."
      attribution: "Alexis · Eligibility Specialist"
      attribution_supplement: "supported by Laurie, ADA Intake"
      observation_paragraphs:
        - "Eligibility runs almost entirely on Alexis..."
        - "Any rider whose application has not yet been entered..."
    - name: "Reservations and Where's-My-Ride"
      hero: "Two hours of every day spent verifying addresses outside the system."
      attribution: "Mike · Reservationist"
      observation_paragraphs:
        - "AGCY has approximately fifteen reservationists..."
    # ... etc
  whats_working:
    - title: "FLEX is the most successful part of the operation"
      body: "Microtransit does not run itself, but it is the smoothest part of the day..."
    - title: "The operational depth is exceptional"
      body: "..."
    - title: "The team is candid about what is broken"
      body: "..."
  how_the_day_changes:
    - title: "Eligibility"
      body: "Eligibility gets visibility, reminders, and an activity feed..."
    - title: "Reservations"
      body: "Reservations book against validated addresses and live zone boundaries..."
    # ... etc
  financial_handoff: |        # optional; default points at the ROI doc
    What this means financially. The companion Paratransit Software
    Simulation document carries the financial projection that follows
    from these workflow changes...
```

The CDTA reference profile is at `encore/lib/data/discovery_profile_example.yaml`.

## How to use

When the SE asks for the doc, the skill body does this:

1. **Check for a discovery profile.** Look in `~/.encore/discovery/<slug>.yaml` first; if absent, ask the SE to provide the onsite notes (workflows, quotes, themes).

2. **Validate the profile.** The renderer runs two pre-flight checks:
   - **Commitment-language scan.** Phrases like "Spare commits," "Spare guarantees," "Spare promises" are flagged. SE removes or rewords before render.
   - **Em-dash scan.** Any `--` between words is flagged. Em-dashes are an AI-generated tell; rewrite as commas, periods, or parens.

   Both run as warnings, not blocks. The SE can ship anyway, but should know.

3. **Call the MCP tool.**

```python
result = mcp("generate_what_we_learned_pdf", {
    "profile_yaml": yaml.safe_dump(profile),
    "out_dir": "<optional explicit dir>",
})
```

4. **Surface the PDF.** Returns `{pdf_path, size_bytes, warnings}`. Share via a `computer://` link.

## Output

A 6-7 page PDF at `<out_dir>/<slug>_what_we_learned_<date>.pdf`. Brand-consistent with the ROI doc: same purple palette, same Poppins typography, same header band. Distinct cover treatment so the two docs are visually identifiable as a pair.

## Hard rules

- **Never put a numeric commitment in the doc.** Specific OTP targets, productivity percentages tied to dates, headcount-reduction promises: all forbidden. The doc observes; the ROI doc projects.
- **First-name + role attribution only.** "Scott · Senior Dispatcher" not "Senior dispatcher at CDTA." Names earn the doc's credibility.
- **Strengths section is non-optional.** Naming what's working at the agency is what makes the diagnosis of what's broken credible. Three short bullets minimum.
- **The financial handoff is one paragraph.** No numbers, no scenarios. The handoff points the reader at the ROI doc.
- **Em-dashes (--) and "Spare commits" phrases get flagged.** The renderer reports them as warnings; SE clears before sharing externally.

## Companion skills

- **`start-roi`** — the unified ROI flow. Use first if the SE wants both docs from the same onsite.
- **`download-report`** — produces the financial ROI PDF. Use after this skill when the SE wants both docs delivered as a pair.
- **`tune-assumptions`** — pre-PDF tuning artifact for the ROI side.

## Skill routing

This skill fires when the SE explicitly asks for the discovery doc. It does NOT fire on a generic "build a report" prompt that doesn't reference discovery, onsite, or what-we-learned. Triggers:

- "Build the what we learned doc"
- "Draft the onsite findings"
- "Create the discovery diagnosis"
- "Generate the qualitative companion"
- "Produce the post-onsite report"
- "I just got back from the onsite, draft the diagnosis"

If the SE is asking for the financial projection, route to `start-roi` or `download-report` instead.
