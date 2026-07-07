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
endpoint_search with q: "customSchema"   (form FIELDS — see "Engage form fields ARE custom-schema fields" below)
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
3. **Forms / assessments** — attach or complete the application form and any functional/in-person assessment (`q: "form"`, `q: "assessment"`). These capture the evidence behind a determination. A form's input **fields** are Core custom-schema fields on the form's `fieldGroupId` (see "Engage form fields ARE custom-schema fields" below) — you can both create and list them via the API.
4. **Appointments** — schedule an in-person or functional assessment when required (`q: "appointment"`, `q: "appointment type"`, and availability lookups).
5. **Determination & certification** — record the eligibility outcome and certification, including conditions and expiry (`q: "certification"`, `q: "eligibility"`).
6. **Case letters** — generate/send the decision letter to the applicant (`q: "case letter"`).
7. **Conditions / groups** — eligibility conditions often map onto rider **groups** in Core (use the `core` product, `q: "group"`) that gate service access. Cross-product is expected: Engage decides eligibility, Core enforces it.

## Create a case (`POST-engage-cases`)

Required: `userId` (rider id), `caseTypeId`, `createdInterface` (e.g. `"adminInterface"`); also set `userType: "rider"`. Find ADA/paratransit case types with `LIST-engage-caseTypes` (`product: "engage"`). Eligibility cases have **null `priority`** by design — expected, not an error.

Attach answers with `POST-engage-case-forms` `{caseId, formId, metadata}`; update with `PATCH-engage-case-forms`. **PATCH replaces the whole `metadata` object** — resend every key you want to keep.

## Engage form fields ARE custom-schema fields

This is the key fact, and it corrects earlier guidance: an Engage form's input **fields** are Core **custom-schema fields** attached to the form's **`fieldGroupId`**. `POST-engage-forms` returns a `fieldGroupId`; each field is created/listed/updated through the **`custom-schemas`** product (`endpoint_search q: "customSchema"`):

- `POST-customSchemas-field` — create a field (verified 201)
- `LIST-customSchemas-fields` — list fields (verified 200)
- `GET-customSchemas-field`, `PATCH-customSchemas-field` (update; also archive with `{status:"archived"}`), `DELETE-customSchemas-field` (untested — prefer archive)

The old claim that fields are "UI-only" or "live in a hidden fieldGroup with no endpoint" is **wrong** — fields are fully creatable and listable via the API. `POST-engage-forms-contents` only makes display sections (divider / default / conditional) and branching; it does NOT create input fields. Both steps are needed: fields for input, formContents for layout.

### Build order — a form that's fillable later

1. `POST-engage-forms` → capture the returned **`fieldGroupId`**.
2. For each field: `POST-customSchemas-field` with that `fieldGroupId` + the field def (below). **Record each `key`** — it's the metadata key used to fill.
3. `POST-engage-forms-contents` for layout only (section dividers, display sections, branching).
4. `POST-engage-case-forms` `{caseId, formId, metadata}` to fill (encodings below).

### Field definition (`POST-customSchemas-field`)

Required: `fieldGroupId`, `key` (camelCase, **immutable** — the fill key and the API name), `label`, `type`.

`type` enum is EXACT: `text, number, toggle, singleChoice, multipleChoice, date, datetime, address, location, file, files, npsScore, drawing, phoneNumber, passFail`. Traps: `multipleChoice` (NOT `multiSelect`), `datetime` (NOT `dateTime`), `files` (NOT `multipleFiles`).

Useful optionals: `textType` (`singleLine`|`multiLine`, for `text`), `isRequired`, `hint`, `choices` (`[{label, value}]`, `value` camelCase, for single/multipleChoice), `additionalConfiguration` (`{displayType:"dropdown"}` typical for singleChoice), `riderInterfaceVisibility` (`edit`|`view`|`hidden`), `driverInterfaceVisibility`.

