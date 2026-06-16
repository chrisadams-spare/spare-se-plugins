#!/usr/bin/env node
// Boots the engine against whatever specs are present and exercises the three tools.
// search + getDoc run offline. A live call runs only if SPARE_API_KEY is set
// (a 401 still proves the request is correctly formed and reaching the API).

import { initEngine } from "../src/engine.js";
import { searchEndpoints, getDoc, getRecord } from "../src/operationIndex.js";
import { executeOperation } from "../src/httpExecutor.js";

function header(t) {
  console.log(`\n=== ${t} ===`);
}

const engine = initEngine({ requireApiKey: false });
header("index");
console.log(`operations indexed: ${engine.index.byId.size}`);
console.log(`base url: ${engine.ctx.globalBaseUrl}  read-only: ${engine.ctx.readOnly}`);

header('endpoint_search q="rider"');
const s = searchEndpoints(engine.index, { q: "rider", limit: 5 });
console.log(`total=${s.total}, showing ${s.count}`);
for (const r of s.results) console.log(`  ${r.method} ${r.operationId}  ${r.path}  [${r.product}]`);

const probeId = s.results[0]?.operationId;
if (probeId) {
  header(`endpoint_getDoc "${probeId}"`);
  const doc = getDoc(engine.index, probeId);
  console.log(`  ${doc.method} ${doc.urlTemplate}`);
  console.log(`  params: ${doc.parameters.map((p) => `${p.name}(${p.in})`).join(", ") || "none"}`);
}

// URL-building check via a known list endpoint if present.
const listRiders = getRecord(engine.index, "LIST-riders");
if (listRiders) {
  header("URL construction (LIST-riders, limit=2)");
  // Reach into executor indirectly by doing a dry build: replicate path/query join.
  console.log(`  template: ${listRiders.baseUrl}${listRiders.basePath}${listRiders.path}`);
}

if (process.env.SPARE_API_KEY && listRiders) {
  header("live call: LIST-riders?limit=2 (expect 200 with key, 401 without scope)");
  const res = await executeOperation(listRiders, { params: { query: { limit: 2 } } }, engine.ctx);
  console.log(`  success=${res.success} status=${res.statusCode} url=${res.telemetry?.url}`);
} else {
  header("live call skipped (set SPARE_API_KEY to exercise the HTTP path)");
}

console.log("\nselftest complete.");
