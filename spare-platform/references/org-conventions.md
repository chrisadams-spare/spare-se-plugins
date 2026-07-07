# Org & persona conventions (snapshot — edit for your org/user)

These are the demo persona and org constants the setup skills reference. They are a
snapshot of one SE's conventions, not product facts — edit this file to match your
own org and user before relying on it.

| Constant | Value (snapshot) | Used by |
|----------|------------------|---------|
| Demo rider persona | "Oskar Dunklee" (wheelchair-accessible) | `setup-demand-response`, `setup-eligibility` |
| Demo driver persona | the "oskar" driver (create if missing) | `setup-demand-response` |
| EAM demo vehicle | vehicle `4938` | `setup-eam` |
| Known-good Resolve demo case | `COM-14` in the "Spare Platform Demo" org | `setup-resolve` |

Conventions:

- Skills that need a persona should reuse the existing record if present (search by
  name/identifier) and only create it when missing.
- When adapting for another SE or org, swap the values here once — the skills cite
  this file rather than hard-coding them.
