---
name: replicate-from-sample
description: Recreate dropped-in Spare content EXACTLY in a UAT demo org, then optionally build a demo around it. Use when the user drops in a form, case, case type, service, service area, rules, or rider definition (as JSON, CSV, an export, a screenshot, or a description) and says "recreate this exactly", "replicate this form/case", "copy this service/area into a demo org", "rebuild this and set up a demo", or "format it exactly then build for a demo". Parses the artifact faithfully, maps it to the connector's create endpoints field-for-field, recreates it in dependency order, then can extend into a full demo via the setup-* recipes. UAT test orgs only.
---

# Replicate from sample, then build

Read `using-spare-mcp` first (auth, org-scoping, UAT/isTestOnly policy, content rules). The job is EXACT fidelity first, demo-building second.

## 1. Parse the sample faithfully
- Accept JSON, CSV, an export, a screenshot/image, or a prose description. Identify every object and its type (form, case type, case status, case, service, zone/area, rules, vehicle, rider, etc.).
- Extract every field, label, option list, status, and value verbatim. Do NOT invent, rename, reorder, or "improve" fields. If something is ambiguous in the source, ask rather than guess.

## 2. Map to endpoints
- For each object type, find the create endpoint (`endpoint_search`) and read its schema (`endpoint_getDoc`). Build payloads that match the source field-for-field (names, option values, ordering, statuses). Engage: `POST-engage-forms` / `POST-engage-caseTypes` / `POST-engage-case-statuses` / `POST-engage-cases`. Core: `POST-service` / `POST-zone` / `POST-rider` / `POST-vehicle` (always a vehicleType) / `POST-driver` (both auth methods).

## 3. Recreate in a UAT test org
- Confirm target org is `isTestOnly === true` on UAT; set its API key. Create in dependency order: statuses/types before forms before cases; service/zone before rules before requests.
- Check-before-create to avoid duplicates.

## 4. Fidelity check
- Echo back a field-by-field diff of what was recreated vs the source. Call out anything that could not be represented 1:1 and why. This step is mandatory - exactness is the whole point.

## 5. Extend into a demo (optional)
- If asked to "build for a demo", hand off to the matching recipe (`setup-demand-response` / `setup-eligibility` / `setup-eam`) to add riders, filled cases, sample requests, etc. around the recreated content.

Auto-execute in UAT test orgs; never prod, never destructive, never alter the source meaning.
