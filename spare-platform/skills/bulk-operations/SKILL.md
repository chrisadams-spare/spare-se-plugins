---
name: bulk-operations
description: Use this skill for any bulk Spare operation — creating, updating, deleting, or archiving many records at once (riders, drivers, vehicles, duties/shifts, requests, assets, cases, etc.). Triggers when the user says "create 50/500/5000 ...", "bulk create/delete/archive", "seed test data", "load up an org", "tear down this org", "delete all the test riders", or any many-at-once data operation. Always use endpoint_batchCall, never a loop.
---

# Bulk operations in Spare

Never call `endpoint_callByOperationId` in a loop for many records — it's slow and floods the conversation. Use **`endpoint_batchCall`**, which runs one operationId across many records server-side with a concurrency pool and returns a compact summary (counts, created ids, sample errors).

## Two ways to specify the records

**Template (`count` + `body`) — best for homogeneous/synthetic bulk.** String values support tokens expanded per record:

- `{{i}}` 0-based index, `{{n}}` 1-based
- `{{uuid}}` random UUID
- `{{randInt:a:b}}` random integer in [a,b]
- `{{pick:a|b|c}}` random choice

```
endpoint_batchCall  operationId: "POST-requests"  count: 500  concurrency: 15
body: { "rider": "{{pick:id1|id2|id3}}", "note": "load-test {{n}}", ... }
```

**Explicit (`items`) — when each record differs.** `items` is an array of `{ params?: {query,path}, body? }`:

```
endpoint_batchCall  operationId: "DELETE-rider"
items: [ { "params": { "path": { "id": "r_1" } } }, { "params": { "path": { "id": "r_2" } } }, ... ]
```

A top-level **`body` (and `params`) merges into every item as a default** (the item wins), so common fields go once — no need to repeat an identical body on all items. For large explicit lists, pass **`itemsFile`** (a path to a JSON array) instead of inlining tens of KB.

## Filter-based bulk — don't hand-extract ids

To cancel / delete / archive / update records that **match filters** (e.g. "all requests for serviceId X on date D with status Y"), use **`endpoint_bulkByQuery`** — never LIST + copy ids + paste them back. It pages the LIST op past the 200-row cap, matches, extracts ids itself, and applies the mutation across them.

```
endpoint_bulkByQuery
  listOperationId:   "LIST-requests"
  query:             { "serviceId": "...", "after": "...", "before": "...", "__organizationId": "..." }   // server-side filters
  match:             { "status": ["scheduled","pending"] }            // optional client-side filter (dot-paths)
  mutateOperationId: "DELETE-request"     // or CANCEL-/PATCH-
  idParam:           "id"
  body:              { ... }              // optional shared mutation body (e.g. cancel reason)
```

It **defaults to dry-run**: returns `matched`, a `sample`, and changes nothing. Re-run with `confirm: true` to apply. If the scan hit `maxRecords` (`truncated: true`), the server refuses `confirm:true` until you either raise `maxRecords` or pass `confirmTruncated: true` acknowledging a partial match set. Org-scoping (`__organizationId`) carries through to the mutation automatically. `endpoint_batchCall` supports `dryRun: true` to preview the first 3 expanded requests + total count without executing.

**Confirmation gate for destructive runs:** before any `confirm:true` run that deletes, cancels, or archives, use the **AskUserQuestion tool** as an explicit gate — state the matched/total count, the operation, and the target org (name + id) in the question, and proceed only on an affirmative answer. Always dry-run first; the dry-run numbers are what you put in the question.

## Workflow

1. **Find the operationId** with `endpoint_search`, and **read its body schema** with `endpoint_getDoc` once before batching. Build the template from the real schema.
2. **Dependencies → sequence batches.** Create parents first, collect their `ids` from the summary, then batch the children. e.g. batch `POST-riders` → take `ids` → batch `POST-requests` referencing them. Don't try to do dependent resources in one batch.
3. **Delete / archive / cancel by filter:** use `endpoint_bulkByQuery` (above) — give it the LIST op + filters + the mutation op. Don't LIST, dump ids to a file, and paste them back. Preview first (dry-run), then `confirm:true`.
4. **Chunk large jobs.** For more than ~1000 records, call `endpoint_batchCall` in chunks (e.g. 500 each) so a single request doesn't run too long. A 5000-record job = ~10 batch calls, not 5000.
5. **Report the summary**, not every record: total, succeeded, failed, and the first few `sampleErrors`. Set `returnBodies: true` only if the caller needs the full payloads.

## Notes

- **Concurrency** defaults to 10 (max 25). Raise it for speed; lower it if you see `429` (rate-limit) errors — the tool retries `429`/`5xx` a couple of times automatically.
- **Org scoping:** if you're authed with a superAdmin token (`set_admin_token`) rather than an org `spk_` key, org-scoped writes need the target org — put `__organizationId` in each item's `params.query` (the server turns it into the org header).
- **Read-only mode:** if `SPARE_MCP_READONLY=true`, batched non-GET calls are blocked by design.
- **Confirm destructive batches.** Bulk delete/archive is irreversible — confirm scope and count with the user, and prefer a test org.
