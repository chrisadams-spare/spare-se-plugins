---
name: setup-demand-response
description: Build a demand-response / paratransit demo org from scratch (or top up a reuse org) in one pass, so the live map and booking flow demo immediately. Bulk-creates a service, service zone(s)/area, booking + matching rules, a fleet, vehicle types, vehicles, drivers, riders, and seed requests/duties. Use when the user says "set up a demand response demo", "build a DR org from scratch", "spin up a paratransit demo", "create a service + zone + vehicles for a demo", "stand up microtransit for [agency]", or asks to populate a UAT demo org for an on-demand/paratransit demo. UAT test orgs only.
---

# Set up Demand Response from scratch

Read `using-spare-mcp` first (auth, org-scoping, UAT/isTestOnly auto-write policy, content rules). Discover exact schemas with `endpoint_getDoc` before bulk POSTs. Idempotent: search existing by name and skip/reuse before creating.

## Preconditions
- Target org must be `isTestOnly === true` on the UAT host. Confirm via `LIST-organizations` (master token). Abort otherwise.
- Set that org's API key with `set_api_key` for all content calls (org-scoped).

## Create order (dependencies matter)
1. Service - `POST-service`. Name, modes (onDemand), operating hours, booking windows. Inspect with `endpoint_getDoc POST-service` for required fields.
2. Zone / service area - `POST-zone` (GeoJSON polygon) and attach to the service. Add pickup/dropoff zones if the demo needs zone restrictions.
3. Rules - set matching/optimization, booking-window, commingle, overbooking and fare/cancellation rules on the service (search `fareRules`, `cancellationPolicies` if needed).
4. Fleet - `POST-fleet`.
5. Vehicle types - `POST-vehicleType` (e.g. Sedan, Wheelchair Van). Always create vehicle types before vehicles.
6. Vehicles - `POST-vehicle` (search to confirm op) assigned to the fleet, EACH with a `vehicleTypeId`. Never create a vehicle without a vehicleType. Include at least one wheelchair-accessible vehicle.
7. Drivers - `POST-driver`, then `PATCH-driver` to add the second auth method: every driver must have BOTH username + PIN AND email + password (create with one method, patch the other). Demo driver persona: see `references/org-conventions.md` (plugin root) — reuse if present, else create it.
8. Riders - `POST-rider`. Demo rider persona: see `references/org-conventions.md` — e.g. a wheelchair-accessible rider named "Oskar Dunklee" (example snapshot value) — plus a handful of varied riders (accessibility, eligibility types).
9. Seed activity - `POST-request` for a few same-day bookings; create duties so vehicles appear on the live map.

## After
Verify by re-GETting, not by self-reporting: re-run the LIST ops and compare actual counts (services/zones/fleets/vehicles/drivers/riders/requests) against the intended plan — optionally delegate the re-check to a subagent. Report each created entity with its id, tied to the demo segment it serves. Auto-execute in UAT test orgs; never prod, never destructive.

## Driver-app demos: the driver needs a shift (duty)
If the flow will show the Driver app, the demo driver must have a shift or there is nothing to log into or drive. After fleet/vehicles/drivers exist, create at least one duty with `POST-duty` (inspect with `endpoint_getDoc POST-duty`):
- `driverId` = the demo driver (see `references/org-conventions.md`); `vehicleId` = a vehicle that has a `vehicleTypeId`; `fleetId` = the fleet. (vehicleId + fleetId are required.)
- `status: "scheduled"`, `matchingLogic: "autoAccept"`. Set `startRequestedTs` to ~15-20 minutes AFTER the calendar start (the AE typically runs 15-20 min of intros/recaps before the product demo begins, so the calendar time is not when the demo actually starts) and `endRequestedTs` ~2h later. Do NOT backdate the start: a start in the past auto-starts the duty and LOCKS its time (start/location can no longer be edited), so the driver cannot start it live. The driver starting the shift live during the demo is exactly what triggers the pre-trip inspection (and the post-trip on completion) - so the shift must start during the demo, not before.
- `startLocation` AND `endLocation` are GeoJSON Points and MUST fall INSIDE the service zone polygon (set `startAddress`/`endAddress` to match). Derive an in-zone point - the service zone's centroid / a representative interior point, or the depot location used for the service. A duty whose start or end is OUTSIDE the service area will not behave on the live map or driver app; verify each point is within the zone before creating.
- Seed a couple of `POST-request` trips in the same window so the driver has stops to run during the demo.
- Verify with the showtime `audit-simulation` checks in mind (no vehicle conflicts, depot/duty inside zones) where applicable.

## Platform demo URLs (per-agency tab set)
The admin console is `platform.sparelabs.com` (production console; it loads UAT test orgs too). The org route token is the first 5 characters of the org id (find the id via `LIST-organizations` with the master token; e.g. org `25db04d8-...` → token `25db0`). Page conventions:
- Under `/launch/`: `/<token>/launch/liveMap`, `/launch/services`, `/launch/riders`, `/launch/requests/new` (book a ride), `/launch/duties`, `/launch/vehicles`, `/launch/zones`, `/launch/fleets`.
- Top-level: `/<token>/eam`, `/<token>/analytics/home`, `/<token>/engage/cases`.

Build a per-agency "demo tabs" set by mapping the flow's segments to these routes (Service config → /launch/services, Book a ride → /launch/requests/new, Live Map → /launch/liveMap, Maintenance → /eam, Reporting → /analytics/home, Eligibility/Resolve → /engage/cases). Put the list in the demo note (labelled with the agency) so it can be opened any time, and/or open them before the demo with `open -a 'Google Chrome' <url1> <url2> ...` via osascript. The SE is already logged into the prod console, so the tabs load authenticated.
