// Bulk executor: run one operationId across many records server-side, with a
// bounded concurrency pool and light retry. One tool call instead of N.

import { executeOperation } from "./httpExecutor.js";

const MAX_CONCURRENCY = 25;

/** Expand template tokens inside string values: {{i}} {{n}} {{uuid}} {{randInt:a:b}} {{pick:a|b|c}} */
function applyTokens(val, i) {
  if (typeof val === "string") {
    return val
      .replace(/\{\{i\}\}/g, String(i))
      .replace(/\{\{n\}\}/g, String(i + 1))
      .replace(/\{\{uuid\}\}/g, () => globalThis.crypto.randomUUID())
      .replace(/\{\{randInt:(-?\d+):(-?\d+)\}\}/g, (_m, a, b) => {
        a = Number(a);
        b = Number(b);
        return String(a + Math.floor(Math.random() * (b - a + 1)));
      })
      .replace(/\{\{pick:([^}]*)\}\}/g, (_m, opts) => {
        const o = String(opts).split("|");
        return o[Math.floor(Math.random() * o.length)];
      });
  }
  if (Array.isArray(val)) return val.map((v) => applyTokens(v, i));
  if (val && typeof val === "object") {
    const o = {};
    for (const [k, v] of Object.entries(val)) o[k] = applyTokens(v, i);
    return o;
  }
  return val;
}

export function isPlainObject(v) {
  return v != null && typeof v === "object" && !Array.isArray(v);
}

/** Deep-merge `override` onto `base` (override wins). Returns a new object. */
export function deepMerge(base, override) {
  if (!isPlainObject(base)) return override === undefined ? base : override;
  if (!isPlainObject(override)) return override === undefined ? base : override;
  const out = { ...base };
  for (const [k, v] of Object.entries(override)) {
    out[k] = isPlainObject(v) && isPlainObject(out[k]) ? deepMerge(out[k], v) : v;
  }
  return out;
}

/**
 * Build the list of per-record { params, body } to execute.
 * Either `items` (explicit) wins, or `count` + `body`/`params` template repeat.
 *
 * Shared `body`/`params` act as per-item DEFAULTS: each item is merged on top
 * (item wins). So a single shared body applies to every item without repeating it
 * — passing `body` alongside `items` is supported, not ignored.
 */
export function expandItems({ items, count, body, params }) {
  if (Array.isArray(items) && items.length) {
    return items.map((it) => ({
      params: deepMerge(params || {}, it.params || {}),
      body:
        it.body === undefined
          ? body // no per-item body → use the shared body (may be undefined)
          : isPlainObject(body) && isPlainObject(it.body)
            ? deepMerge(body, it.body) // both objects → shared defaults, item overrides
            : it.body,
    }));
  }
  if (Number.isInteger(count) && count > 0) {
    const out = [];
    for (let i = 0; i < count; i++) {
      out.push({ params: applyTokens(params || {}, i), body: body === undefined ? undefined : applyTokens(body, i) });
    }
    return out;
  }
  return [];
}

/** Best-effort id extraction from a create response. */
function extractId(data) {
  if (!data || typeof data !== "object") return undefined;
  if (typeof data.id === "string") return data.id;
  if (data.data && typeof data.data.id === "string") return data.data.id;
  return undefined;
}

function trimErr(d) {
  if (d == null) return undefined;
  const s = typeof d === "string" ? d : JSON.stringify(d);
  return s.length > 300 ? `${s.slice(0, 300)}…` : s;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** Execute one record with small retry on 429 / 5xx. */
async function execOne(record, item, ctx, retries) {
  let attempt = 0;
  while (true) {
    const res = await executeOperation(record, { params: item.params || {}, body: item.body }, ctx);
    const retriable = res.statusCode === 429 || (res.statusCode >= 500 && res.statusCode <= 599);
    if (res.success || !retriable || attempt >= retries) return res;
    attempt++;
    await sleep(300 * attempt);
  }
}

/**
 * Run the batch with a concurrency pool.
 * Returns a compact summary so a 5000-record run doesn't flood the response.
 */
export async function runBatch(record, items, ctx, opts = {}) {
  const start = Date.now();
  const concurrency = Math.max(1, Math.min(opts.concurrency || 10, MAX_CONCURRENCY));
  const continueOnError = opts.continueOnError !== false;
  const returnBodies = opts.returnBodies === true;
  const retries = Number.isInteger(opts.retries) ? opts.retries : 2;

  const results = new Array(items.length);
  let succeeded = 0;
  let failed = 0;
  let aborted = false;
  let cursor = 0;

  async function worker() {
    while (!aborted) {
      const idx = cursor++;
      if (idx >= items.length) return;
      const res = await execOne(record, items[idx] || {}, ctx, retries);
      if (res.success) {
        succeeded++;
        results[idx] = { i: idx, statusCode: res.statusCode, id: extractId(res.data), ...(returnBodies ? { data: res.data } : {}) };
      } else {
        failed++;
        results[idx] = { i: idx, statusCode: res.statusCode, error: res.error, errorDetails: trimErr(res.errorDetails) };
        if (!continueOnError) aborted = true;
      }
    }
  }

  await Promise.all(Array.from({ length: concurrency }, worker));

  const ids = [];
  const sampleErrors = [];
  for (const r of results) {
    if (!r) continue;
    if (r.id && ids.length < 1000) ids.push(r.id);
    if (r.error && sampleErrors.length < 25) sampleErrors.push({ i: r.i, statusCode: r.statusCode, error: r.error, errorDetails: r.errorDetails });
  }

  return {
    operationId: record.operationId,
    total: items.length,
    succeeded,
    failed,
    aborted,
    concurrency,
    durationMs: Date.now() - start,
    ids,
    sampleErrors,
    ...(returnBodies ? { results } : {}),
  };
}
