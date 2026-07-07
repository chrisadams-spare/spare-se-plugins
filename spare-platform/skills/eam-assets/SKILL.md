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

- **Browse assets** — `q: "asset"` → list/get assets and their attributes. Use the `using-spare-mcp` pagination conventions (`limit`/`skip`).
- **Asset condition / usage** — `q: "asset condition"`, `q: "odometer"`, `q: "usage"` → condition logs and meter readings over time.
- **Inspections** — `q: "inspection"` → inspection records and templates/forms.
- **Work orders / maintenance** — `q: "work order"`, `q: "maintenance"` → create and track maintenance work.

## Creating an asset (`assets.createAsset`)

Only `identifier` is required. For a **vehicle**, GET `assetTypes.getAssetTypes` first and use the built-in **"Vehicle"** assetTypeId (`hasMeterReading: true`). Useful fields: `make`, `model`, `year`, `vinSn`, `licensePlate`, `color`, `status` (`active` / `inactive` / `inMaintenance` / `outOfService` / `sold`), `criticality` (1–5), `assignedToUserId` (an **existing** driver/user id — never create drivers or vehicles just to have something to assign).

## Odometer / meter entries (`meterEntries.createMeterEntry`)

Fields: `assetId`, `timestamp` (unix **seconds**), `value`, `sourceType: "manual"`. Patchable via `meterEntries.updateMeterEntry`.

> **Unit quirk — confirm the org's unit before writing a reading.** `value` is in the **org's display unit** (e.g. miles), NOT meters — despite the `rollingAverageMetersPerDay.perDayM` field name. A 48,000-mile odometer is `value: 48000`, never a meters conversion (~77,000,000 would show as 77M miles).

> **Stale-response quirk.** Right after a meter-entry create, the asset's `lastValidMeterEntry` may still echo `null` in the response. It DID register — re-GET the asset to confirm rather than re-writing. (Spare PATCH/echo responses can lag.)

## Cautions

- **Confirm before writing.** Creating/updating assets, work orders, or condition logs changes operational records. Verify the body schema with `endpoint_getDoc` first, and confirm intent.
- **Read-only first.** When exploring, prefer GET endpoints. If the server runs with `SPARE_MCP_READONLY=true`, writes are blocked by design.

## If EAM isn't loaded

If `endpoint_search q: "asset"` returns nothing with `product: "eam"`, the EAM spec isn't present. It ships bundled in `specs/Eam.oas.json`; if missing, run `npm run fetch-specs` or drop the file in `specs/`, then restart the MCP.
