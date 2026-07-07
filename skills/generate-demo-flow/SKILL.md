---
name: generate-demo-flow
description: Auto-generate a Spare SE demo flow for a transit agency demo, in Oskar's established note style, by cross-referencing his data sources (Apple Notes, the Slack presales channel, Gmail, Google Drive). Use this whenever Oskar mentions an upcoming demo, says "build me a demo flow", "prep my demo for [agency]", "I got assigned a demo", names an agency plus the word demo/EAM/PTT/discovery, or pastes/references a PreSales Support request. Even an agency name and a date alone is enough to trigger — the skill knows where to find the rest.
---

# Generate Demo Flow

Build a demo-prep note the way Oskar (Solutions Engineer at Spare) builds one: short segment lists with parenthetical feature callouts tied to the agency's pains, discovery questions embedded where they matter, attendees mapped to the sections they care about, Scout always last.

## Why this works the way it does

Oskar preps every demo as an Apple Note. The substance comes from three places: the **PreSales Support request** in Slack #presales (the AE's narrative, agenda, attendees, pain points), **discovery/context** scattered across Slack DMs, Gmail, and Google Drive, and **his own past flows** for the same demo type (the playbook in `references/demo-playbook.md`). The output must look like something he wrote — terse, scannable mid-demo — not a consultant's run sheet.

## Workflow

### Step 1 — Identify the demo

Determine: agency name, demo type(s), demo date, and the AE. If the user only gave a fragment ("demo for TriCap"), find the rest in the sources below. Demo types follow Oskar's own labels — these appear in his note titles and shorthand, and new notes must use them too: **EAM**, **FR** (Fixed Route), **AI** (Voice/Chat), **PTT**, **Eligibility**, **Resolve**, **Multimodal**, **NEMT**, and plain "[Agency] Demo" for demand-response/paratransit platform demos. Combos are written like "EAM/Resolve" or "AI + Resolve". The type label drives which playbook template to use and how the note is titled.

### Step 2 — Gather context (run searches in parallel)

