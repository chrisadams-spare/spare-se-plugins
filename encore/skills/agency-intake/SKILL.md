---
name: agency-intake
description: Friendly guided intake to gather everything needed for a transit prospect's ROI analysis. Use when the user says "start an ROI for [agency]", "I'm working on [prospect]", "set up an analysis for [city]", "let's prep for the [agency] meeting", "build a profile for [name]". Walks anyone (SE, AE, BDR) through agency lookup, automatic NTD data pull, operational details, and strategic context. Saves a YAML profile and hands off to roi-quick or roi-detailed. Designed so a first-time user can produce an ROI without prior Spare knowledge.
---

# Agency Intake

The friendly front door for an ROI analysis. This skill walks the user through everything needed to produce a ROI report - in plain language, with progress updates throughout, no Spare-internal jargon. The goal: anyone in the org (SE, AE, BDR, exec) can complete an intake and hand off a clean profile to encore's calculation engine.

## Tone and style

This skill is the most user-facing thing in encore. Lead with that:

- **Plain language**, not jargon. "How many trips does the agency provide per year?" not "Annual unlinked passenger trips (UPT)?"
- **Show progress** at every step: "Step 2 of 5: Looking up NTD data..."
- **Narrate what the system is doing**: "Searching the FTA's National Transit Database for Whitehorse Transit..." then "Found! 180,000 annual trips, 65,000 vehicle hours."
- **Sensible defaults** so users can press through unknowns: "If you don't know, just press skip - I'll use NTD averages."
- **Running summary** at the end of each phase: "Got it. So far: Whitehorse Transit, paratransit-only, 180K trips/yr, $95/vehicle hour."
- **Never blame the user** for missing info. If something can't be found, say "no public data for this agency, so I'll ask you for it" - not "you need to provide..."

The user shouldn't feel like they're filling out a form. They should feel like a colleague is walking them through it.

## The flow (5 steps + handoff)

### Step 1 of 5 - Welcome and identify the agency

Start with a brief warm greeting:

> Hi! Let's build an ROI analysis. First - which transit agency are we analyzing? You can give me the agency name, the city/region, or the prospect's preferred name. Examples: "Whitehorse Transit", "the Tampa paratransit RFP", "DART".

The user types whatever's natural. Capture the freeform string.

### Step 2 of 5 - Look up NTD data automatically

Narrate progress. Don't make the user wait silently while the lookup happens:

> Step 2 of 5 - Looking up [agency] in the National Transit Database...
>
> [progress: "Searching FTA's most recent annual data..."]

Implementation:

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from ntd import lookup_agency

agency_record = lookup_agency(agency_query)
```

Three outcomes:

**Found in fresh FTA data:**

> ✓ Found Whitehorse Transit (NTD ID 9001) in FTA's 2024 annual data. Pulling their numbers...
>
> What we know about them:
> - Service area: Whitehorse, YT
> - Service types: paratransit
> - Annual trips: 180,000
> - Annual vehicle hours: 65,000
>
> Look right? Anything you'd correct? (You can say "looks good", "fix the trip count", or "different agency entirely".)

**Found in historical bundled data (FTA fetch failed or no record):**

> Couldn't reach FTA's live database right now, but I have Whitehorse Transit in my historical snapshot from 2024.
>
> [same summary as above]
>
> The numbers might be a year or two out of date - say so if you have something more recent.

**Not found at all:**

> I don't have Whitehorse Transit in either FTA or my historical data. That's normal for smaller agencies that don't report to NTD. No problem - I'll just ask you for the basics.

### Step 3 of 5 - Confirm operational baseline

This is the agency's current state. Either confirm what NTD said or ask if not found.

Things to capture (with friendly framing):

- **Annual trips** (NTD: "annual unlinked passenger trips" / annual_ridership)
  > "About how many trips does this agency provide per year? NTD says 180,000 - sound right?"
- **Annual vehicle hours**
  > "Total vehicle hours per year - how long their vehicles are in service? NTD says 65,000."
- **Annual call volume** (NTD doesn't always have this)
  > "Roughly how many phone calls do their dispatchers/customer service handle per year? If you don't know, I'll estimate ~7 calls per trip - good for paratransit, low for microtransit-heavy agencies."
- **Cost per vehicle hour** ($95 default)
  > "What does it cost them to run a vehicle for an hour? Industry default is $95 - includes driver wages, fuel, maintenance, dispatch overhead. Higher for unionized agencies, lower for rural ones."
- **Cost per call** ($5 default)
  > "Cost per phone call to their call center? Default $5 - covers labor, infrastructure, average handle time."
- **Service types**
  > "What service types do they run? Pick all that apply: paratransit, microtransit, fixed_route. (Most prospects are paratransit-only or paratransit + microtransit.)"

### Step 4 of 5 - Strategic context

What does the agency care about? This shapes the narrative around the ROI numbers.

> Now the part that makes this a real conversation, not just a calculation. What are this agency's top priorities right now? Some examples:
>
> - "Improve OTP from 88% to 92%"
> - "Reduce cost per trip"
> - "Replace aging Trapeze platform"
> - "Cut call center overflow during peaks"
>
> Just list the top 3 if you know them. Skip if you don't.

Capture as a free-form list. Optional - don't block if user skips.

Also ask:

> Is there anyone we're competing against? (Trapeze, RouteMatch, Ecolane, internal builds, etc.) Knowing helps shape the comparison angle in the report.

### Step 5 of 5 - Save profile and hand off

Persist everything:

```python
import yaml
from pathlib import Path

