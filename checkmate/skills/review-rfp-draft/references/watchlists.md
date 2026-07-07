# Review Watchlists

Data lists used by `review-rfp-draft`'s scanning checks. The checks themselves
are described in the skill; this file only holds the names to scan for, so
they can be extended without touching the skill logic.

**Snapshot date: 2026-07. Extend as needed** — when a new RFP introduces a
new third-party system or a new customer name shows up in a draft, append it
to the relevant list below.

## Third-party system names (Rule 24 check)

Scan every filled comment for these names (case-insensitive, whole-word).
Any name that appears in a comment but not in the current
`<agency>-deal-context.md` is a blocker. Grouped by category so new entries
land in the right bucket:

- **ERP / GL:** `Microsoft Dynamics 365`, `Dynamics 365`, `Dynamics`, `Workday`, `SAP`, `NetSuite`, `PeopleSoft`, `Oracle`
- **Scheduling / paratransit:** `Trapeze`, `Ecolane`, `RouteMatch`, `myAvail`, `Avail`
- **Fare / payment:** `Cubic`, `Moneris`, `Genfare`, `Stripe`
- **Telematics / AVL:** `Geotab`, `Samsara`, `INIT`, `Clever Devices`
- **CRM / ITSM:** `Salesforce`, `HubSpot`, `ServiceNow`
- **Implementation partners:** `Crowe`, `Deloitte`, `Accenture`

## Customer / agency names (unauthorized-reference check)

Scan every comment for these agency and customer names. Any mention must be
cross-referenced against the team's approved-references list (maintained
separately by SE leadership or marketing); flag mentions of customers not on
that list even if the reference is accurate.

- `GCTD`, `Gulf Coast Transit District`
- `StarTran`
- `BC Transit`
- `Oakville Transit`
- `Winnipeg Transit`
- `Hamilton Street Railway`
- `Citibus`, `Lubbock`
- `People's Transit`
- `Columbia Area Transit`
- `RTC Washoe`
- `Duluth Transit`
