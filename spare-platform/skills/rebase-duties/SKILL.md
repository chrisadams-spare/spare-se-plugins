---
name: rebase-duties
description: Shift a service's duties (driver shifts) to a new target date, keeping each shift's time-of-day, vehicle, driver, and locations. Use when the user says "rebase the duties to [date]", "the sim date slipped, fix the shifts", "move the day's duties to tomorrow", or duties auto-cancelled because the target date moved. UAT test orgs only.
---

# Rebase duties to a new date

Duties are date-bound and auto-cancel when the operating day slips, which otherwise forces recreating every shift by hand. This shifts them to a new date in one batch.

## Steps

1. **List the duties** for the service/fleet/old date — `endpoint_search` for the LIST-duties op, page past the cap (`using-spare-mcp` pagination conventions). Capture each duty's `id`, `startTime`, `endTime`, driver, vehicle, fleet, and start/end locations.
2. **Compute the new start/end per duty.** Keep the **time-of-day** and shift the **calendar date** to the target. Preserve the org's timezone — shift by whole days in the org's local time, not by a fixed 24h in UTC (DST can change the offset). Keep duration identical.
3. **Apply in one batch** with `endpoint_batchCall`, explicit `items` (each duty needs its own computed times):
   ```
   operationId: "PATCH-duty"
   items: [ { "params": { "path": { "id": "<dutyId>" } }, "body": { "startTime": <new>, "endTime": <new> } }, ... ]
   ```
   Put fields common to all (e.g. fleet/service) in the shared `body` — it merges into every item.
4. **Verify** start/end locations are still INSIDE the service zone after the move, and that the new window covers the demo/sim window.

## If the duties are already cancelled

A `PATCH` may not un-cancel a cancelled duty (server behavior — confirm with `endpoint_getDoc` / a single test PATCH). If it can't be revived, **recreate** instead: `endpoint_batchCall` with `POST-duty`, building each new duty from the captured fields with the rebased times. Then optionally `endpoint_bulkByQuery` to clean up the stale cancelled ones.

## Cautions

- UAT test orgs only; org-scope every call with `__organizationId`.
- Do duties BEFORE re-importing requests when rebuilding a day, and set the right date up front (see `rebuild-transit-day`) to avoid needing this at all.
