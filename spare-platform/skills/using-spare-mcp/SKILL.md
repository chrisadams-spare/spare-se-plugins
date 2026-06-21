---
name: using-spare-mcp
description: Use this skill whenever interacting with Spare. Covers how to use the Spare Platform MCP connector, proper tool calling conventions, and critical rules for parameter formatting. Works across all Spare products (Core, Analytics, Engage, EAM, ...).
---

# Interacting with Spare via the MCP Connector

All interactions with Spare **must** go through the MCP connector (the Spare Platform MCP server). Do not call Spare APIs directly via HTTP, curl, or any other method. The MCP connector is the single interface for reading, creating, updating, and deleting Spare resources across every product (Core operations, Analytics, Engage eligibility, EAM, and more).

## Core Rules

### 1. Always Use the MCP

Every Spare operation — listing data, creating resources, updating configuration — goes through MCP tool calls. The tools are:

| Tool | Purpose |
|------|---------|
| `set_api_key` | Register a Spare API key for the session (see below) |
| `endpoint_search` | Find available endpoints by keyword (across all products) |
| `endpoint_getDoc` | Get full documentation for a specific endpoint |
| `endpoint_callByOperationId` | Execute an API call against a specific endpoint |
| `endpoint_batchCall` | Bulk-run one operationId across many records in a single call (see the `bulk-operations` skill) |
| `endpoint_bulkByQuery` | Cancel/delete/archive/update all records MATCHING FILTERS — pages the LIST op, extracts ids itself, dry-run by default |

> **Bulk work:** never loop `endpoint_callByOperationId`. For many records use `endpoint_batchCall`; to mutate everything matching a filter (e.g. "cancel all requests for a service on a date") use `endpoint_bulkByQuery` instead of hand-extracting ids. Load the `bulk-operations` skill.

> **If you also see `spare-api` tools** (`mcp__spare-api__*`): that's the legacy Core-only connector. Prefer `spare-platform` — it's the superset — and tell the user once that they can uninstall `spare-api` so there aren't two near-identical Spare toolsets.

### Providing the API key

`endpoint_search` and `endpoint_getDoc` work with no key. `endpoint_callByOperationId` needs one. The key can come from the server environment (`SPARE_API_KEY`, set at install/launch) OR be provided in the session:

- **If the user pastes or provides an `spk_...` key in chat, immediately call `set_api_key` with it**, then proceed. It's held in memory for the running server only (never written to disk or logged) and overrides any environment key.
- If a call returns "No Spare API key set", ask the user for their key (or have them set `SPARE_API_KEY`), call `set_api_key`, and retry.
- Never echo the full key back to the user; never write it to a file.

### Product-specific gotchas

Load the matching skill before EAM or Engage work: meter-entry `value` is in the org's display unit, not meters → `eam-assets`; Engage's three-tier form fill, the one-sweep efficiency pattern, and the capture-a-key-map-at-creation practice → `engage-eligibility`.

### 2. Never Serialize JSON — Pass Real Objects

This is the single most important rule. When calling MCP tools, all parameters must be **actual JSON objects**, never stringified/serialized JSON.

**Correct** — `params` is a real object:
```
endpoint_callByOperationId with operationId: "LIST-riders"
params: { "query": { "limit": 5, "skip": 0 }, "path": {} }
```

**Wrong** — `params` is a serialized string:
```
endpoint_callByOperationId with operationId: "LIST-riders"
params: "{\"query\":{\"limit\":5,\"skip\":0},\"path\":{}}"
```

This applies at **every level**. If a property expects an object value, pass the object directly — do not stringify it (e.g. a GeoJSON `requestedPickupLocation` must be a real object, not a string).

### 3. Respect Parameter Types

Pass values using their **actual type**: numbers as numbers (`5`, not `"5"`), booleans as booleans (`true`, not `"true"`), arrays as arrays (`["GET","POST"]`, not `"GET,POST"`). Check the schema type for every parameter with `endpoint_getDoc`.

### 4. Recognize the Serialization Error

If you receive `No such tool available: ...`, you almost certainly serialized a JSON object into a string. Re-examine the call and make sure every parameter is a proper object.

## How to Use the MCP

### Finding Endpoints

```
endpoint_search with q: "riders"
```

`endpoint_search` schema:

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `q` | string | Yes | — | Search query |
| `methods` | string[] | No | — | Filter by HTTP methods, e.g. `["GET","POST"]` |
| `tags` | string[] | No | — | Filter by OpenAPI tags |
| `includeDeprecated` | boolean | No | false | Include deprecated endpoints |
| `limit` | number | No | 20 | Max results |
| `offset` | number | No | 0 | Results to skip |

Results include a `product` field (`core`, `analytics`, `engage`, ...) so you can tell which Spare product an endpoint belongs to.

### Reading Endpoint Documentation

```
endpoint_getDoc with operationId: "LIST-riders"
```

Returns parameters, body schema, responses, and the resolved URL template.

### Calling Endpoints

```
endpoint_callByOperationId with operationId: "<OPERATION-ID>"
params: { "query": { ... }, "path": { ... } }
body: { ... }
```

- `params` is an object with `query` and/or `path` sub-objects.
- `body` is the request payload for write operations.
- Both must be real objects, never serialized strings.

## Quick Reference

| Do | Don't |
|----|-------|
| Pass objects directly | Stringify/serialize objects |
| Numbers as numbers, booleans as booleans, arrays as arrays | Everything as strings |
| Use `endpoint_search` with `q:` | Guess parameter names |
| Use `endpoint_getDoc` before calling | Assume shapes/types |
| Use the MCP for all Spare interactions | Call APIs via curl/fetch directly |

## Organization & simulation endpoints (UAT-scoped)

