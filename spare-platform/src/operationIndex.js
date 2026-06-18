// Builds one merged, searchable index of every operation across all loaded specs,
// keyed by operationId. Powers endpoint_search and endpoint_getDoc.

const HTTP_METHODS = ["get", "post", "put", "patch", "delete", "head", "options"];
const log = (...a) => console.error("[spare-platform:index]", ...a);

/** Follow a single local $ref ("#/components/..."). Non-local refs returned as-is. */
function resolveRef(doc, ref) {
  if (typeof ref !== "string" || !ref.startsWith("#/")) return undefined;
  const parts = ref.slice(2).split("/");
  let cur = doc;
  for (const p of parts) {
    const key = p.replace(/~1/g, "/").replace(/~0/g, "~");
    if (cur && typeof cur === "object" && key in cur) cur = cur[key];
    else return undefined;
  }
  return cur;
}

/** Shallow-deref a schema/object so getDoc is readable. Guards against cycles + depth. */
function deref(doc, node, depth = 0, seen = new Set()) {
  if (depth > 6 || node == null || typeof node !== "object") return node;
  if (Array.isArray(node)) return node.map((n) => deref(doc, n, depth + 1, seen));
  if (node.$ref) {
    if (seen.has(node.$ref)) return { $ref: node.$ref };
    const target = resolveRef(doc, node.$ref);
    if (target === undefined) return node;
    const nextSeen = new Set(seen).add(node.$ref);
    return deref(doc, target, depth + 1, nextSeen);
  }
  const out = {};
  for (const [k, v] of Object.entries(node)) out[k] = deref(doc, v, depth + 1, seen);
  return out;
}

export function buildIndex(loadedSpecs) {
  const byId = new Map();
  let conflicts = 0;

  for (const spec of loadedSpecs) {
    const paths = spec.doc.paths || {};
    for (const [rawPath, pathItem] of Object.entries(paths)) {
      if (!pathItem || typeof pathItem !== "object") continue;
      const pathLevelParams = Array.isArray(pathItem.parameters) ? pathItem.parameters : [];
      for (const method of HTTP_METHODS) {
        const op = pathItem[method];
        if (!op || typeof op !== "object") continue;

        const operationId =
          op.operationId || `${method.toUpperCase()}-${rawPath.replace(/[/{}]/g, "-").replace(/^-+|-+$/g, "")}`;

        const parameters = [...pathLevelParams, ...(Array.isArray(op.parameters) ? op.parameters : [])];

        const record = {
          operationId,
          method: method.toUpperCase(),
          path: rawPath,
          summary: op.summary || "",
          description: op.description || "",
          tags: Array.isArray(op.tags) ? op.tags : [],
          deprecated: op.deprecated === true,
          parameters,
          requestBody: op.requestBody || null,
          responses: op.responses || {},
          specName: spec.name,
          specTitle: spec.title,
          basePath: spec.basePath,
          baseUrl: spec.baseUrl,
          auth: spec.auth || "org",
          // Keep a handle on the owning doc for $ref resolution at getDoc time.
          _doc: spec.doc,
        };

        if (byId.has(operationId)) {
          conflicts++;
          log(
            `WARN duplicate operationId "${operationId}" (keeping ${byId.get(operationId).specName}, ignoring ${spec.name})`
          );
          continue;
        }
        byId.set(operationId, record);
      }
    }
  }

  log(`indexed ${byId.size} operations from ${loadedSpecs.length} spec(s)${conflicts ? `, ${conflicts} conflict(s)` : ""}`);
  return { byId, specCount: loadedSpecs.length, conflicts };
}

/** Lightweight relevance score for a query term against an operation record. */
function score(rec, q) {
  if (!q) return 1;
  const needle = q.toLowerCase();
  let s = 0;
  const id = rec.operationId.toLowerCase();
  if (id === needle) s += 100;
  if (id.includes(needle)) s += 40;
  if (rec.path.toLowerCase().includes(needle)) s += 20;
  // Boost when the query matches a whole path segment (e.g. "rider" -> /riders),
  // so primary-resource endpoints outrank deeply-nested mentions.
  const segs = rec.path.toLowerCase().split("/").map((seg) => seg.replace(/[{}]/g, "")).filter(Boolean);
  const matchesSeg = (seg) => seg === needle || seg === `${needle}s` || `${seg}s` === needle;
  if (segs.some(matchesSeg)) s += 30;
  // Extra weight when the LAST (non-param) segment is the resource being queried,
  // e.g. "rider" -> /riders ranks above /users/me/rider/representees.
  const lastResource = [...segs].reverse().find((seg) => !rec.path.includes(`{${seg}}`));
  if (lastResource && matchesSeg(lastResource)) s += 40;
  if (rec.tags.some((t) => String(t).toLowerCase().includes(needle))) s += 15;
  if (rec.summary.toLowerCase().includes(needle)) s += 10;
  if (rec.description.toLowerCase().includes(needle)) s += 5;
  // Multi-word query: require all words to appear somewhere.
  const words = needle.split(/\s+/).filter(Boolean);
  if (words.length > 1) {
    const hay = `${id} ${rec.path} ${rec.tags.join(" ")} ${rec.summary} ${rec.description}`.toLowerCase();
    if (words.every((w) => hay.includes(w))) s += 25;
  }
  return s;
}

export function searchEndpoints(index, args = {}) {
  const { q = "", methods, tags, includeDeprecated = false, limit = 20, offset = 0 } = args;
  const methodSet = Array.isArray(methods) ? new Set(methods.map((m) => String(m).toUpperCase())) : null;
  const tagSet = Array.isArray(tags) ? new Set(tags.map((t) => String(t).toLowerCase())) : null;

  const scored = [];
  for (const rec of index.byId.values()) {
    if (!includeDeprecated && rec.deprecated) continue;
    if (methodSet && !methodSet.has(rec.method)) continue;
    if (tagSet && !rec.tags.some((t) => tagSet.has(String(t).toLowerCase()))) continue;
    const s = score(rec, q);
    if (q && s === 0) continue;
    scored.push({ s, rec });
  }

  const depth = (r) => r.path.split("/").length;
  scored.sort(
    (a, b) => b.s - a.s || depth(a.rec) - depth(b.rec) || a.rec.operationId.localeCompare(b.rec.operationId)
  );
  const total = scored.length;
  const page = scored.slice(offset, offset + limit).map(({ rec }) => ({
    operationId: rec.operationId,
    method: rec.method,
    path: rec.path,
    summary: rec.summary,
    tags: rec.tags,
    product: rec.specName,
    deprecated: rec.deprecated || undefined,
  }));

  return { total, limit, offset, count: page.length, results: page };
}

export function getDoc(index, operationId) {
  const rec = index.byId.get(operationId);
  if (!rec) return null;
  const doc = rec._doc;
  return {
    operationId: rec.operationId,
    method: rec.method,
    path: rec.path,
    product: rec.specName,
    productTitle: rec.specTitle,
    urlTemplate: `${rec.baseUrl}${rec.basePath}${rec.path}`,
    summary: rec.summary,
    description: rec.description,
    tags: rec.tags,
    deprecated: rec.deprecated,
    parameters: rec.parameters.map((p) => deref(doc, p)),
    requestBody: rec.requestBody ? deref(doc, rec.requestBody) : null,
    responses: Object.fromEntries(
      Object.entries(rec.responses).map(([code, r]) => [code, deref(doc, r)])
    ),
  };
}

export function getRecord(index, operationId) {
  return index.byId.get(operationId) || null;
}
