# spare-platform

A self-contained **OpenAPI → MCP** server that unifies every Spare public API spec
behind the same three meta-tools Spare's official gateway exposes — so it's a drop-in
replacement for the `spare-api` plugin, but it surfaces **everything**, not just Core.

Out of the box this bundles all five public specs — **605 operations, 0 operationId conflicts**:

| Product | Status | Ops | Spec source |
|---------|--------|-----|-------------|
| Core operations (riders, requests, duties, fleets, services, zones, denials, …) | ✅ bundled | 302 | `specs/Open.oas.json` |
| EAM (Enterprise Asset Management: assets, work orders, …) | ✅ bundled | 241 | `specs/Eam.oas.json` |
| Engage (eligibility: cases, case types, assessments, certifications, appointments) | ✅ bundled | 59 | `specs/Engage.oas.json` |
| Analytics | ✅ bundled | 3 | `specs/Analytics.oas.json` |
| Recurring Jobs | ✅ bundled | 0 | `specs/RecurringJob.oas.json` (public spec currently exposes no operations) |
| Fixed Route | ⏸ placeholder | — | no public endpoints yet |
| Resolve (customer complaints) | ⏸ placeholder | — | no public endpoints yet |

## Why this exists

Spare doesn't have one gateway that indexes every product. The main API service mounts an
MCP at `/v1/mcp` over the Core spec only; **Engage and EAM each mount their own separate MCP
plugin** on their own services, and each can be policy-disabled per region. So the Core-only
`spare-api` plugin can't see Engage/EAM endpoints.

This server sidesteps that: it loads the OpenAPI **specs** directly, merges every operation
into one index, and calls the real REST API itself. It works regardless of which product MCPs
are enabled server-side, and adding a new product is a one-line config change.

## Troubleshooting

**`Failed to parse URL from ${SPARE_API_BASE_URL}/v1/...`** — the MCP env vars weren't set,
so the harness passed the literal `${SPARE_API_BASE_URL}` placeholder. Fixed in v1.0.1: the
server now ignores blank/placeholder values and defaults the base URL to UAT. The only var you
must provide is `SPARE_API_KEY`, read from the host environment:

```bash
export SPARE_API_KEY=spk_your_key_here
# optional: export SPARE_API_BASE_URL=https://api.sparelabs.com   # prod; defaults to UAT
```

Then restart your client (Claude Code / Cowork). In Claude Code the key is read from the shell
that launched it — add the export to your shell profile to persist it. (The Cowork desktop
installer prompts for the key via the MCPB manifest instead.)

**`SPARE_API_KEY is not set`** — same fix: export the key and restart.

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
| `using-spare-mcp` | How to call the three tools correctly (objects not strings, types, discovery flow). Applies to every product. |
| `list-data` | Pagination conventions for `LIST-*` / list endpoints. |
| `engage-eligibility` | Engage workflows — cases, case types, assessments, certifications, appointments. |
| `eam-assets` | EAM workflows — assets, asset conditions, inspections, work orders (dot-notation operationIds). |
| `analytics-exports` | Analytics export reports — driver metric report, driver report, ridership. |

## Install

**Marketplace / `.plugin` (recommended).** Install `spare-platform.plugin` from your
marketplace (or via the file's install button). All five specs are bundled, so there's
no fetch step. A marketplace entry looks like:

```json
{
  "name": "spare-platform",
  "source": "./spare-platform",
  "description": "Unified Spare platform access (Core, EAM, Engage, Analytics)."
}
```

You'll be asked for `SPARE_API_KEY` on install. Set `SPARE_API_BASE_URL` to switch
environments (defaults to UAT).

**Manual / from source.**

```bash
npm install
npm run selftest   # boots the engine and exercises the tools offline
```

Then configure the MCP: rename `mcp.json` → `.mcp.json` (it ships as `mcp.json` only
because the build environment blocks writing dotfiles). The packaged `.plugin` already
contains the correct `.mcp.json`, so this step is only for running the raw folder.

### Environment variables

| Var | Required | Default | Purpose |
|-----|----------|---------|---------|
| `SPARE_API_KEY` | yes | — | Org API key (Settings → Advanced → Create API Key). `Bearer ` prefix optional. |
| `SPARE_API_BASE_URL` | no | `https://api.uat.sparelabs.com` | Origin to call. Set to `https://api.sparelabs.com` for production, or a regional host. |
| `SPARE_MCP_READONLY` | no | (off) | Set to `true` to block all non-GET operations — safe exploration. |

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

Org/admin/SimCity endpoints use a Spare session/superAdmin bearer (via `set_api_key` or `SPARE_API_KEY`), not an `spk_` key. Org-scoped reads/writes take `params.query.__organizationId`, sent as a header (`SPARE_ORG_HEADER`, default `x-spare-organization` — confirm per environment). Demo-content writes auto-run only for `isTestOnly` orgs on UAT; never prod, never destructive. Content rules: drivers use username+PIN AND email+password; vehicles always carry a vehicleType. See the `using-spare-mcp` skill.
