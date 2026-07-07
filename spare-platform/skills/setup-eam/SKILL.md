---
name: setup-eam
description: Build a Spare EAM (maintenance / asset management) demo from scratch so the dashboard, DVIR/inspection, issue-to-work-order, PM scheduling, and parts flows demo immediately. Bulk-creates vehicle types and vehicles (as assets), facility/non-vehicle assets, inspection forms linked to assets, service schedules / PM programs, work orders (scheduled + overdue), and part requests. Use when the user says "set up an EAM demo", "build maintenance from scratch", "create assets and work orders for a demo", "stand up fleet maintenance for [agency]", or asks to populate a UAT org for an EAM demo. UAT test orgs only.
---

# Set up EAM from scratch

Read `using-spare-mcp` and `eam-assets` first (meter-entry units are display units not meters; auth/org-scoping/UAT policy). Inspect schemas with `endpoint_getDoc` before bulk POSTs. Idempotent: search existing by name/identifier first.

## Preconditions
- Target org `isTestOnly === true` on UAT; confirm via `LIST-organizations`. Set the org API key with `set_api_key`.
- EAM feature flags on (eamMaintenance, vehicleInspections, etc.); if off, flag it - do not enable features here.

## Create order
1. Vehicle types - core `POST-vehicleType`, then vehicles - core `POST-vehicle` EACH with a `vehicleTypeId` (never without). Vehicles surface as EAM assets via `eamAssetId`.
2. Assets - `assets.createAsset` for non-vehicle / facility assets (shelters, amenities, equipment) so the asset list and map are populated. Demo asset convention: see `references/org-conventions.md` (plugin root).
3. Inspection forms - create/confirm via `inspectionForms`; link to assets with `assetInspectionForms.updateAssetInspectionForms` (pre-trip / DVIR).
4. PM / service schedules - `serviceSchedules.createServiceSchedule`; attach assets via `serviceProgramAssets.createServiceProgramAsset`. Include at least one overdue reminder so the maintenance page shows action.
5. Work orders - `workOrders.createWorkOrder` (a mix: scheduled, in-progress, and one overdue); add `workOrders.postWorkOrderComment`. Optionally complete one with `workOrders.completeWorkOrder` for history.
6. Parts - `partRequests.createPartRequest` (one pending, to show the request flow).

## After
Verify by re-GETting, not by self-reporting: re-run the LIST ops and compare actual counts (vehicle types, vehicles/assets, facility assets, inspection forms, schedules, work orders by status, part requests) against the intended plan — optionally via a subagent — then report with ids. Auto-execute in UAT test orgs; never prod, never destructive.
