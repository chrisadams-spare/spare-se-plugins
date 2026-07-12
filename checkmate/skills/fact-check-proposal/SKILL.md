---
name: fact-check-proposal
description: Verify every factual claim in narrative RFP/proposal prose (cover letters, understanding-of-project sections, approach sections, pain-point tables, executive summaries) before submission. Use when the user asks to "fact check this proposal," "verify the claims in this section," "check this before it goes out," "is this accurate," "review the cover letter," "verify my sections," or drops in proposal prose that is NOT a compliance matrix. Companion to review-rfp-draft (which QAs matrices row-by-row); this skill QAs prose claim-by-claim. Extracts every verifiable claim, checks each against live operational metrics, the price book and signed order forms, help-center/Notion docs, deal-channel Slack history, and published case studies, then produces a keep / correct / attribute / verify-with-owner triage report with section ownership so flags route to the right author.
---

# Fact-Check Proposal

Run a claim-verification pass over narrative proposal content. The output is a triage report the SE can act on in minutes, with every verdict backed by a live source — never memory.

## Scope

Prose only: cover letters, "understanding of the project" sections, approach narratives, pain-point tables, case-study references, executive summaries. If the input is a compliance matrix (.xlsx/.csv with requirement rows), route to `review-rfp-draft` instead. Both may run on the same submission package.

## Step 1 — Ingest and extract claims

Read the document (docx/pdf/Google Doc/pasted text). Extract every *verifiable* claim into a working table: claim text, section it appears in, section owner (if known from the deal), and category:

1. **Performance statistics** — OTP, BPVH, BPRH, call-volume, before/after numbers ("75% → 94% OTP"), ridership growth
2. **Customer references and named deployments** — any agency named as a Spare customer or success story
3. **Product availability** — features stated as available today; note which package/tier they actually ship in (e.g., AI Scan is part of Eligibility Pro, a paid tier — pricing must itemize it)
4. **Pricing and commercial claims** — what's "included in the platform fee," pass-through items, SLAs, uptime numbers, deployment timelines
5. **Compliance and security** — HIPAA, SOC 2 Type II, FedRAMP, PCI, encryption claims
6. **Agency-specific facts** — fleet counts, dispatcher counts, current vendors, anything sourced from discovery
7. **Competitor characterizations** — any claim about Routematch/Via/TripSpark/etc.
8. **Named third parties** — integration partners, implementation partners

## Step 2 — Verify each claim against the canonical source

Source hierarchy by category (always prefer live data over documents, documents over memory):

| Category | Canonical source |
|---|---|
| Performance stats | Sightline `customer_get_operational_metrics` — pull the exact months/fleets and compare to the decimal |
| Before/after stats | Published case study (cite it) for the "before"; live metrics for the "after" |
| Pricing/packaging | Current price book + signed order forms via Glean/Drive (e.g., standard SMS practice is Twilio pass-through at cost + 10%, billed separately — never "included in the platform fee") |
| Product availability | Help center articles, Notion product docs, internal changelog via Glean; confirm GA vs roadmap and which tier |
| Compliance/security | Security documentation and current audit reports (SOC 2 Type II, HIPAA) |
| Agency-specific facts | The deal's Slack channel history + the checkmate deal-context artifact; identify who stated the fact and when |
| Customer references | Approved-references list; flag any customer not confirmed approved for naming |
| Competitor claims | Attribute to the agency's own stated experience ("GLTC reported...") — never assert as Spare's claim |

## Step 3 — Assign one verdict per claim

- **VERIFIED** — matches the source exactly. Cite source + exact figures. A stat that's "close" is NOT verified; correct it to the real number.
- **NEEDS CORRECTION** — contradicts the source. State why, and propose replacement wording that stays sellable and honest (e.g., "SMS and voice delivery are supported; communication usage is priced as Twilio pass-through").
- **ATTRIBUTE** — true only as the agency's own statement or a published citation; reword to attribute it.
- **VERIFY WITH OWNER** — cannot be confirmed from available sources. Name who can confirm (product PM, RevOps, legal) and what exactly to ask.

Severity rule: any claim that could become a **contractual commitment we can't honor** (pricing inclusions, SLAs, roadmap-as-GA, uptime) is the highest severity regardless of how minor the wording seems.

## Step 4 — Report

Produce a markdown report in this order:

```
# Proposal Fact-Check — <document name>

## Needs correction (<count>)          ← blockers, fix before submission
## Verify with owner (<count>)         ← named owner + exact question
## Attribute (<count>)                 ← proposed rewording
## Verified (<count>)                  ← claim + source + exact figure

## Ownership split
In your sections: <claims + verdicts>
In other sections: <claims + verdicts + who owns the fix>
```

Close by offering to (a) leave inline comments on the doc, and/or (b) post the flags to the deal's Slack channel thread — but never do either without the SE's go-ahead.

## Rules

- Never verify from memory or general knowledge of Spare. Every VERIFIED verdict cites a live source retrieved during this run.
- Numbers match to the stated precision or get corrected. "98.4%" against a source of 98.45% is fine; "94%" against 92.1% is not.
- Do not modify the document. This skill reports; the SE applies fixes.
- Do not soften honesty to keep a claim sellable — propose sellable wording that is *true* instead.
- Only flag customer names against the approved-references list; accuracy alone doesn't authorize naming a customer.
