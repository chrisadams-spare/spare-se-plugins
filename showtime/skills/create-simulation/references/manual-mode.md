# Manual-Mode Configuration

When the SE picks `mode: manual` for a service or fleet simulation, showtime walks through the per-mode questions below. Defaults are listed; ask the SE only when they care about overriding.

## Service simulation (manual)

| Field | Default | When to ask |
|---|---|---|
| `simulationServiceId` | — | Always (pick from existing services in the org) |
| `nextAvailableRequestsPerDay` | 0 | If the SE wants ASAP-style demand |
| `leaveAtRequestsPerDay` | 75 | Default trip type for most paratransit demos |
| `arriveByRequestsPerDay` | 25 | Default for medical-appointment-style demand |
| `requestsDistribution` | HART curve (peak ~10am, ~3pm) | Override for unusual demand profiles (e.g., commuter peak only) |
| `misbookingsPercentage` | 0 | If the SE wants to demo error-handling workflows |
| `cancellationsPercentageNoShow` | 10 | Rarely override |
| `cancellationsPercentageSameDay` | 10 | Rarely override |
| `cancellationsPercentageEarly` | 10 | Rarely override |
| `fastBoardingTimePercentage` | 10 | Rarely override |
| `slowBoardingTimePercentage` | 10 | Rarely override |
| `requestAccessibilityFeatureDistribution` | `[]` | If the demo features mobility-aid handling — typical mix: 1% wheelchair, 1% walker, 1% oxygen, 1% service animal |
| `enableOverrides` | `false` | Set `true` if showing override-driven scheduling |

### Daily trip volume guidance

The SE typically thinks in "trips per day," not in the three-way split. Help by suggesting allocations:

- **Pure demand-response (Whitehorse-style):** 25/60/15 across nextAvailable / leaveAt / arriveBy
- **Heavy paratransit:** 0/75/25 (no nextAvailable; mostly scheduled in advance)
- **Microtransit (FLEX):** 75/20/5 (mostly nextAvailable)

Multiply the SE's "I want about X trips per day" by these splits to fill the three fields. Example: SE says "150 trips/day, paratransit-style" → 0/113/37 (rounded to 0/112/38 to sum cleanly).

### Distribution shapes

The default (HART-style) is a typical bimodal paratransit curve: small AM peak around 7-9am, larger midday peak around 2-4pm. Reasonable presets to offer:

- **HART/default** — bimodal, peaks at 8am and 2pm
- **Commuter** — heavy AM peak (7-9am) and PM peak (4-6pm), light midday
- **Medical-heavy** — concentrated 9am-2pm, lighter elsewhere
- **Even** — flat distribution across operating hours

Show the SE a small ASCII bar chart when proposing a curve so they can sanity-check.

## Fleet simulation (manual)

| Field | Default | When to ask |
|---|---|---|
| `simulationFleetId` | — | Always (pick from existing fleets in the org) |
| `dutiesPerDay` | 5 | Always — depends on demo size |
| `dutyDuration` (seconds) | 28800 (8 hours) | Override for split shifts or longer days |
| `dutiesDepotLocation` | — | Always — get from fleet's existing depot or pick on a map |
| `dutiesDistribution` | mid-density curve (peaks 6-10am) | Override for atypical shift starts |
| `drivingSpeedSlowPercentage` | 10 | Rarely override |
| `drivingSpeedFastPercentage` | 10 | Rarely override |
| `drivingSpeedSlowMultiplier` | 0.9 | Rarely override |
| `drivingSpeedFastMultiplier` | 1.1 | Rarely override |
| `simulateLiveMessages` | `true` for demo type, `false` for loadTest | Don't override for demo type — `true` is what makes vehicles render on live map |

### Fleet sizing presets

The platform UI exposes presets (`small`, `mid-market`, `enterprise`, `whale`):

- Small: 5 duties/day
- Mid-Market: 20 duties/day
- Enterprise: 150 duties/day
- Whale: 200 duties/day

Use these as starting points when the SE doesn't have a specific number in mind. Match to the agency size from research.

### Depot location

For a fleet that's been pre-configured in the org, default the depot to the fleet's existing depot location. The SE can override; if they want a custom depot, ask them to provide a lat/lng or address.

For research-derived configurations, propose the depot at the agency's main bus depot or city hall (whichever is in the GTFS shapes). Confirm before creating.