profile = {
    "agency": {
        "name": agency_name,
        "ntd_id": ntd_id,
        "city": city,
        "state": state,
        "service_types": service_types,
    },
    "operational": {
        "annual_ridership": annual_ridership,
        "annual_vehicle_hours": annual_vehicle_hours,
        "annual_call_volume": annual_call_volume,
        "cost_per_vehicle_hour": cost_per_vehicle_hour,
        "cost_per_call": cost_per_call,
    },
    "strategic": {
        "top_priorities": top_priorities,
        "competitor": competitor,
    },
    "metadata": {
        "intake_completed_at": "<isoformat>",
        "ntd_source": ntd_source,  # "fta_live" | "bundled" | "manual"
        "intake_user": "<user>",
    },
}

slug = agency_name.lower().replace(" ", "-")
profile_path = Path.home() / ".encore" / "prospects" / f"{slug}.yaml"
profile_path.parent.mkdir(parents=True, exist_ok=True)
profile_path.write_text(yaml.dump(profile, sort_keys=False))
```

Then narrate the hand-off:

> All set! I've saved the profile for Whitehorse Transit at `~/.encore/prospects/whitehorse-transit.yaml`.
>
> Quick summary:
> - 180,000 trips/year, 65,000 vehicle hours/year, ~1.25M calls/year (estimated)
> - Paratransit-only, $95/vehicle hour, $5/call
> - Top priorities: OTP improvement, replacing Trapeze
>
> What's next?
>
> 1. **Quick ROI** - I'll run the standard calculation (Conservative/Midpoint/Optimistic scenarios) right now and show you the headline numbers in chat. ~3 seconds.
> 2. **Detailed ROI** - if you have CSV data from the agency (trip exports, driver schedules), I can run the more accurate analysis. Drag the file into chat when ready.
> 3. **Just save and exit** - profile is on disk; you can come back later and run any analysis against it.

Default to (1). It's fast and gives the user immediate signal that everything works.

## Building on the saved profile

Once the YAML profile exists, every other encore skill should READ FROM IT instead of asking the user again. So `roi-quick`'s flow becomes:

```python
import yaml
from pathlib import Path

profile_path = Path.home() / ".encore" / "prospects" / f"{slug}.yaml"
if profile_path.exists():
    profile = yaml.safe_load(profile_path.read_text())
    # Use profile['operational']['annual_ridership'] etc. directly
    # Don't re-prompt the user - they already gave us this.
```

Same for `roi-detailed` and `download-report`. The intake is the source of truth; everything else consumes it.

## Updating an existing profile

If the user invokes intake for an agency we already have:

> I have an existing profile for Whitehorse Transit from 3 days ago. Want to:
>
> 1. Use it as-is (recommended if nothing's changed)
> 2. Update specific fields (you tell me what)
> 3. Start fresh (discard old, redo intake)

Default to (1). Most intakes are "I forgot whether I did this for prospect X" - the answer is "yes, you did."

## Failure modes and how to handle them

- **NTD live fetch fails** - silently fall back to bundled. Tell the user "I couldn't reach FTA right now, using my saved snapshot instead" - reassuring, not scary.
- **Agency not in NTD at all** - common for smaller / non-US / private agencies. Just ask the user for the basics directly. Don't make it feel like a failure.
- **User stalls on a question** - offer "skip this and use the default." Never block.
- **User changes mind mid-intake** - support back-tracking. "Actually, I meant City of Whitehorse not Whitehorse Transit" should restart the lookup, not start the entire flow over.

## What this skill does NOT do

- Run the actual ROI calculation. That's roi-quick / roi-detailed - this skill just gathers inputs.
- Validate against external truth (NTD discrepancies are surfaced but not adjudicated). The user owns "is this number right for this prospect."
- Generate the PDF. download-report does that.
- Compare scenarios. tune-assumptions handles overrides.

## Why this skill exists

Without intake, the SE has to remember what to ask the prospect, juggle their notes across sessions, and re-enter the same data into multiple skills. With intake, there's one canonical YAML per prospect, gathered conversationally, and every other skill builds on it.

The user-friendliness is the product. If a first-time user can't complete an intake without hitting Slack to ask for help, the skill failed.
