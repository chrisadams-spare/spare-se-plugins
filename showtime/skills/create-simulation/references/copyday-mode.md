# copyDay-Mode Configuration

When the SE picks `mode: copyDay`, the simulation mirrors a real production day's duties and requests instead of generating them from distributions. Use this when the demo needs to look exactly like an actual customer's operations.

## Service simulation (copyDay)

| Field | Default | Note |
|---|---|---|
| `simulationServiceId` | — | The service in the test org that receives the copied requests |
| `productionOrganizationId` | — | The production org to copy from |
| `productionServiceId` | — | The production service whose requests are copied |
| `dateToCopy` | — | YYYY-MM-DD; the production day whose requests get replayed |
| `dateToStartScheduling` | — | YYYY-MM-DD; when in the future the copy starts running |
| `enableOverrides` | `true` | Usually `true` for copyDay so the engine can re-route |
| `misbookingsPercentage` | 0 | Override if you want to inject errors that weren't in the original |
| `fastBoardingTimePercentage` | 10 | Same defaults as manual |
| `slowBoardingTimePercentage` | 10 | |

## Fleet simulation (copyDay)

| Field | Default | Note |
|---|---|---|
| `simulationFleetId` | — | The fleet in the test org that runs the copied duties |
| `productionOrganizationId` | — | The production org to copy from |
| `productionFleetId` | — | The production fleet whose duties are copied |
| `dateToCopy` | — | YYYY-MM-DD |
| `dateToStartScheduling` | — | YYYY-MM-DD |
| `drivingSpeed*` | manual defaults | Same fields as manual mode |
| `simulateLiveMessages` | `true` for demo type | Same as manual |

## Picking the right `dateToCopy`

The day you copy from must have actually had service. Common pitfalls:

- **Holidays.** Christmas, July 4th, Thanksgiving — many agencies suspend service. Pick a normal Tuesday in mid-month.
- **Weather events.** Snow days, hurricane closures. Check the agency's news for the date if you're unsure.
- **Service launches/cutovers.** Don't copy a day that's mid-launch or mid-redeployment; the data is unrepresentative.
- **Day type matters.** A Tuesday looks different from a Saturday. If the demo is intended to show weekend service, copy a Saturday.

Helpful preflight: query the production org's request count for the candidate date. If it's anomalously low, ask the SE to pick a different day.

## `dateToStartScheduling` math

The offset between `dateToCopy` and `dateToStartScheduling` is how the engine maps "what happened on the production day" to "when it happens in the simulation."

- **Same-day-of-week alignment:** copy a Tuesday → schedule starts on a Tuesday. Otherwise, peak hours shift.
- **Don't copy too far in the past:** more than a few months and the production data drifts from current operations.
- **Don't schedule too far in the future:** more than 14 days and the sim's `enabledUntil` cap doesn't cover it.

A safe pattern: copy = a Tuesday from 1-2 weeks ago, schedule = upcoming Tuesday.

## Production org access

The session token must have read access to the `productionOrganizationId`. SE users typically have cross-org access; if they don't, the API returns 403 on creation.

If the SE wants to copy from an org they don't have access to, they have two options:

1. Ask whoever owns that org for read-only access on their user.
2. Use `manual` mode instead and approximate the day's distribution by hand.

## Mixed copyDay sims

A single simulation can have some `manual` and some `copyDay` service/fleet entries. Useful when, e.g., the agency's main service is best-replayed from production data but a secondary service is brand new and has no historical day to copy from.

The skill should support this — don't force all-or-nothing.

## Common pitfalls

- **Forgetting to verify the source day had real trips.** A "demo" that copies an empty day shows zero vehicles, which is worse than a manual default.
- **Copying production data that includes PII or sensitive routes.** The sim engine anonymizes riders but the trip endpoints (addresses) are real. For external demos, prefer `manual` mode or a heavily-aggregated test org.
- **Not aligning day-of-week between copy and schedule.** Off-by-one peak hours.
- **Using a copyDay sim for a totally different agency.** A Houston copyDay won't look like Whitehorse, no matter what the test org's name is. The depot, zones, and trip endpoints all reflect the source agency. Match the demo to the source.
