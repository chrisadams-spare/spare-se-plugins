---
name: setup-resolve
description: Build a Spare Resolve (customer complaints / case management) demo from scratch so the intake -> triage -> SLA -> linked-request -> dashboard story demos immediately. Bulk-creates Resolve case types (with a COM-style display-id prefix), case statuses, intake forms, and filled complaint cases across statuses/sources, linked to requests and riders. Use when the user says "set up a Resolve demo", "build complaints from scratch", "create case types and complaint cases for a demo", "stand up Resolve for [agency]", or asks to populate a UAT org for a Resolve/complaints demo. UAT test orgs only.
---

# Set up Resolve from scratch

Resolve runs on the same Engage case infrastructure as eligibility, with `product: "resolve"`. Read `using-spare-mcp` and `engage-eligibility` first (auth, org-scoping, UAT/isTestOnly policy, three-tier form fill). Inspect schemas with `endpoint_getDoc` before bulk POSTs. Idempotent: search existing by name/key first.

## Preconditions
- Target org `isTestOnly === true` on UAT; confirm via `LIST-organizations`. Set the org API key with `set_api_key`.
- Resolve/Engage feature flags on for the org; if off, flag it (enabling features is a separate action).

## Create order
1. Case types - `POST-engage-caseTypes` with `product: "resolve"`. Resolve case types MAY set `displayIdPrefix` (1-3 uppercase letters, e.g. "COM" -> COM-001) - this is the differentiator from engage types, which reject it. Examples: Complaint (COM), ADA Complaint (ADA), Commendation (CMD). Set `summaryPrompt` to enable case summaries if wanted.
2. Case statuses - `POST-engage-case-statuses` per case type (e.g. New, Under Investigation, Awaiting Response, Resolved, Closed). Each needs `caseTypeId`, `label`, `key`, `order` ("a","b",...), `theme`, `stage` (`inProgress` or `done`).
3. Intake forms - `POST-engage-forms` (complaint intake fields: source, category, description, ADA / Title VI flags) and attach via `POST-engage-case-forms`.
4. Filled cases - `POST-engage-cases` across statuses and intake sources (web, phone, AI Voice, QR/outside form). Include SLA-style deadlines and ADA/Title VI/NTD categorization in form data. Attach tags (`POST-engage-case-tags`) and link to a rider and a past request (`POST-engage-caseObjectLinks`) - the linked request is THE Resolve differentiator, so make sure at least one case links to a real request.
5. (Optional) RBAC / contractor access and a known-good demo case for a clean open-the-case moment (see `references/org-conventions.md` for the snapshot example).

## After
Verify by re-GETting, not by self-reporting: re-run the LIST ops and compare actual counts (case types w/ prefixes, statuses, forms, cases by status/source, linked requests) against the intended plan — optionally via a subagent — then report with ids. Auto-execute in UAT test orgs; never prod, never destructive.

## Spreading cases across statuses + cleanup
See `engage-eligibility` → "Spreading cases across statuses + cleanup (from real runs)" for the PATCH-status spread pattern and the archive-not-delete teardown.
