# Oskar's Demo Playbook

Distilled from ~70 work notes, Nov 2025 – June 2026 (full demo-prep notes plus product-area, discovery, setup, and debrief notes). Agencies covered include: YVEDDI, OSU, South Central, WTA/Whatcom, Onslow, TriCap, Community Development, Wells County, CARTS, MARTY, STS, BRTA, JCT, SEAT, Whitehorse, Clallam, Petersburg, Saugatuck, Monterey, Hawai'i County, Helena Capital, Clovis, TriDelt, Cedar Rapids, UVA, GoTriangle, MiWay, Citybus, VIA Mobility, Harris County, CDTA, GRITS, SMART, Hunterdon, ACC, MCEDD, COAST, I Ride, Chapel Hill, Van Buren, Brockville, Prokel, MST, RCT, Albany, Saskatoon, Harrisburg, SunTran, Nisga, JTA, Alabama, ATL, SWITA, Skagit, Squamish, Greenway, Bluegrass, Singing River, TMA, Connect Douglas, WRTD.

## Conventions (snapshot values — verify before use)

Point-in-time values pulled from Oskar's notes and environment. Confirm each still exists/resolves before relying on it live:

- **Slack #presales channel ID**: `C05SDLCB8BH` — if it returns nothing, search channels for "presales"
- **EAM demo asset**: vehicle 4938
- **Resolve known-good cases**: COM-14 (Spare Platform Demo), COM-001 (SE Demo Org 1)
- **Playbook window**: Nov 2025 – June 2026 — the era the source notes were distilled from, not an expiry date; the patterns hold until the notes say otherwise

## Demo-type labels

Oskar labels demo types in note titles and shorthand: **EAM** (maintenance/asset management), **FR** or "Fixed Route", **AI** (AI Voice/Chat), **PTT**, **Eligibility**, **Resolve**, **EAM/Resolve** for combos, plain "[Agency] Demo" for demand-response/paratransit platform demos, **Multimodal**, **NEMT**. Use these same labels when detecting the demo type and when titling new notes (e.g. "Clallam EAM June 5", "STS FR Demo June 9", "Clovis AI Demo June 16", "Helena Capital May 22 PTT", "Cedar Rapids Eligibility April 10", "UVA Resolve Feb 24").

## Note anatomy (typical order)

```
[Title: [Agency] [Type label] Demo [Month Day]]

deal context / pains at top — short lines, often ALL CAPS for the big ones
(optional) WHAT WE HEARD: / Current: — discovery pain dump

Win themes: / Themes: — 2-4 words (consolidation, no siloes, accuracy, ease of use)

(optional) To setup: — pre-demo rigging checklist (org name, demo data IDs,
  feature flags, phone numbers, DO-NOT warnings)

FLOW: — ordered segments, one per line, parenthetical callouts;
  questions inline with their segment ("segment -> question" or "Ask about ...");
  "Pause" as an explicit beat where he stops to ask;
  attendee names in bold after segments they own;
  "?" suffix = stretch segment, show only if time allows

Call outs: — **Topic** — *agreed talking point* (integrations, roadmap, risky items)

Intros: — AT THE BOTTOM. Name - role one-liners; bold the vocal/main people;
  sometimes per-person hot buttons in parens
```

Style invariants:
- Terse one-line segments; parentheticals carry the talking point or pain-tieback ("Service config (editing a zone) -> friction with via").
- Questions are NEVER in a "QUESTION:" labeled block. They live inline with the segment ("->" arrow or trailing "Ask about ..."), as a plural "Questions:" header, or as ALL-CAPS probe bursts ("ANY BAD INPUTS? OVERDUE?").
- Named-champion tiebacks for scripted questions: "Heard from Jeff regarding commingling... can you speak to that?" / "I heard from Karl that asset history mattered to you...".
- Time-boxing when agenda is tight: "6 min intro / 5 min slidedeck / 15 MIN REMAINING", "HARD STOP AT 12PM".
- Honesty discipline: roadmap-y items get "speak to it, don't show"; fragile live pieces get a recording/video/PDF fallback noted in the flow.

## Demand Response / Paratransit (the default spine)

```
Orient (one system, no siloes, cloud; 24/7/365 support + 99.9% uptime + named humans: AM, PSM, LM)
Live Map + Google Maps (live traffic) + offline mode -> ask about rural trips
Time travel + interruptions (+ pause for manual-routing shops; time travel -> "do riders call wondering where their ride is?")
Live Requests (visibility; filter for lates -> reschedule manually or let system optimize)
Service config (booking windows, algorithm sliders, commingle, zone edit live, overbooking, anti-abuse)
Rider profile (+ membership + eligibility disco; funding sources)
Book a ride (optimization + alg tuning; google autocomplete; same-day; book return leg; batching/group trips; payment methods/wallet)
Manual override / manual reconciliation
Recurring / subscription trips (auto-manifesting; trip imports for brokers)
Requests page (edit/cancel after the fact — RideCo differentiator: edit after acceptance)
Rider app (call deflection; web booking)
AI Voice? (only if call-volume pain — ask volume/wait time first)
Driver app (login > inspection > navigate > message dispatch > no-show > payment > drop-off; task list, voice guidance, nudges; mileage fat-finger prevention; often a recording)
Analytics (NTD explicitly; one export for NTD; emailed weekly reports; SQL/JSON for IT crowds)
Scout (optional closer — earns its slot via champion quotes: "would get me sold")
```

