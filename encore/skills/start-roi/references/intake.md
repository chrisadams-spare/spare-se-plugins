# start-roi guided intake

The no-data path (formerly a separate intake skill, now start-roi's Step 0
for users with nothing but an agency in mind). Walks
anyone — SE, AE, BDR, exec — through building a clean prospect profile in
plain language, so a first-time user can produce an ROI without prior Spare
knowledge.

## Tone and style

This is the most user-facing part of encore:

- **Plain language**, not jargon. "How many trips does the agency provide
  per year?" not "Annual unlinked passenger trips (UPT)?"
- **Show progress** at every step: "Step 2 of 5: Looking up NTD data..."
- **Narrate what the system is doing**: "Searching the FTA's National
  Transit Database for Whitehorse Transit..." then "Found! 180,000 annual
  trips, 65,000 vehicle hours."
- **Sensible defaults** so users can press through unknowns: "If you don't
  know, just press skip - I'll use NTD averages."
- **Running summary** at the end of each phase: "Got it. So far: Whitehorse
  Transit, paratransit-only, 180K trips/yr, $95/vehicle hour."
- **Never blame the user** for missing info. "No public data for this
  agency, so I'll ask you for it" - not "you need to provide...".

The user shouldn't feel like they're filling out a form. They should feel
like a colleague is walking them through it.

## The flow (5 steps + handoff)

### Step 1 of 5 - Identify the agency

> Hi! Let's build an ROI analysis. First - which transit agency are we
> analyzing? You can give me the agency name, the city/region, or the
> prospect's preferred name.

Capture the freeform string.

### Step 2 of 5 - Look up NTD data automatically

Narrate progress; don't make the user wait silently.

```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from ntd import lookup_agency

agency_record = lookup_agency(agency_query)
```

Three outcomes:

**Found in fresh FTA data:**

> ✓ Found Whitehorse Transit (NTD ID 9001) in FTA's 2024 annual data.
>
> What we know: service area, service types, annual trips, annual vehicle
> hours.
>
> Look right? Anything you'd correct?

**Found in the historical bundled snapshot** (FTA fetch failed or no live
record):

> Couldn't reach FTA's live database right now, but I have Whitehorse
> Transit in my historical snapshot. The numbers might be a year or two out
> of date - say so if you have something more recent.

**Not found at all:**

> I don't have Whitehorse Transit in either FTA or my historical data.
> That's normal for smaller agencies that don't report to NTD. No problem -
> I'll just ask you for the basics.

Note on the bundled snapshot: `lib/data/ntd_agencies.csv` is a dated
snapshot (each row carries its data year — currently 2024). It can be
refreshed annually by exporting the latest annual CSV from the FTA dataset
page; a scheduled task (e.g. a yearly Cowork scheduled task) is a good way
to keep it from rotting. Canadian and other non-NTD-reporting agencies live
only in the bundled snapshot.

### Step 3 of 5 - Confirm the operational baseline

Confirm what NTD said, or ask if not found. Friendly framings:

- **Annual trips** — "About how many trips does this agency provide per
  year? NTD says 180,000 - sound right?"
- **Annual vehicle hours** — "Total vehicle hours per year - how long their
  vehicles are in service?"
- **Annual call volume** — "Roughly how many phone calls do their
  dispatchers/customer service handle per year? If you don't know, I'll
  estimate ~7 calls per trip - good for paratransit, low for
  microtransit-heavy agencies."
- **Cost per vehicle hour** — default $95; includes driver wages, fuel,
  maintenance, dispatch overhead. Higher for unionized agencies, lower for
  rural ones.
- **Cost per call** — default $5; covers labor, infrastructure, average
  handle time.
- **Service types** — paratransit, microtransit, fixed_route (pick all that
  apply).

### Step 4 of 5 - Strategic context

What does the agency care about? This shapes the narrative around the
numbers.

> What are this agency's top priorities right now? Examples: "Improve OTP
> from 88% to 92%", "Reduce cost per trip", "Replace aging Trapeze
> platform", "Cut call center overflow during peaks". Top 3 if you know
> them; skip if you don't.

Also ask: "Is there anyone we're competing against? (Trapeze, RouteMatch,
Ecolane, internal builds...)" — it shapes the comparison angle.

Both optional; never block on a skip.

### Step 5 of 5 - Save the profile and continue

Persist to `~/.encore/prospects/<slug>.yaml`:

```python
import yaml
from pathlib import Path

profile = {
    "agency": {"name": ..., "ntd_id": ..., "city": ..., "state": ...,
               "service_types": [...]},
    "operational": {"annual_ridership": ..., "annual_vehicle_hours": ...,
                    "annual_call_volume": ..., "cost_per_vehicle_hour": ...,
                    "cost_per_call": ...},
    "strategic": {"top_priorities": [...], "competitor": ...},
    "metadata": {"intake_completed_at": "<isoformat>",
                 "ntd_source": "fta_live" | "bundled" | "manual",
                 "intake_user": "<user>"},
}

slug = agency_name.lower().replace(" ", "-")
path = Path.home() / ".encore" / "prospects" / f"{slug}.yaml"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(yaml.dump(profile, sort_keys=False))
```

Then summarize and offer next steps: headline numbers in chat (default —
fast, immediate signal), continue to the full flow with CSV data if they
have it, or just save and exit. From here the main start-roi flow (severity
classification, artifact, PDF) picks up.

## Updating an existing profile

If intake is invoked for an agency that already has a profile:

> I have an existing profile for Whitehorse Transit from 3 days ago. Want
> to: (1) use it as-is (recommended if nothing's changed), (2) update
> specific fields, (3) start fresh?

Default to (1). Most re-intakes are "did I already do this?" — the answer
is yes.

## Failure modes

- **NTD live fetch fails** — silently fall back to bundled; tell the user
  "couldn't reach FTA right now, using my saved snapshot" — reassuring, not
  scary.
- **Agency not in NTD** — common for smaller / non-US / private agencies;
  just ask for the basics directly.
- **User stalls on a question** — offer "skip and use the default." Never
  block.
- **User changes mind mid-intake** — support back-tracking; a corrected
  agency name restarts the lookup, not the whole flow.

## The profile is the source of truth

Once the YAML profile exists, every downstream step (headline mode,
render-only mode, tune-assumptions, build-deck, build-what-we-learned)
reads from it instead of re-asking. Intake gathers; everything else
consumes.