> **`order` (LEXORANK string) — critical gotcha:** it must **NOT end in the character `a`**, or the API rejects with `IntegrationError: Invalid order supplied`. Use trailing chars `b`–`z`. Shorter prefixes sort before longer (`b` < `bb` < `c`), so two-char keys slot fields neatly under single-letter section dividers.

### Listing a form's fields (`LIST-customSchemas-fields`)

- `limit` **max 50** (a value > 50 returns HTTP 400 `limit must be <= 50`); page with `limit=50` + `skip`.
- `status` (`active`|`archived`) filter works.
- **No working field-group filter** — `fieldGroupId` / `customSchemaId` / `schemaId` are all ignored and the server returns the global list. To get one form's fields, **page everything and filter client-side on `fieldGroupId`**.

### Filling a case form — value encodings (`POST-engage-case-forms`)

`metadata` keys MUST equal each field's `key`; unmatched keys are silently ignored. Encodings (verified): `text`→string, `number`→number, `toggle`→boolean, `singleChoice`→the option `value`, `multipleChoice`→array of option `value`s, `date`→`"YYYY-MM-DD"`. `PATCH-engage-case-forms` **replaces the whole `metadata`** — resend every key you want to keep.

### Filling a form you didn't build

Get the form's `fieldGroupId` (`GET`/`LIST-engage-forms`), then `LIST-customSchemas-fields` (paged, filtered client-side on that `fieldGroupId`). Each field's `key` + `type` gives you the exact metadata keys and encodings — no guessing. Only fall back to inferring keys from `formContents` text if field listing is somehow unavailable.

> **Efficiency — fill in ONE sweep, never form-by-form with the user.** Pull the case type's forms (`LIST-engage-forms`, filter by `caseTypeId`), list all custom-schema fields once (paged, `limit=50`), bucket them by `fieldGroupId`, build every form's metadata in one pass, then bulk `POST-engage-case-forms`. For a full case type (~30 forms), delegate the list-bucket-fill sweep to a subagent (pass the `caseId` + an applicant persona for plausible values) and have it return a per-form summary.

## Spreading cases across statuses + cleanup (from real runs)

Shared by `setup-eligibility` and `setup-resolve` (Resolve runs on the same Engage case infrastructure):

- New cases land in the case type's DEFAULT status on creation (you cannot set the status in the create body). To spread filled cases realistically across the pipeline, after creating each case call `PATCH-engage-case` (`/engage/cases/{id}`) with `{ "statusId": "<target status id>" }`. Capture the status ids you created and distribute cases across them (some New/Received, some In Review, some Approved/Resolved).
- Cleanup is archive, not delete: hard delete (`DELETE-engage-case`) requires the `DELETE_ANY_CASE` permission, which org keys usually lack (403). To tear down a demo non-destructively, `PATCH-engage-case` with `{ "isArchived": true }` per case, and `PATCH-engage-caseType` with `{ "status": "archived" }` to retire the demo case type (its statuses retire with it). Never rely on hard delete.

## Cautions

- **Sensitive data.** Eligibility records are PII and often medical/ADA-protected. Only read what the task needs; never page through bulk applicant data without a reason.
- **Read-only first.** When exploring, prefer GET endpoints. If the server is started with `SPARE_MCP_READONLY=true`, writes are blocked by design — that's a safe default for investigation.
- **Confirm before writing.** Creating cases, recording determinations, or sending letters changes an applicant's record. Confirm intent and verify the body schema with `endpoint_getDoc` first.
- **Pagination.** Use the `using-spare-mcp` pagination conventions (`limit`/`skip`) on all Engage list endpoints.

## If Engage isn't loaded

If `endpoint_search q: "case type"` returns nothing with `product: "engage"`, the Engage spec hasn't been fetched yet. Populate it with `npm run fetch-specs` (it's an enabled product in `specs.config.json`) or drop `Engage.oas.json` into `specs/`, then restart the MCP.
