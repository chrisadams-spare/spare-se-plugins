---
name: rebuild-transit-day
description: Faithfully rebuild a transit agency's operating day in a UAT test org for a simulation comparison — service + zones, fleet, vehicle types, vehicles, drivers, duties, and hundreds of trip requests. Use when the user says "rebuild [agency]'s day", "recreate this paratransit day in UAT", "import a day of requests for a sim", "set up a day to simulate against", or is loading many requests against a service. Enforces config-before-requests so requests don't inherit wrong matching settings. UAT test orgs only.
---

# Rebuild a transit day in UAT (for simulation)

Goal: reproduce one real operating day in a test org so a Spare Engine simulation can run against it. The expensive mistake is importing requests before the service's matching config is final — every request bakes in the config it was created under, so a wrong window/pooling setting means a full cancel + reimport. This skill enforces the safe order.

## Order of operations — do NOT reorder

1. **Service + zone(s)/area.** Create the service and its zone(s) first.
2. **FINALIZE + LOCK service matching config — before any requests.** Set and confirm the fields requests inherit: pickup/dropoff **time windows**, `detourMultiplier`, **pooling/commingling**, **boarding/dwell** times, and any flex/lateness settings. See the preflight below.
3. **Fleet → vehicle types → vehicles.** Never create a vehicle without a vehicleType.
4. **Drivers** (both auth methods: username+PIN AND email+password).
5. **Duties.** Set duty start/end on the **final target sim date** up front — duties auto-cancel if the date later slips (use the `rebase-duties` skill if it does). Duty start/end locations must be INSIDE the service zone.
6. **Requests LAST**, in bulk, only after the preflight passes.

## Preflight before importing requests (the guardrail)

Requests inherit service matching config at creation time. Before any request import:

1. `endpoint_getDoc` the service-update op once to learn the exact field names.
2. GET the target service and read back its current matching config.
3. **Show the user** the actual values for: time window(s), `detourMultiplier`, pooling/commingling, boarding/dwell, lateness/flex — next to the intended values.
4. **Get explicit sign-off** that the config is final. Watch for tell-tale defaults (e.g. a 5-minute window left at default). If anything is wrong, fix the service config and re-read — do NOT import yet.
5. Only after sign-off, import requests with `endpoint_batchCall` (use `count`+`body` tokens for synthetic, or an explicit `items` array / `itemsFile` for a real manifest). A shared `body` merges into every item, so common fields (serviceId, etc.) go once.

> State plainly to the user: "Requests bake in the service's matching config at creation. I will not import the ~N requests until you confirm windows / detourMultiplier / pooling / boarding-dwell are final." Then wait.

## Redoing a day

- **Cancel the day's requests by filter** — `endpoint_bulkByQuery` with `listOperationId: LIST-requests`, `query` = serviceId + date (+ status), `mutateOperationId` = the cancel/delete op. It's dry-run until `confirm:true`; never hand-extract ids.
- **Snapshot first** — capture the good config/ids with the `org-snapshot` skill before a destructive redo, so you can wipe-and-reload in two calls.
- **Re-import** the corrected requests with `endpoint_batchCall`.

## Cautions

- UAT test orgs only; confirm `isTestOnly` and that calls resolve to the UAT host.
- Org-scope every call with an admin token via `params.query.__organizationId`.
- Chunk request imports over ~1000; `endpoint_batchCall` summarizes counts + ids + sample errors.
