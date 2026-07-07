---
name: using-spare-mcp
description: This skill applies whenever interacting with Spare. It covers the Spare Platform MCP connector's tool-calling conventions, authentication (API keys vs superAdmin token), pagination, org-scoping, and analytics exports, across all Spare products (Core, Analytics, Engage, EAM, ...).
---

# Interacting with Spare via the MCP Connector

All Spare interactions go through the Spare Platform MCP connector — never call Spare APIs directly via HTTP or curl. Pass parameters as real JSON objects, never as serialized strings. Respect schema types: numbers as numbers, booleans as booleans, arrays as arrays (check with `endpoint_getDoc`).

## Tools and workflow

| Tool | Purpose |
|------|---------|
| `set_api_key` | Register an org API key (`spk_...`) for the session |
| `set_admin_token` | Register a master/superAdmin session token for admin-scoped specs |
| `endpoint_search` | Find endpoints by keyword across all products (`q` required; optional `methods`, `tags`, `limit`, `offset`) |
| `endpoint_getDoc` | Full parameters / body schema / responses for one operationId |
| `endpoint_callByOperationId` | Execute one call: `params: { query, path }` plus `body` for writes |
| `endpoint_batchCall` | Bulk-run one operationId across many records (see `bulk-operations`) |
| `endpoint_bulkByQuery` | Mutate all records matching filters; dry-run by default (see `bulk-operations`) |

Flow: `endpoint_search` → `endpoint_getDoc` → call. Results carry a `product` field (`core`, `eam`, `engage`, `analytics`, ...). Never loop `endpoint_callByOperationId` for bulk work — load the `bulk-operations` skill.

If legacy `mcp__spare-api__*` tools are also visible, prefer `spare-platform` (the superset) and tell the user once they can uninstall `spare-api`.

## Auth — which credential goes where

- **Org API keys (`spk_...`) go to `set_api_key`** (or the `SPARE_API_KEY` env for unattended runs). They authenticate org content: riders, requests, vehicles, cases, assets, etc. If the user pastes an `spk_...` key in chat, call `set_api_key` immediately. Held in memory only — never echo it back or write it to a file.
- **Master/superAdmin session tokens (JWT) go to `set_admin_token`** (or `SPARE_ADMIN_TOKEN`). Used only for admin-scoped specs — organization enumeration and simulations. If no admin token is set, those specs fall back to the org key.
- Discovery (`endpoint_search` / `endpoint_getDoc`) needs no credential. Each call picks the right credential by spec automatically, so one session can hold both.

## Pagination (LIST-* endpoints)

Always set `limit` and `skip`; filter server-side where possible.

- **Interactive browsing** (inspecting data in conversation): start with `limit` 2–5 to learn the response shape, then page at 10–50. `skip = page * limit`; many responses include a `total`.
- **Bulk scans** (enumerate/mutate everything matching a filter): don't hand-page. Use `endpoint_bulkByQuery`, which pages the LIST op itself at `pageSize` 200 (the server max).

## Org-scoping with an admin token

Org-scoped endpoints return `MissingOrganizationError` under an admin token unless you name the target org: pass `params.query.__organizationId = "<orgId>"`. The connector strips it from the query and sends it as a header (`SPARE_ORG_HEADER` env, default `x-spare-organization` — this header name is unverified; confirm it against a real request in your environment).

## Organization & simulation endpoints (UAT-scoped) and write policy

The org-discovery (`LIST-organizations`, `GET-organization`, ...) and SimCity simulation endpoints are pinned to UAT in `specs.config.json`, so they only ever hit `api.uat.sparelabs.com`. Additionally, the server itself blocks all non-GET requests to any non-UAT host unless `SPARE_ALLOW_PROD_WRITES=true` is set.

- **Confirm every write.** Before any `POST`/`PATCH`/`PUT`, state the org (name + id), the operation, and the payload, and get the user's go-ahead. `LIST-*`/`GET-*` are read-only discovery.
- **Auto-write is allowed only when both hold:** the target org has `isTestOnly === true` and calls resolve to the UAT host. Never prod, never destructive, never change permissions.
- Demo-prep flow: enumerate orgs → inspect features/content → recommend an org → set up with per-change confirmation. A SimCity sim takes ~24h to be ready — create it well ahead.

## Content rules (when creating demo content)

- Drivers need both auth methods: username + PIN and email + password.
- Vehicles always carry a `vehicleTypeId` (create/choose the vehicleType first).
- Driver-app demos need a duty (shift) for the demo driver — timing, in-zone locations, and platform demo URLs live in the `setup-demand-response` skill.
- Persona/org defaults (demo rider, driver, vehicle, known-good case) live in `references/org-conventions.md` at the plugin root — a snapshot; edit for your org/user.

## Analytics exports

Analytics exposes three export report operations (product `analytics`, path `/v1/exports/...`): `GET-exports-driverMetricReport`, `GET-exports-driverReport`, `GET-exports-ridership`. Confirm the current set and parameters first (`endpoint_search q: "export"`, then `endpoint_getDoc`) — the set may grow, and parameter names (usually a date range, sometimes fleet/service) must come from the doc, not memory. Request a bounded date range; these are report exports, not live metrics — for raw resource data use Core.

## Product-specific gotchas

Load the matching skill before product work: EAM meter-entry `value` is in the org's display unit, not meters → `eam-assets`; Engage's form-fill patterns and key-map practice → `engage-eligibility`.
