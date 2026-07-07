---
name: setup-eligibility
description: Bulk-build a Spare Engage eligibility demo end-to-end so the application -> assessment -> certification -> booking-bridge story demos immediately. Creates case statuses, case types (with tags + rider object links), forms/assessments, case forms, filled cases across statuses, applicant riders, and memberships. Use when the user says "set up an eligibility demo", "build Engage from scratch", "create case types and forms for a demo", "bulk create cases", "stand up paratransit eligibility for [agency]", or asks to populate a UAT org for an Engage/eligibility demo. UAT test orgs only.
---

# Set up Eligibility (Engage) from scratch

Read `using-spare-mcp` and `engage-eligibility` first (Engage three-tier form fill, key-map-at-creation practice, auth/org-scoping/UAT policy). Inspect schemas with `endpoint_getDoc` before bulk POSTs. Idempotent: search existing by name first.

## Preconditions
- Target org `isTestOnly === true` on UAT; confirm via `LIST-organizations`. Set the org API key with `set_api_key`.
- Engage feature flags must be on for the org (check `featureFlags`); if off, flag it - enabling features is a separate action, not part of this recipe.

## Create order
1. Case statuses - `POST-engage-case-statuses`. A realistic pipeline: New, In Review, Functional Assessment, Approved, Denied, Expired. Capture the returned ids in a key map.
2. Case types - `POST-engage-caseTypes` (e.g. ADA Paratransit Eligibility, Recertification, Travel Training). Add tags via `POST-engage-case-type-tags`; enable rider linking via `POST-engage-caseTypeObjectLink` so cases bridge to riders.
3. Forms / assessments - `POST-engage-forms` (paper-application digitization + functional assessment). Preserve field labels and option lists. Then `POST-engage-case-forms` to attach forms to the case types.
4. Applicant riders - `POST-rider` (demo rider persona per `references/org-conventions.md`, plus a varied set: different eligibility/accessibility).
5. Filled cases - `POST-engage-cases` spread ACROSS the statuses (some New, some In Review, some Approved/Expired) so the dashboard and automations look real. Fill form responses, attach tags (`POST-engage-case-tags`) and rider links (`POST-engage-caseObjectLinks`). Optionally `POST-engage-cases-apply-triage`.
6. Memberships (the bridge to booking) - set rider eligibility type + expiration; use `POST-groupMemberships` for conditional eligibility groups (distance, travel-trained).

## After
Verify by re-GETting, not by self-reporting: re-run the LIST ops and compare actual counts per object (statuses, case types, forms, cases by status, riders, memberships) against the intended plan — optionally via a subagent — then report with ids. Auto-execute in UAT test orgs; never prod, never destructive.

## Field gotchas (from real runs)
- `displayIdPrefix` is REJECTED on `product: "engage"` case types ("Display ID prefix can only be set for Resolve case types"). Only set it for Resolve. For eligibility (engage) case types, omit it.
- Case statuses require a `caseTypeId` (statuses belong to a case type) plus `label`, `key`, `order` (lexicographic string e.g. "a","b","c"), `theme`, and `stage` (create accepts only `inProgress` or `done`). Create the case type first, then its statuses.


## Spreading cases across statuses + cleanup
See `engage-eligibility` → "Spreading cases across statuses + cleanup (from real runs)" for the PATCH-status spread pattern and the archive-not-delete teardown.