1. **Slack #presales** (channel C05SDLCB8BH — snapshot value, see the Conventions block in `references/demo-playbook.md`; if the ID returns nothing, search channels for "presales"): search the agency name. The PreSales Support request contains: opportunity name/link, MRR, tier, demo date/time, service types, pain points, agenda, demo objective, demo narrative, success metrics, current technology, and the attendee list with roles/emails. Read the thread replies — assignment and scope changes happen there.
2. **Apple Notes**: list notes and look for an existing note for this demo ("[Agency] ... Demo ...", "[Agency] EAM ...") plus any other notes mentioning the agency (discovery scribbles often live in separate untitled notes). If a note exists, treat its contents as Oskar's own draft — preserve and build on it, never discard it.
3. **Slack DMs with the AE and BDR** (including group DMs): read recent history — AEs/BDRs send flow feedback, SFDC links, and "can you also show X" asks here, and often share prep material directly: attached docs (docx/sheets), Drive links to prep notes or suggested-flow docs, and disco recaps. Open and ingest any attached/linked prep doc — it frequently contains the richest discovery detail (champion quotes, pains, demo focus asks).
4. **Gmail**: search the agency name — calendar invite confirms exact time/attendees; sometimes forwarded agency docs.
5. **Google Drive**: search the agency name for RFPs, discovery docs, data-gap reviews.
6. **Other Slack channels**: a quick workspace-wide search on the agency name catches call notes (Fellow/Gong bots post discovery call summaries) and internal channels (#internal_[agency]).

Don't block on sources that return nothing — the presales request plus the playbook is enough to draft.

### Step 3 — Build the flow

Read `references/demo-playbook.md` and pick the template(s) matching the demo type. For combined demos (e.g., "AI + Resolve", "DR + FR"), sequence the blocks and trim each to the agenda's demo minutes.

Then adapt — this is the part that matters:

- Every parenthetical callout should answer a discovered pain — or name the incumbent friction it replaces ("Service config (editing a zone) -> friction with via").
- Convert open unknowns into questions placed inline with the segment whose content they change: "segment -> question", a trailing "Ask about ...", or a "Questions:" header for the pre-demo block. Never a "QUESTION:" label — Oskar doesn't use one. Use named-champion tiebacks where discovery supplies them ("Heard from Jeff regarding commingling — can you speak to that?").
- Add explicit "Pause" beats where he should stop showing and ask (especially EAM and discovery-heavy demos).
- Map attendees to segments when roles are known (bold names after the segment, e.g. "Scheduling — **Maleah**"). Intros go at the BOTTOM of the note.
- Add a "Win themes:" line (2-4 words like consolidation, no siloes, accuracy, ease of use) chosen from the narrative.
- Add "Call outs:" entries for risky topics (integrations, roadmap items, connectivity) with the agreed talking point; flag fragile live pieces with their fallback (recording / video / "speak to it, don't show").
- Add a "To setup:" checklist when the flow needs rigging (demo org, demo data IDs, AI Voice number switch, locked duties, DO-NOT warnings).
- Scout is an optional closer — include it (or "Scout?") when analytics/reporting pain justifies it; plenty of flows end on Reporting or Driver app.
- Respect the AE's agenda timing (time-box if tight: "HARD STOP AT...") and any DM asks (e.g., "add analytics", "do AI Chat after Voice").
- Consider the alternative skeletons (persona-blocked, journey-stage, RFP-tagged) when the audience or an RFP calls for them.

### Step 4 — Write the Apple Note and summarize

FORMATTING — critical: Apple Notes collapses plain text with newlines into one unreadable block (the first line becomes the title and everything merges). Never write the note as plain text. Write the body as Apple Notes HTML and set it via AppleScript (osascript tool), e.g. `tell application "Notes" to set body of note id "<id>" to "<html>"` for updates, or `make new note with properties {body:"<html>"}` for new notes. HTML conventions matching Oskar's notes: `<div><h1>Title</h1></div>` first, one `<div>` per line, `<div><br></div>` for blank lines, `<ul class="Apple-dash-list"><li>` for dashed lists, `<b>` for key names/topics, `<i>` for callout talking points, escape `>` as `&gt;`. After writing, read the note back (or list notes): if its name contains more than the intended title, the formatting collapsed — rewrite via AppleScript.

If Apple Notes or the osascript tool is unavailable or errors out, don't stall or drop the deliverable: write the same note as a markdown file instead, hand Oskar the file, and tell him plainly that it couldn't be written to Notes.

The header (deal context at top) must be scannable, never a prose paragraph: one short `<div>` line for date/time/agenda, one for the AE's asks, bold one-liners for the headline pains, then an `Apple-dash-list` for the agency facts.

Create an Apple Note titled `[Agency] [Type label] Demo [Month Day]` using Oskar's type labels (e.g. "Clovis AI Demo June 16", "STS FR Demo June 9", "Clallam EAM June 5", "Cedar Rapids Eligibility April 10", "UVA Resolve Feb 24", "Helena Capital May 22 PTT"; plain "[Agency] Demo [Date]" for DR/paratransit platform demos). If a note for this demo already exists, update it instead — merge, don't overwrite his content. Use the note structure from the playbook's "Note anatomy" section.

Then give a short chat summary: the key context found (deal, deadline pressure, attendees who matter), the flow itself, and source links (Slack permalinks, Drive files). Offer to draft a DM to the AE for feedback — Oskar usually sanity-checks his flow with the AE before the demo. If the flow has a "To setup:" block, also offer to execute the rigging via showtime's create-simulation or spare-platform's setup-* skills.

## Guardrails

- Never invent agency facts (call volumes, fleet sizes, current vendors). If a number isn't in a source, turn it into an inline question on the relevant segment instead.
- Honesty on product: keep roadmap-vs-today distinctions from the playbook callouts (e.g., offline mode is "under active product hardening" — don't promise it shipped; AI Chat handles smaller messages only; FR driver app via PDF/video).
- The note is for Oskar's eyes mid-demo. Short lines win. No paragraphs, no markdown headers inside the note body beyond his usual labels (FLOW:, Win themes:, Call outs:, Intros:, Questions:, To setup:).
