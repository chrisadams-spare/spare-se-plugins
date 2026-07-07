---
name: org-snapshot
description: Capture a UAT org's good state (service config JSON + fleet / vehicle-type / vehicle / driver / duty ids) to a file, and restore or wipe-and-reload a day from it. Use when the user says "snapshot this org", "capture the good state", "save the config before I redo the day", "reset the day", "wipe and reload the requests", or wants a repeatable baseline before a destructive rebuild. UAT test orgs only.
---

# Org snapshot / reset

Make a day-rebuild repeatable: capture the known-good configuration and ids so you can re-run or roll back without re-deriving everything. (This is a client-side snapshot for reproducibility — not an atomic server-side restore.)

## Capture

1. GET the service (full JSON, including matching config) and its zone(s).
2. `endpoint_search` + LIST each supporting resource, paging past the cap: fleets, vehicle types, vehicles, drivers, duties. (For big lists use the `using-spare-mcp` pagination conventions.)
3. Write one JSON file to the working folder, e.g. `snapshot-<org>-<date>.json`:
   ```json
   {
     "orgId": "...", "capturedAt": "<iso>", "targetDate": "YYYY-MM-DD",
     "service": { ...full service JSON... },
     "zones": [...],
     "fleets": [{"id":"...","name":"..."}],
     "vehicleTypes": [...], "vehicles": [...], "drivers": [...], "duties": [...],
     "requestSource": "<path to the request manifest, if any>"
   }
   ```
   Store ids + the full service config (the part that's expensive to get right). This file is the baseline you reload from. In Cowork, the snapshot can also be rendered as an org-state dashboard artifact for an at-a-glance view of the captured config and counts.

## Wipe-and-reload a day — two calls

1. **Wipe:** `endpoint_bulkByQuery` — `listOperationId: LIST-requests`, `query` = serviceId + date (+ status), `mutateOperationId` = cancel/delete. Dry-run first (default), then `confirm:true`.
2. **Reload:** `endpoint_batchCall` to re-import the day's requests from the manifest (`itemsFile` or `items`), with a shared `body` for common fields.

Fleet/vehicle/driver/duty objects usually survive a request wipe — reuse the ids from the snapshot rather than recreating. If duties were cancelled by a date slip, use the `rebase-duties` skill.

## Restore config

If the service config drifted, PATCH it back from the snapshot's `service` block (read the update op's schema with `endpoint_getDoc` first), then re-run the `rebuild-transit-day` preflight before importing requests.

## Cautions

- UAT test orgs only; org-scope every call with `__organizationId`.
- The snapshot reflects the moment of capture; re-capture after intentional config changes.
- A true atomic "restore org to snapshot" would need a backend endpoint — this skill reproduces state via reads + bulk re-create, not a server-side rollback.
