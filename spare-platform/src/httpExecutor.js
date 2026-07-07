// Executes a real HTTP request against the Spare REST API for a resolved operation.
// Mirrors the contract of the official gateway's endpoint_callByOperationId.

const log = (...a) => console.error("[spare-platform:http]", ...a);

/** Substitute {name} path params; throws if a required one is missing. */
function buildPath(record, pathParams = {}) {
  return record.path.replace(/\{([^}]+)\}/g, (_, name) => {
    const v = pathParams?.[name];
    if (v === undefined || v === null || v === "") {
      throw new Error(`Missing required path parameter: "${name}"`);
    }
    return encodeURIComponent(String(v));
  });
}

/** Serialize query params: arrays repeat the key; objects are JSON-encoded. */
function buildQuery(query = {}) {
  const usp = new URLSearchParams();
  for (const [k, v] of Object.entries(query || {})) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) {
      for (const item of v) usp.append(k, typeof item === "object" ? JSON.stringify(item) : String(item));
    } else if (typeof v === "object") {
      usp.append(k, JSON.stringify(v));
    } else {
      usp.append(k, String(v));
    }
  }
  const s = usp.toString();
  return s ? `?${s}` : "";
}

export async function executeOperation(record, { params = {}, body } = {}, ctx) {
  const start = Date.now();
  const telemetry = { operationId: record.operationId, method: record.method, product: record.specName };

  // Read-only guard.
  if (ctx.readOnly && record.method !== "GET") {
    return {
      success: false,
      error: `Blocked by read-only policy: ${record.method} ${record.operationId}. Unset SPARE_MCP_READONLY to allow writes.`,
      telemetry: { ...telemetry, blocked: true, duration: Date.now() - start },
    };
  }

  // Optional org-scoping. Admin/superAdmin tokens are not tied to one org, so org-scoped
  // endpoints (riders, vehicles, ...) return MissingOrganizationError unless the target org
  // is supplied. Callers pass params.query.__organizationId; it is removed from the query and
  // sent as a header. Header name is configurable via SPARE_ORG_HEADER (default below);
  // confirm the exact header for your Spare environment. Inert when not supplied.
  const orgHeaderName = (process.env.SPARE_ORG_HEADER || "x-spare-organization").trim();
  let orgId;
  let queryParams = params.query || {};
  if (queryParams && queryParams.__organizationId != null && queryParams.__organizationId !== "") {
    orgId = String(queryParams.__organizationId);
    queryParams = { ...queryParams };
    delete queryParams.__organizationId;
  }

  let url;
  try {
    const pathStr = buildPath(record, params.path || {});
    const queryStr = buildQuery(queryParams);
    url = `${record.baseUrl}${record.basePath}${pathStr}${queryStr}`;
  } catch (e) {
    return { success: false, error: e.message, telemetry: { ...telemetry, duration: Date.now() - start } };
  }
  telemetry.url = url;

  // UAT write-guard: every non-GET/HEAD request must resolve to a *.uat.sparelabs.com
  // host unless the operator explicitly opts in to production writes. This is the single
  // choke point for all writes — endpoint_callByOperationId, endpoint_batchCall, and
  // endpoint_bulkByQuery all execute through executeOperation().
  if (record.method !== "GET" && record.method !== "HEAD") {
    let host = "";
    try {
      host = new URL(url).hostname.toLowerCase();
    } catch {
      /* unparseable URL falls through to the guard below */
    }
    const isUatHost = host.endsWith(".uat.sparelabs.com");
    if (!isUatHost && process.env.SPARE_ALLOW_PROD_WRITES !== "true") {
      return {
        success: false,
        error:
          `Blocked by UAT write-guard: ${record.method} ${record.operationId} resolves to host "${host || url}", ` +
          `which is not a *.uat.sparelabs.com host. Writes are restricted to UAT to protect production data; ` +
          `GET/HEAD reads are always allowed. To intentionally enable writes against this host, set ` +
          `SPARE_ALLOW_PROD_WRITES=true in the connector environment and restart the server.`,
        telemetry: { ...telemetry, blocked: true, blockedBy: "uat-write-guard", duration: Date.now() - start },
      };
    }
  }

  // Pick the credential: the master/superAdmin token for admin-scoped specs (org
  // enumeration, simulations) when one is set; otherwise the per-org API key.
  const authToken = (record.auth === "admin" && ctx.adminToken) ? ctx.adminToken : ctx.apiKey;
  const headers = {
    Authorization: `Bearer ${authToken}`,
    "X-API-Key": `Bearer ${authToken}`,
    Accept: "application/json",
  };
  if (orgId) headers[orgHeaderName] = orgId;
  const init = { method: record.method, headers };
  if (body !== undefined && record.method !== "GET" && record.method !== "HEAD") {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }

  try {
    const res = await fetch(url, init);
    telemetry.statusCode = res.status;
    telemetry.duration = Date.now() - start;

    const text = await res.text();
    let data;
    try {
      data = text ? JSON.parse(text) : undefined;
    } catch {
      data = text;
    }

    if (!res.ok) {
      log(`${record.method} ${url} -> ${res.status}`);
      return {
        success: false,
        statusCode: res.status,
        error: `Request failed with status ${res.status}`,
        errorDetails: data,
        telemetry,
      };
    }
    return { success: true, statusCode: res.status, data, telemetry };
  } catch (e) {
    telemetry.duration = Date.now() - start;
    telemetry.error = e.message;
    return { success: false, error: `Network error: ${e.message}`, telemetry };
  }
}
