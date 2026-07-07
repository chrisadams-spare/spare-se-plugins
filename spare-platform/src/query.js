// Filter-based bulk: page a LIST operation past the row cap, optionally match
// client-side, extract ids, and (on confirm) run a mutation op across them.
// Lets callers say "cancel all requests matching serviceId+date+status" without
// ever handling raw ids or huge inline payloads.

import { executeOperation } from "./httpExecutor.js";
import { runBatch } from "./batch.js";

/** Read a value by dot-path, e.g. "rider.id" or "status". */
export function getByPath(obj, path) {
  if (!path) return undefined;
  return String(path)
    .split(".")
    .reduce((o, k) => (o == null ? undefined : o[k]), obj);
}

/** Find the array of records in a LIST response of unknown shape. */
function extractArray(data) {
  if (Array.isArray(data)) return data;
  if (data && typeof data === "object") {
    if (Array.isArray(data.data)) return data.data;
    if (Array.isArray(data.items)) return data.items;
    if (Array.isArray(data.results)) return data.results;
    for (const v of Object.values(data)) if (Array.isArray(v)) return v;
  }
  return [];
}

/** Total count if the response advertises one (for progress only). */
function extractTotal(data) {
  if (data && typeof data === "object") {
    for (const k of ["total", "count", "totalCount"]) {
      if (typeof data[k] === "number") return data[k];
    }
  }
  return undefined;
}

/**
 * A record passes `match` when every key equals the record's value at that
 * dot-path. A value may be an array (membership) — record value is `in` it.
 */
function matches(rec, match) {
  if (!match || typeof match !== "object") return true;
  for (const [path, want] of Object.entries(match)) {
    const got = getByPath(rec, path);
    if (Array.isArray(want)) {
      if (!want.map(String).includes(String(got))) return false;
    } else if (String(got) !== String(want)) {
      return false;
    }
  }
  return true;
}

/** Trim a record to a small preview object (id + a few scalar fields). */
function previewOf(rec, idField) {
  const out = { [idField]: getByPath(rec, idField) };
  let n = 0;
  for (const [k, v] of Object.entries(rec || {})) {
    if (k === idField) continue;
    if (v == null || typeof v === "object") continue;
    out[k] = v;
    if (++n >= 6) break;
  }
  return out;
}

/**
 * Page through a LIST op collecting ids of matching records.
 * Uses limit/skip pagination; stops at maxRecords or when a page is short.
 */
export async function listMatching(listRecord, ctx, opts = {}) {
  const { query = {}, match, idField = "id", pageSize = 200, maxRecords = 5000 } = opts;
  const limit = Math.max(1, Math.min(pageSize || 200, 200));
  const ids = [];
  const samples = [];
  let scanned = 0;
  let skip = 0;
  let pages = 0;
  let total;
  let truncated = false;

  while (scanned < maxRecords) {
    const res = await executeOperation(listRecord, { params: { query: { ...query, limit, skip } } }, ctx);
    if (!res.success) {
      return { ok: false, error: res.error, errorDetails: res.errorDetails, statusCode: res.statusCode, ids, samples, scanned, pages };
    }
    pages++;
    if (total === undefined) total = extractTotal(res.data);
    const arr = extractArray(res.data);
    if (!arr.length) break;
    for (const rec of arr) {
      scanned++;
      if (!matches(rec, match)) continue;
      const id = getByPath(rec, idField);
      if (id == null) continue;
      ids.push(String(id));
      if (samples.length < 10) samples.push(previewOf(rec, idField));
    }
    if (arr.length < limit) break; // last page
    skip += limit;
    if (scanned >= maxRecords) {
      truncated = true;
      break;
    }
  }

  return { ok: true, ids, samples, scanned, pages, total, truncated };
}

/**
 * Full filter-based bulk op: list -> match -> (dry-run preview | mutate).
 * `confirm` must be true to actually run the mutation.
 */
export async function bulkByQuery(listRecord, getMutateRecord, ctx, args = {}) {
  const {
    match,
    query = {},
    idField = "id",
    idParam = "id",
    body,
    confirm = false,
    confirmTruncated = false,
    pageSize,
    maxRecords,
    concurrency,
    continueOnError,
  } = args;

  const listed = await listMatching(listRecord, ctx, { query, match, idField, pageSize, maxRecords });
  if (!listed.ok) {
    return { success: false, phase: "list", error: listed.error, errorDetails: listed.errorDetails, statusCode: listed.statusCode };
  }

  const base = {
    listOperationId: listRecord.operationId,
    matched: listed.ids.length,
    scanned: listed.scanned,
    pages: listed.pages,
    total: listed.total,
    truncated: listed.truncated,
    sample: listed.samples,
  };

  if (!confirm) {
    const mutateHint = args.mutateOperationId
      ? `Re-run with confirm:true to apply "${args.mutateOperationId}" to all ${listed.ids.length} matched record(s).`
      : `Provide mutateOperationId and re-run with confirm:true to apply a mutation to all ${listed.ids.length} matched record(s).`;
    return {
      success: true,
      dryRun: true,
      ...base,
      note: `Dry run — nothing changed. ${mutateHint}${
        listed.truncated ? " Note: the scan hit maxRecords, so this is a PARTIAL match set." : ""
      }`,
    };
  }

  // Truncation guard: if the scan stopped at maxRecords, the match set is incomplete.
  // Refuse to mutate a partial set unless the caller explicitly acknowledges it.
  if (listed.truncated && !confirmTruncated) {
    return {
      success: false,
      refused: true,
      ...base,
      error:
        `Refusing to mutate: the scan stopped at the maxRecords cap after ${listed.scanned} record(s), ` +
        `so only a PARTIAL match set was scanned — more matching records may exist beyond the cap. ` +
        `Either raise maxRecords to cover the full candidate set, or re-run with confirmTruncated:true ` +
        `to knowingly mutate only the ${listed.ids.length} match(es) found so far.`,
    };
  }

  if (!listed.ids.length) {
    return { success: true, dryRun: false, ...base, mutated: 0, note: "No records matched; nothing to mutate." };
  }

  const mutateRecord = getMutateRecord();
  if (!mutateRecord) {
    return { success: false, phase: "mutate", error: `mutateOperationId not found: ${args.mutateOperationId}` };
  }

  // Carry org-scoping (__organizationId) from the list query onto each mutation.
  const orgScope = query.__organizationId != null ? { __organizationId: query.__organizationId } : {};
  const items = listed.ids.map((id) => ({ params: { path: { [idParam]: id }, query: { ...orgScope } }, body }));
  const summary = await runBatch(mutateRecord, items, ctx, { concurrency, continueOnError });

  return { success: summary.failed === 0, dryRun: false, ...base, mutateOperationId: mutateRecord.operationId, ...summary };
}
