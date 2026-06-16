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

## Cautions

- **Sensitive data.** Eligibility records are PII and often medical/ADA-protected. Only read what the task needs; never page through bulk applicant data without a reason.
- **Read-only first.** When exploring, prefer GET endpoints. If the server is started with `SPARE_MCP_READONLY=true`, writes are blocked by design — that's a safe default for investigation.
- **Confirm before writing.** Creating cases, recording determinations, or sending letters changes an applicant's record. Confirm intent and verify the body schema with `endpoint_getDoc` first.
- **Pagination.** Use the `list-data` skill conventions (`limit`/`skip`) on all Engage list endpoints.

## If Engage isn't loaded

If `endpoint_search q: "case type"` returns nothing with `product: "engage"`, the Engage spec hasn't been fetched yet. Populate it with `npm run fetch-specs` (it's an enabled product in `specs.config.json`) or drop `Engage.oas.json` into `specs/`, then restart the MCP.