Orient is for full evaluations; short capability-teaser calls skip it. Scout, when present, is last or second-to-last; many flows end on Reporting or Driver app with no Scout.

Incumbent pain bank: Trapeze (outdated, on-prem, "very robotic, always talk about the cost", optimization distrust), Ecolane, Routematch (UNRELIABLE DISPATCH TO DRIVER / DISAPPEARING TRIPS / DIFFICULTY REPORTING), Via (the recurring competitive threat — "6-week wait" support story, "we'll just run it for you" pitch; frame segments against the incumbent friction), RideCo (can't edit accepted trips), ITCurves, EZ Rider, TripMaster, Novus, TripSpark, Moovit, Transtrack.

Trust/credibility material when reliability is the pain: GCP multi-zone, Aiven PostgreSQL WAL streaming, 14+ day cross-region encrypted backups, Driver Backup app, statuspage + urgent escalation.

## Fixed Route (FR)

Framing analogy first: route planning = service setup, rostering = scheduling, live operations = live maps. Win themes: self-serve reports, disconnected systems, inaccurate reports.

```
Orient (one system, no siloes, cloud)
Live Ops + incident with vehicle (click vehicle: status colors, speed, load, APC boarding/alighting per stop, missed-stop flags; edit counts, mark missed, move trip to new/relief block, interline, tag)
Adjustments (detours — road closures, street festivals; activate pre-built or create new)
Live schedule
Route planning (timetables; stops + routes on network map; long name internal / short name external)
Scheduling (drag-and-drop assignments; work rules)
Run cutting / schedule optimization
Exporting (GTFS + GTFS-RT — Spare becomes source of truth; changes auto-update in Google Maps)
Driver app (PDF / video — not in stores, no APK; honest)
Rider app / web booking
Analytics (NTD) + Scout
```

Standing FR callouts: offline/rural connectivity ("offline resilience for core driver workflows, sync on reconnect — under active product hardening"); headsigns (Aesys/Hanover via GTFS-RT passthrough — confirm hardware consumes GTFS-RT independently); APC (in talks with providers — confirm theirs, e.g. IRIS); AVL ("can't really show vehicles on the map, but can talk to it" when org isn't set up); competitors that beat us on single features: Swiftly, Optibus, Hastus. Deviated fixed route = deliberately light touch. Setup recipe: GTFS from Transitland > Data management import > "Coral springs is a good example to copy".

## AI (Voice / Chat)

Placement: late-flow in platform demos (after Rider app, before Driver app), never opens. In dedicated AI demos (Clovis, TriDelt) it IS the flow:

```
Questions first: What languages do callers use? Who answers? After hours / staff out?
  Current hold time? Dropped calls? Call centre hours?

Call (live, end-to-end — routine calls, zero agent involvement):
- Ask about service (e.g. are vehicles wheelchair accessible)
- Ask to book a ride
- Where is my ride (ETA)
- Cancel ride
(also seen: FAQ, checking wallet balance)
Multilingual (demo Spanish; other languages -> roadmap, be honest)
AI Chat (same task via chat — rides along with Voice, never standalone; honest: smaller messages only)
Rider profile > Call Recording (call logged on rider, transcript + recording — oversight)
Analytics (call centre metrics: handling rate, volumes, hold time)
```

Position AI Voice as a channel, not a product. Live AI Voice needs rigging (switch to demo number, verify morning-of); recordings/slides are the accepted fallback. Tie-ins: Resolve cases raised via AI Voice arrive transcribed; AI dispatcher no-show flow exists (needs static driver shift + dragAndDropRematching).

## EAM

```
Orient (PSM + AM + 24/7/365 support; built with municipalities in mind for counties)
Dashboard (PM stability + vehicle status; "if you had to pull a report right now, what would that look like?")
Pre-trip / DVIR on driver or Maintain app (odometer fat-finger; image + comment; fail an item)
Issue creation (instant, real-time web<->mobile sync — "someone on a computer sees that issue immediately"; "what happens if [mechanic] is sick?" / current feedback loop?)
Issues page: supersearch, triage > convert/link to WO (one click) + parts (side window)
Inventory + parts request flow + POs
Maintenance page: service reminders (overdue), PM schedule / custom service programs + PM tasks, EAM calendar
Maintain app: orient, scan barcode > add to WO, AI in WO
Asset list (status + facility/non-vehicle assets — shelters, amenities, labor hours)
Single asset page (hierarchy, activity log, fault codes, lifecycle/depreciation, full history "creation to disposition", WOs)
Fuel tracking / fuel import
Scout
Integrations (can come after Scout: AssetWorks open API, Geotab — "Geotab is movement, we are the maintenance; fault codes from Geotab create issues")
```

Scripted discovery-before-feature with literal Pause beats: every major segment preceded by a current-state question, ending "anything else you want to see? — pass it back". Cross-sell: Resolve maintenance-request portal > issue in EAM; share drivers/vehicles/riders across Ops + FR > share assets in EAM. Demo asset: vehicle 4938 (snapshot value — see Conventions). Current-tech bank: AssetWorks, RTA (IT frustration), Fleetnet, FuelMaster/EJ Ward/Syntec, Avail, Tyler Tech, Zonar, NAPA, Paper DVIRs.

## Eligibility

```
Orient
Eligibility overview / dashboard (statuses; automations! follow-ups; overdue)
Case Intelligence (AI scan of application — "no need for double inputting")
Activity (log)
Forms (digitization — "Spare handles it all"; status changes drive automation)
Letters (+ recertification expiry automation)
Memberships — THE BRIDGE to operations/booking (eligibility type + expiration; conditional eligibility via groups: distance conditions, travel-trained, per-rider walk distance)
Automation
Rider Eligibility Portal (web portal + Open API)
```

Strategy doctrine: lead with eligibility as the cost lever — "they can't control paratransit costs without controlling the front door"; push for numbers live (apps/month, team size, overdue, bad inputs, riders slipped through). Current state is always paper: PDF applications in the mail, physician forms, Excel tracking, 7-page paper apps. Ask: "what does the current flow look like from application to booking a ride?"

## Resolve

```
Layout overview (status + activity + timeline)
Incident types / filter by source / program
Open known-good case — COM-14 (Spare Platform Demo) or COM-001 (SE Demo Org 1) (snapshot values — see Conventions)
Activity feed + initial report
Case intelligence (duplicate detection, suggested tags, review of driver + fleet + request)
Linked request — "all of this data links directly to operations" (THE differentiator)
Entry points: create case from past request; via AI Voice (arrives transcribed); outside form/web/QR (endpoint can be location-locked; email links rider; lite profile auto-created)
Case with deadline (SLA timers, alerts; ADA / Title VI / NTD categorization)
RBAC (contractor access)
Resolve dashboard
(path to EAM linkage — service requests / work orders)
```

Why agencies care: SharePoint losing notification support, inaccessible legacy complaint DBs (Hastus, AS400), 5-day/10-day SLA goals, manual Google-Sheets-per-program logging, under-reporting from limited intake channels.

## Multimodal / Open Fleet / NEMT

Multimodal: rider-app-led and deliberately narrow — "JUST MOBILE APP": rider app (use the multimodal QA org), fav locations, book a trip, highlight modes, multi-leg directions with walking between; accuracy comes from GTFS; personalize the demo rider to an attendee's name. Open fleet/providers: service config > fleets/multi-providers, NDSP questions, iCabbi/TNC dispatch, brokering (Uber comes up). NEMT: funding sources on rider/booking, fare rules, billing rules ("nursing home, 3 wheelchair clients — billing rule is 1 wheelchair; mileage rate"), MCO/MTM trip imports (EDI), taxi subcontracting questions; language adaptation: "call them patients". Competitor: Via, MJM (sometimes a non-negotiable integration).

## PTT / driver comms

Full matrix, then "everything logged": dispatch>driver message (unified view, context) + PTT mid-trip; broadcast message + PTT to all; driver>dispatch message + PTT; emergency alarm.

## Alternative skeletons

- Persona-blocked flow: "Reservationist/Dispatcher: / Riders: / Drivers:" sections.
- Journey-stage flow: "BECOMING ELIGIBLE / AFTER ELIGIBLE + OPERATIONAL EFFICIENCY / POST BOOKING / RIDER FACING / REPORTING".
- RFP-tagged flow: each segment tagged to requirement numbers ("Live map. 2b, 2c... Driver app. 2d").
Use these when the audience or an RFP demands it; otherwise the linear spine.

## Mixed / multi-product demos

Sequence blocks by the AE's narrative priority; trim to agenda minutes (20-min demo fits ~5 segments). Common pairings: DR + AI Voice, AI + Resolve, EAM + Resolve, DR + FR ("one platform"), Eligibility + DR (memberships as the bridge). "?" suffix marks stretch segments.

## Setup checklist genre

Prep notes often need a "To setup:" block: target org (SE DEMO ORG 1, SIM CITY, Spare Platform Demo, Rider App QA Org multimodal), demo data (rider, vehicle 4938, case COM-14, addresses, phone numbers — snapshot values, see Conventions), feature/number switches for AI Voice, location spoofing, locked duties, wallet balances, and DO-NOT warnings (e.g. "DO NOT USE OSKAR DRIVER"). Include one when the flow depends on rigging.