This connector includes organization-discovery and SimCity simulation endpoints that are not part of Spare's public OAS:

- Organizations: `LIST-organizations`, `GET-organization`, `LIST-global-organizations`, `GET-global-organization`
- Simulations: `LIST-simulations`, `GET-simulation`, `POST-simulation`, `PATCH-simulation`, `PUT-simulation`

These two spec groups are **pinned to UAT** in `specs.config.json` (per-spec `baseUrl`), so they can only ever hit `api.uat.sparelabs.com` regardless of `SPARE_API_BASE_URL` — they will never touch production. (The other products still honor `SPARE_API_BASE_URL` as before.)

**Confirm every write.** `POST-*`/`PATCH-*`/`PUT-*` (creating an org's content, creating or updating a simulation) change real UAT data. Before any such call: state the org (name + id), the operation, and the payload, get the user's explicit go-ahead, and never batch writes across orgs without confirming each. Treat all `LIST-*`/`GET-*` as read-only discovery.

**Demo-prep flow:** enumerate orgs (`LIST-organizations`) → inspect features (`GET-featureEnablement`) and content (`LIST-riders`/`LIST-vehicles`/...) to gauge fit and staleness → recommend an org → set up only with per-change confirmation. A SimCity sim can take ~24h to be ready, so create it well ahead of the demo.

## Demo-org setup (UAT) — auth, org-scoping, and content rules

### Auth
Spare's org/admin/SimCity endpoints authenticate with a **user session / superAdmin bearer token**, not an `spk_` API key (API keys are rejected on these endpoints). Provide the token via `set_api_key` (held in memory for the session only) for interactive use, or via the `SPARE_API_KEY` env in the connector config for unattended/scheduled runs. The organization-enumeration and simulation specs are pinned to UAT, so they can only ever hit `api.uat.sparelabs.com`.

### Org-scoping
Org-scoped endpoints (riders, drivers, vehicles, services, ...) are not tied to the token's identity for an admin/superAdmin token, so they return `MissingOrganizationError` unless you name the target org. Pass it as `params.query.__organizationId = "<orgId>"`; the connector strips it from the query and sends it as a header. The header name defaults to `x-spare-organization` and is overridable with the `SPARE_ORG_HEADER` env — confirm the exact header for your Spare environment from a real org-scoped request.

### Auto-write policy (UAT test/demo orgs)
Setting up demo content may proceed **automatically** ONLY when both hold: the target org has `isTestOnly === true`, and calls resolve to the UAT host. This is the demo-prep automation's job and is pre-authorized for that scope. For any non-test org, or production, confirm every write first. Never delete or overwrite existing config, never change permissions, never trigger a production rollout. Reads are always safe.

### Content rules (whenever creating demo content)
- Drivers must be created with BOTH auth methods: username + PIN AND email + password.
- Vehicles must ALWAYS be created with a vehicleType (ensure/choose a vehicleType first; never create a vehicle without one).
- Reuse path: identify the EXACT rider, driver, and vehicle/asset for each demo segment, and create any missing content so the org is fully demo-ready.
- Build path (high-value): create everything from scratch (service + zone(s), riders, drivers, vehicles, assets) and, for Demand Response, a SimCity simulation — a sim needs ~24h to be ready, so only build one when the demo is more than ~24h out.

### Dual credentials (master token + org key)
The connector can hold two credentials at once: a per-org API key (`set_api_key` / `SPARE_API_KEY`) for org content, and a master/superAdmin token (`set_admin_token` / `SPARE_ADMIN_TOKEN`) used ONLY for admin-scoped specs (organization enumeration and simulations, marked `auth: "admin"` in specs.config.json). Each call automatically picks the right credential by spec, so a single session can enumerate orgs with the master token and read/write a chosen org's content with that org's key. If no master token is set, admin specs fall back to the org key.

- Driver-app demos need a shift: if the flow shows the Driver app, ensure a duty (`POST-duty`) exists tied to the demo driver, with a vehicle (that has a vehicleType) + fleet, start/end times covering the demo window, and start/end duty locations INSIDE the service zone. No duty means nothing to log into or drive; a start/end outside the service area misbehaves on the live map and driver app.

- Driver shift timing: schedule the duty to START at the demo time, never backdated. A start in the past auto-starts and locks the duty, so the driver can't start it live - and the driver starting the shift live during the demo is what triggers the pre-trip (and post-trip) inspection.

- Account for AE intros: the product demo starts ~15-20 min after the calendar time (intros/recaps), so schedule the driver shift to start ~15-20 min after the calendar start - not at the calendar time.

## Platform demo URLs (per-agency tab set)
The admin console is `platform.sparelabs.com` (production console; it loads UAT test orgs too). The org ROUTE TOKEN is the FIRST 5 CHARACTERS of the org id (find the id via LIST-organizations with the master token; e.g. org `25db04d8-...` -> token `25db0`). Page conventions:
- Under `/launch/`: `/<token>/launch/liveMap`, `/launch/services`, `/launch/riders`, `/launch/requests/new` (book a ride), `/launch/duties`, `/launch/vehicles`, `/launch/zones`, `/launch/fleets`.
- Top-level: `/<token>/eam`, `/<token>/analytics/home`, `/<token>/engage/cases`.
Build a per-agency "demo tabs" set by mapping the flow's segments to these routes (Service config -> /launch/services, Book a ride -> /launch/requests/new, Live Map -> /launch/liveMap, Maintenance -> /eam, Reporting -> /analytics/home, Eligibility/Resolve -> /engage/cases). Put the list in the demo note (labelled with the agency) so it can be opened any time, and/or open them before the demo with `open -a 'Google Chrome' <url1> <url2> ...` via osascript. The SE is already logged into the prod console, so the tabs load authenticated.
