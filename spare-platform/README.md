# spare-platform

A self-contained **OpenAPI → MCP** server that unifies every Spare public API spec
behind the same three meta-tools Spare's official gateway exposes — so it's a drop-in
replacement for the `spare-api` plugin, but it surfaces **everything**, not just Core.

Out of the box this bundles every spec below — **619 operations, 0 operationId conflicts**:

| Product | Status | Ops | Spec source |
|---------|--------|-----|-------------|
| Core operations (riders, requests, duties, fleets, services, zones, denials, …) | ✅ bundled | 302 | `specs/Open.oas.json` |
| EAM (Enterprise Asset Management: assets, work orders, …) | ✅ bundled | 241 | `specs/Eam.oas.json` |
| Engage (eligibility: cases, case types, assessments, certifications, appointments) | ✅ bundled | 59 | `specs/Engage.oas.json` |
| Custom Schemas — **Engage form fields** (`/customSchemas/fields`) | ✅ bundled | 5 | `specs/CustomSchemas.oas.json` (hand-authored; not in the public OAS) |
| Analytics | ✅ bundled | 3 | `specs/Analytics.oas.json` |
| Recurring Jobs | ✅ bundled | 0 | `specs/RecurringJob.oas.json` (public spec currently exposes no operations) |
| Organizations + Simulations (UAT-only) | ✅ bundled | 9 | `specs/Admin.oas.json`, `specs/Simulations.oas.json` (hand-authored, pinned to UAT) |
| Fixed Route | ⏸ placeholder | — | no public endpoints yet |
| Resolve (customer complaints) | ⏸ placeholder | — | no public endpoints yet |

> **Engage form fields are creatable via the API.** A form's input fields are Core custom-schema fields on the form's `fieldGroupId`. `POST-customSchemas-field` creates them; `LIST-customSchemas-fields` reads them. See the `engage-eligibility` skill for the build order and gotchas (the `order` "no trailing `a`" rule, list `limit ≤ 50`, no field-group filter).

## Why this exists

Spare doesn't have one gateway that indexes every product. The main API service mounts an
MCP at `/v1/mcp` over the Core spec only; **Engage and EAM each mount their own separate MCP
plugin** on their own services, and each can be policy-disabled per region. So the Core-only
`spare-api` plugin can't see Engage/EAM endpoints.

This server sidesteps that: it loads the OpenAPI **specs** directly, merges every operation
into one index, and calls the real REST API itself. It works regardless of which product MCPs
are enabled server-side, and adding a new product is a one-line config change.

## Troubleshooting

