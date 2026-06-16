---
name: eam-assets
description: Use this skill when working with Spare EAM (Enterprise Asset Management) — assets, vehicles, asset condition logs, inspections, work orders, maintenance, and parts/inventory. Triggers when the user mentions assets, fleet maintenance, work orders, inspections, asset conditions, odometer/usage logs, or "EAM". Discover exact operationIds via endpoint_search before calling.
---

# Spare EAM (Enterprise Asset Management) workflows

EAM tracks physical assets (vehicles and equipment), their condition over time, inspections, and maintenance work orders. Its endpoints live under the `eam` product at `/v1/eam/...`.

## Conventions specific to EAM

- **operationId style is dot-notation**, not the Core `VERB-resource` style. Expect ids like `assets.getAssets`, `assets.createAsset`, `assets.getAsset`, `assets.updateAsset`. Always confirm the exact id with `endpoint_search` — don't assume.
- EAM paths already include the `/v1` prefix in the spec; the MCP server handles that automatically, so the resolved URL is `…/v1/eam/...` (never doubled).

## Always discover operationIds first

```
endpoint_search with q: "asset"
endpoint_search with q: "work order"
endpoint_search with q: "inspection"
endpoint_search with q: "asset condition"
endpoint_search with q: "maintenance"
```

Each result has `product: "eam"`. Then read before calling:

```
endpoint_getDoc with operationId: "assets.getAssets"
```

## Common tasks

- **Browse assets** — `q: "asset"` → list/get assets and their attributes. Use `list-data` pagination (`limit`/`skip`).
- **Asset condition / usage** — `q: "asset condition"`, `q: "odometer"`, `q: "usage"` → condition logs and meter readings over time.
- **Inspections** — `q: "inspection"` → inspection records and templates/forms.
- **Work orders / maintenance** — `q: "work order"`, `q: "maintenance"` → create and track maintenance work.

## Cautions

- **Confirm before writing.** Creating/updating assets, work orders, or condition logs changes operational records. Verify the body schema with `endpoint_getDoc` first, and confirm intent.
- **Read-only first.** When exploring, prefer GET endpoints. If the server runs with `SPARE_MCP_READONLY=true`, writes are blocked by design.

## If EAM isn't loaded

If `endpoint_search q: "asset"` returns nothing with `product: "eam"`, the EAM spec isn't present. It ships bundled in `specs/Eam.oas.json`; if missing, run `npm run fetch-specs` or drop the file in `specs/`, then restart the MCP.
