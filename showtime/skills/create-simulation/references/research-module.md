# Research Module — Agency Lookup

When the SE doesn't have specs for the test-only org's missing fleets/services/zones, the create-simulation skill can research the agency from public sources and propose a configuration. This document describes the workflow.

## Goal

Given an agency name (e.g., "Whitehorse Transit", "Hillsborough Area Regional Transit (HART)"), produce a config proposal the SE can confirm or reject:

```
Found Whitehorse Transit:
  - Service area: Whitehorse, Yukon (~25,000 population)
  - Service modes: Fixed route + paratransit
  - Hours: Mon-Sat 6am-9pm, Sun 9am-6pm
  - GTFS feed: https://www.whitehorse.ca/transit/gtfs.zip (last updated 2026-03-15)
  - Estimated fleet size: ~12 vehicles (from GTFS shapes + service spans)

Proposed configuration:
  - Fleet: "Whitehorse Demand Response" (12 vehicles, depot at city hall)
  - Service: "Whitehorse Paratransit" (6am-9pm Mon-Sat, 9am-6pm Sun)
  - Zone: imported from GTFS route shapes, 2km buffer

Create these via `org_client.create_fleet()`, `org_client.create_service()`, org_client.create_zone()?
```

## Research order

1. **Agency website lookup** — search the open web for the agency's name + "transit" or "paratransit." Look for:
   - About / Service Overview pages
   - Hours of operation
   - Service area description
   - Fleet size if disclosed
   - Vehicle types

2. **GTFS feed discovery** — every transit agency that publishes data has a GTFS feed. Find it via:
   - Direct search: `<agency name> GTFS`
   - Cross-reference: transit.land (`https://transit.land/`), transitfeeds.com (now MobilityData catalog at https://database.mobilitydata.org/)
   - Some agencies publish at fixed paths: `<agency-domain>/gtfs.zip`, `<agency-domain>/gtfs/google_transit.zip`

3. **Demographic context** — for the demo to feel plausible, match service density to population. Use:
   - U.S. Census ACS / Canadian StatsCan for population
   - The bundled `county_demographic_projections_ssp2.csv` from the se-roi-report skill (3,221 U.S. counties)
   - Ballpark: 10K population → 2-4 vehicles, 25K → 8-12, 100K → 30-50

4. **Sister-agency comparison** — if the target is small or obscure, find a similar-sized agency that's better-documented and use it as a template, with the SE's confirmation.

## Output: structured proposal

Write a YAML file in the session's working directory:

```yaml
agency:
  name: Whitehorse Transit
  jurisdiction: City of Whitehorse, Yukon
  population: 28000
  servicesOffered: [demandResponse, paratransit]

proposedFleets:
  - name: Whitehorse Demand Response
    vehicleCount: 12
    vehicleTypes: [cutaway, van]
    depot:
      address: "2121 2nd Ave, Whitehorse, YT"
      lat: 60.7211
      lng: -135.0568

proposedServices:
  - name: Whitehorse Paratransit
    type: demandResponse
    hours:
      monday: { start: "06:00", end: "21:00" }
      # ...
    accessibilityFeatures: [wheelchair, walker, oxygenTank, serviceAnimal]

proposedZones:
  source: gtfs
  feedUrl: https://www.whitehorse.ca/transit/gtfs.zip
  bufferMeters: 2000

confidence:
  fleet: medium    # web research, no direct disclosure
  service: high    # confirmed from agency website
  zone: high       # GTFS feed found and parsed
  hours: high      # listed on agency website

sources:
  - https://www.whitehorse.ca/transit
  - https://transit.land/operators/o-c2bdq-whitehorsetransit
```

Show this to the SE before doing anything. Get explicit confirmation per section ("zones look right? yes / no / modify"). Then chain into the appropriate `org_client` create methods with the confirmed values.

## What to NOT do

- **Don't auto-create.** Always show the proposal first. The SE may know things the research didn't surface (e.g., "no, this agency contracts the paratransit out — they don't run it themselves").
- **Don't guess on hours.** If the website doesn't list hours clearly, mark `confidence: low` and ask the SE.
- **Don't pull stale GTFS data.** Check the feed's `feed_info.txt` for the last-updated date. If it's > 6 months old, the agency may have changed service since.
- **Don't fabricate fleet sizes.** If you can't find a number, mark it `null` and ask. A made-up "20 vehicles" looks fine in a demo and looks horrible to a CFO who knows the real number.

## Scope and limitations

- **U.S./Canadian agencies primarily.** GTFS coverage is best in North America; coverage drops elsewhere. For agencies outside that footprint, lean more heavily on the agency website and ask the SE to fill gaps.
- **Demand response only.** Fixed-route GTFS is well-defined; demand-response service zones are less standardized. The buffer-around-route-shapes heuristic gets you close but doesn't capture flex zones precisely.
- **No personal data.** Don't scrape anything that looks like rider information. Aggregate counts only.

## Implementation hooks

The web-research and GTFS-parsing logic lives in `lib/research.py` (TODO for v0.2). For v0.1, the skill itself coordinates the research steps using its own search/fetch tools and the existing `org_client.create_zone()` skill for the actual zone import.
