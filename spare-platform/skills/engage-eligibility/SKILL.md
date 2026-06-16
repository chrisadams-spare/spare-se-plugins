---
name: engage-eligibility
description: Use this skill when working with Spare Engage — eligibility determinations, cases, case types, assessments/forms, certifications, appointments, and case letters. Triggers when the user mentions eligibility, ADA/paratransit certification, applications, assessments, in-person/functional assessments, appointments, or "Engage". Discover exact operationIds via endpoint_search before calling.
---

# Spare Engage (Eligibility) workflows

Engage is Spare's eligibility product: intake of applicants, eligibility **cases**, **assessments/forms**, eligibility **determinations**, **certifications** (with conditions/expiry), **appointments** for in-person or functional assessments, and **case letters** sent to applicants. Its endpoints live under the `engage` product and the `/v1/engage/...` path.

## Always discover operationIds first

Engage operationIds are not memorized — find them live, then read the doc, then call:

```
endpoint_search with q: "case type", tags: ["Engage"]
endpoint_search with q: "eligibility"
endpoint_search with q: "assessment"
endpoint_search with q: "certification"
endpoint_search with q: "appointment"
endpoint_search with q: "case letter"
```

Each result has a `product: "engage"` field. Then:

```
endpoint_getDoc with operationId: "<the one you need>"
```

Read its parameters and body schema before calling. Never assume the shape.

## Typical eligibility lifecycle

The exact operationIds vary, but the workflow is consistent. Use `endpoint_search` to map each step to a real operation:

1. **Case types** — list the agency's configured eligibility programs/case types (`q: "case type"`). These define what determinations and conditions are possible.
2. **Cases** — create/list/get an eligibility case for an applicant (`q: "case"`). A case ties an applicant to a case type and tracks status through the determination.
3. **Forms / assessments** — attach or complete the application form and any functional/in-person assessment (`q: "form"`, `q: "assessment"`). These capture the evidence behind a determination.
4. **Appointments** — schedule an in-person or functional assessment when required (`q: "appointment"`, `q: "appointment type"`, and availability lookups).
5. **Determination & certification** — record the eligibility outcome and certification, including conditions and expiry (`q: "certification"`, `q: "eligibility"`).
6. **Case letters** — generate/send the decision letter to the applicant (`q: "case letter"`).
7. **Conditions / groups** — eligibility conditions often map onto rider **groups** in Core (use the `core` product, `q: "group"`) that gate service access. Cross-product is expected: Engage decides eligibility, Core enforces it.

## Create a case (`POST-engage-cases`)

Required: `userId` (rider id), `caseTypeId`, `createdInterface` (e.g. `"adminInterface"`); also set `userType: "rider"`. Find ADA/paratransit case types with `LIST-engage-caseTypes` (`product: "engage"`). Eligibility cases have **null `priority`** by design — expected, not an error.

Attach answers with `POST-engage-caseForms` `{caseId, formId, metadata}`; update with `PATCH-engage-caseForms`. **PATCH replaces the whole `metadata` object** — resend every key you want to keep.

## Fill forms — three-tier method, in priority order

`caseForm.metadata` is free-form: keys that match a field render in the UI, unmatched keys are silently ignored (harmless). **Field key = camelCase of the field label** (slug quirks: `"(e.g. Number)"` → `EGNumber`; drop leading item numbers, `"19. Crossing"` → `crossing`).

1. **Exact keys (best):** (a) mirror a prior submission — `LIST-engage-caseForms?formKey=<key>`, copy its metadata keys; (b) harvest branching — `LIST-engage-formContents?formId=<id>`, read `conditions[].rules` `{"var":"<key>"}` (surfaces keys with no visible text, e.g. `isTheTotalSoFarLessThan80`; low yield).
2. **Inferred keys (validated — fills the bulk):** camelCase the visible question/prompt text in `formContents` (bold text, `###` headings, numbered items). Confirmed to render; covered ~14 of ~30 RIDE forms (54 fields). Long-label keys are higher-risk than short ones.
3. **Unfillable via API:** forms whose `formContents` are empty or only dividers/instructions/images have no inferable prompt — their fields live only in the hidden `fieldGroup` (no endpoint, confirmed across all 60 Engage endpoints). Skip or use the UI/template path, and **tell the user which forms these are** rather than guessing.

> **Efficiency — fill in ONE sweep, never form-by-form with the user.** Pull all of the case type's forms once (`LIST-engage-forms`, filter by `caseTypeId`), batch the `LIST-engage-formContents` reads (many per message / in parallel), build every form's metadata in one pass (Tier 1 keys, then Tier 2 inference), then bulk `POST-engage-caseForms`. For a full case type (~30 forms), **delegate the read-infer-write sweep to a subagent** (pass the `caseId` + an applicant persona for plausible values) and have it return a per-form summary. Don't pause to ask per form — do the whole sweep, then report what filled vs. what's Tier-3 unfillable, and flag long-label keys that may need verification.

## Create a case type whose cases are fillable later

You **cannot define input fields via the API**: `POST-engage-forms` makes only the form shell; `POST-engage-formContents` makes only display sections (default / divider / conditional) and branching. Fields come **only** from the form-builder UI or from activating a template (`POST-engage-caseTypeTemplates/{template}/activate`). To guarantee fillability, capture a `formKey → {fieldKey: type}` map at field-creation time (you set the labels, so `key = camelCase(label)` — record them, or do one test submission per form to capture exact keys) and persist it beside the case type. Future fills then use exact keys instantly with zero harvesting.

## Cautions

- **Sensitive data.** Eligibility records are PII and often medical/ADA-protected. Only read what the task needs; never page through bulk applicant data without a reason.
- **Read-only first.** When exploring, prefer GET endpoints. If the server is started with `SPARE_MCP_READONLY=true`, writes are blocked by design — that's a safe default for investigation.
- **Confirm before writing.** Creating cases, recording determinations, or sending letters changes an applicant's record. Confirm intent and verify the body schema with `endpoint_getDoc` first.
- **Pagination.** Use the `list-data` skill conventions (`limit`/`skip`) on all Engage list endpoints.

## If Engage isn't loaded

If `endpoint_search q: "case type"` returns nothing with `product: "engage"`, the Engage spec hasn't been fetched yet. Populate it with `npm run fetch-specs` (it's an enabled product in `specs.config.json`) or drop `Engage.oas.json` into `specs/`, then restart the MCP.