**Connector won't connect / "can't find the connector" (Cowork).** As of **v1.11.0** the MCP
server runs **inside the Cowork environment** (which ships Node), exactly like the checkmate and
encore plugins run their Python servers. You do **not** need Node installed on your Mac. If a
brand-new install still won't connect, fully quit and reopen Cowork, start a new chat, and test
`endpoint_search q: "rider"`. (Earlier 1.10.x builds shipped a desktop-extension `manifest.json`
that could launch the server on the host and require host Node — that's gone in 1.11.0.)

**No key needed to explore.** `endpoint_search` and `endpoint_getDoc` work with no key. For live
calls (`endpoint_callByOperationId`), just paste your `spk_...` key into chat — Claude registers
it with `set_api_key` for the session (held in memory, never written to disk). You can also set
`SPARE_API_KEY` in the connector env for unattended/scheduled runs.

**`SPARE_API_KEY is not set` / "No Spare API key set"** — paste your key in chat (→ `set_api_key`)
or set the `SPARE_API_KEY` env var, then retry the call.

## Naming convention (avoiding confusion with `spare-api`)

There are two Spare API plugins, and they should be easy to tell apart:

| | Plugin name | Scope | Tools appear as |
|---|---|---|---|
| Legacy | `spare-api` | Core only | `mcp__spare-api__endpoint_search` |
| This | `spare-platform` | All products (Core, EAM, Engage, Analytics, …) | `mcp__spare-platform__endpoint_search` |

The convention is **`spare-<scope>`**: `spare-api` = Core only, `spare-platform` = the whole platform.

Three deliberate choices keep things unambiguous:

1. **Distinct MCP server id (`spare-platform`).** MCP namespaces every tool as `mcp__<serverId>__<tool>`, so this plugin's tools are addressed as `mcp__spare-platform__endpoint_search` — no hard clash with `spare-api`'s tools even if both happen to be installed.
2. **Canonical tool names kept (`endpoint_search` / `endpoint_getDoc` / `endpoint_callByOperationId`).** They match Spare's official convention so existing skills work unchanged. Disambiguation happens *inside* results via the `product` field (`core`, `eam`, `engage`, `analytics`, …), telling you which API an endpoint belongs to.
3. **Supersede, don't stack.** `spare-platform` is a strict superset of `spare-api`. Install one, not both — running both just shows two near-identical toolsets. Uninstall/disable `spare-api` when you adopt this.

## How it works

```
specs.config.json   ── registry: which products, which spec files, which base URL
        │
        ▼
src/specRegistry.js ── loads + merges enabled specs (missing files are skipped, server still boots)
src/operationIndex.js ── one operationId index across all products  → endpoint_search / endpoint_getDoc
src/httpExecutor.js  ── builds the URL, adds auth, calls the API     → endpoint_callByOperationId
index.js            ── MCP stdio server exposing the 3 tools
```

The three tools are identical to Spare's gateway, so existing skills work unchanged:

- `endpoint_search` — find endpoints by keyword across all products (results tag each with `product`)
- `endpoint_getDoc` — full parameters / body / responses / URL for one operationId
- `endpoint_callByOperationId` — execute a call (`params.query`, `params.path`, `body`)

## Skills included

| Skill | Purpose |
|-------|---------|
| `using-spare-mcp` | How to call the tools correctly (objects not strings, types, discovery flow), auth, pagination conventions, org-scoping, and analytics export reports. Applies to every product. (Absorbs the former `list-data` and `analytics-exports` skills.) |
| `bulk-operations` | Bulk create/update/delete via `endpoint_batchCall` and filter-based mutation via `endpoint_bulkByQuery` (dry-run doctrine, confirmation gates). |
| `engage-eligibility` | Engage workflows — cases, case types, assessments, certifications, appointments, and **creating/listing form fields** via custom schemas. |
| `eam-assets` | EAM workflows — assets, asset conditions, inspections, work orders (dot-notation operationIds). |
| `setup-demand-response` / `setup-eam` / `setup-eligibility` / `setup-resolve` | Build a product demo org from scratch in a UAT test org. |
| `rebuild-transit-day` / `rebase-duties` / `org-snapshot` | Rebuild an agency's operating day for simulation, shift duties to a new date, snapshot/reset an org. |
| `replicate-from-sample` | Recreate dropped-in Spare content exactly in a UAT demo org. |

Persona/org demo constants used by the setup skills live in `references/org-conventions.md` (a snapshot — edit for your org/user).

## Install

**Marketplace (recommended).** Install **spare-platform** from the SE marketplace. Every spec is
bundled (and `node_modules` is committed), so there's **no fetch step and no Node install** — the
server runs inside Cowork's own environment. A marketplace entry looks like:

```json
{
  "name": "spare-platform",
  "source": "./spare-platform",
  "description": "Unified Spare platform access (Core, EAM, Engage, Analytics)."
}
```

**Providing your key.** There's no install-time form. Discovery works with no key; for live calls,
**paste your `spk_...` key into chat** and Claude registers it (`set_api_key`) for the session. To
run unattended (e.g. scheduled), set `SPARE_API_KEY` in the connector env instead. Set
`SPARE_API_BASE_URL` to switch environments (defaults to UAT).

**Manual / from source.**

```bash
npm install
npm run selftest   # boots the engine and exercises the tools offline
```

The folder already contains a correct `.mcp.json` (standard `mcpServers` shape, `command: node`,
runs in the VM). No dotfile rename needed.

### Environment variables

| Var | Required | Default | Purpose |
|-----|----------|---------|---------|
| `SPARE_API_KEY` | no | — | Org API key (Settings → Advanced → Create API Key). Optional: discovery is keyless and you can paste the key in chat (`set_api_key`). Set it in env for unattended runs. `Bearer ` prefix optional. |
| `SPARE_API_BASE_URL` | no | `https://api.uat.sparelabs.com` | Origin to call. Set to `https://api.sparelabs.com` for production, or a regional host. |
| `SPARE_MCP_READONLY` | no | (off) | Set to `true` to block all non-GET operations — safe exploration. |
| `SPARE_ADMIN_TOKEN` | no | — | superAdmin/master token for admin-scoped specs (org enumeration, simulations). Optional. |
| `SPARE_ALLOW_PROD_WRITES` | no | (off) | **UAT write-guard override.** By default the server refuses every non-GET/HEAD request whose resolved host is not `*.uat.sparelabs.com`, to protect production data. Set to `true` only when you intentionally need to write against production or another host. Reads are always allowed. |
| `SPARE_ORG_HEADER` | no | `x-spare-organization` | Header name used to carry `__organizationId` org-scoping. See the warning below. |

The origin you set is used for **all** products; each spec contributes only its path prefix
(e.g. `/v1`). A product on a different host (EAM) can override with a per-entry `baseUrl`.

## Fetching specs

`scripts/fetch-specs.mjs` reads each product's `source` in `specs.config.json`:

- `github` — pulled via the GitHub Contents API. The Spare repo is private, so set a token:
  ```bash
  GITHUB_TOKEN=ghp_xxx npm run fetch-specs            # all enabled products
  GITHUB_TOKEN=ghp_xxx node scripts/fetch-specs.mjs engage   # just one
  ```
- `url` — pulled directly from a URL.
- `file` — copied from a local path.

If you can't fetch (no token, restricted network), just drop the OAS JSON into `specs/`
under the `file` name in the registry — the server loads whatever is present and skips the rest.

Core is **bundled** already (`specs/Open.oas.json`), so the server is useful out of the box;
a tiny `specs/Open.sample.oas.json` is the fallback if the real Core file is ever missing.

## Adding a product later (Fixed Route, Resolve, EAM, …)

This is the scalable bit. To add a product:

1. Add an entry to `specs.config.json`:
   ```json
   {
     "name": "fixed-route",
     "title": "Fixed Route",
     "enabled": true,
     "file": "specs/FixedRoute.oas.json",
     "source": { "type": "github", "repo": "sparelabs/spare", "ref": "master", "path": "lib/.../FixedRoute.oas.json" }
   }
   ```
   (For a product on its own host, add `"baseUrl": "https://<host>"`.)
2. `npm run fetch-specs fixed-route` (or drop the file in `specs/`).
3. Restart the MCP.

Its operations are now discoverable through the same `endpoint_search`. No code changes.

Fixed Route and Resolve ship as **disabled placeholders** — flip `enabled` to `true` and add a
`source` once their endpoints exist.

## Notes

- This supersedes the Core-only `spare-api` plugin. Don't run both — they expose the same tool
  names and would collide. Uninstall `spare-api` (or disable it) when you enable this.
- The server does light request shaping and lets the API be the source of truth for validation
  (the API returns precise 4xx errors, surfaced in the tool result's `errorDetails`).
- `endpoint_callByOperationId` returns `{ success, statusCode, data | error, errorDetails, telemetry }`.

## Organizations & simulations (UAT-scoped)

Adds organization-discovery (`LIST-organizations`, `GET-organization`, `LIST-global-organizations`, `GET-global-organization`) and SimCity simulation endpoints (`LIST-/GET-/POST-/PATCH-/PUT-simulation`). These two groups are pinned to UAT via a per-spec `baseUrl` in `specs.config.json`, so they only ever call `api.uat.sparelabs.com`; the other products still honor `SPARE_API_BASE_URL`. Writes (sim create/update, org content) should be confirmed before running — see the `using-spare-mcp` skill.

## Demo-org setup, org-scoping & auth

Credentials go to two different tools: org API keys (`spk_...`) to **`set_api_key`** (env: `SPARE_API_KEY`) for org content, and the superAdmin/master session token to **`set_admin_token`** (env: `SPARE_ADMIN_TOKEN`) for admin-scoped specs (org enumeration, simulations — `spk_` keys are rejected there). Org-scoped reads/writes under an admin token take `params.query.__organizationId`, sent as a header.

> **Warning — org-scoping header name unverified.** The default header name `x-spare-organization` is a guess that has not been confirmed against a live request. Verify it in your environment (inspect a real org-scoped request from the admin console) and override with the `SPARE_ORG_HEADER` env var if it differs.

Demo-content writes auto-run only for `isTestOnly` orgs on UAT; never prod, never destructive (and the UAT write-guard blocks non-UAT writes unless `SPARE_ALLOW_PROD_WRITES=true`). Content rules: drivers use username+PIN AND email+password; vehicles always carry a vehicleType. See the `using-spare-mcp` skill.
