---
name: analytics-exports
description: Use this skill when working with Spare Analytics export reports — driver metric reports, driver reports, and ridership exports. Triggers when the user asks for analytics, a report export, driver metrics, ridership numbers, or a CSV/report pull from Spare. Discover exact operationIds via endpoint_search before calling.
---

# Spare Analytics (export reports)

The Analytics product exposes report-export endpoints under the `analytics` product (tag "Exports", path `/v1/exports/...`). As of this build there are three:

| operationId | What it returns |
|---|---|
| `GET-exports-driverMetricReport` | Per-driver metrics report |
| `GET-exports-driverReport` | Driver report |
| `GET-exports-ridership` | Ridership export |

## How to use

Always confirm the current operations and their parameters first — the set may grow:

```
endpoint_search with q: "export"
endpoint_search with q: "ridership"
endpoint_search with q: "driver report"
endpoint_getDoc with operationId: "GET-exports-ridership"
```

`endpoint_getDoc` will show the required query parameters — these exports are typically
scoped by a **date range** and sometimes a fleet/service. Read the doc and supply them:

```
endpoint_callByOperationId with operationId: "GET-exports-ridership"
params: { "query": { "fromDate": "2026-05-01", "toDate": "2026-05-31" } }
```

(Use the exact parameter names from `endpoint_getDoc` — don't assume `fromDate`/`toDate`.)

## Notes

- These are **reports/exports**, not live operational metrics. For raw resource data
  (riders, requests, duties) use the Core product instead.
- Exports can be large. Request a bounded date range rather than an open-ended one.
- If `endpoint_search q: "export"` returns nothing with `product: "analytics"`, the
  Analytics spec isn't loaded — it ships bundled as `specs/Analytics.oas.json`; restore
  it via `npm run fetch-specs` or by dropping the file in `specs/`, then restart.
