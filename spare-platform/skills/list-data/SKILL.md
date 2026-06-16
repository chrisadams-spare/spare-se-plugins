---
name: list-data
description: Use this skill when calling LIST-* operationIds. Guidance for paginating list endpoints efficiently.
---

# Listing Data with Pagination

**Always use `limit` and `skip` when listing data.** List responses can be very large; pagination keeps responses manageable.

## Recommended Limits

| Scenario | Limit |
|----------|-------|
| First request to any list endpoint | 2–5 |
| After confirming structure | 5–10 |
| Bulk pulls | 10–20 (max ~50) |

Start small to understand the response shape without overwhelming context.

## Pagination

```
// page 1
params: { "query": { "limit": 5, "skip": 0 } }
// page 2
params: { "query": { "limit": 5, "skip": 5 } }
```

Formula: `skip = page_number * limit` (page_number starts at 0).

Many list endpoints return a `total` (or `count`) field:
- pages = `Math.ceil(total / limit)`
- more remain when `skip + data.length < total`

## Combine with Filters

Filtering is more efficient than paging through everything:

```
params: { "query": { "limit": 5, "skip": 0, "status": "active" } }
```

## Pitfalls

| Pitfall | Fix |
|---------|-----|
| No `limit` | Always set one |
| `limit` too high | Start 2–5 |
| Forgetting `skip` | Track position |
| Ignoring `total` | Use it to know when to stop |
