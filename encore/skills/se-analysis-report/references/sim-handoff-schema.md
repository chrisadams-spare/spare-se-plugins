# sim_handoff v1 — simulation results handoff schema

The versioned contract between showtime's `roi-from-simulation` skill
(producer) and encore's `se-analysis-report` skill (consumer). showtime
queries Analytics V2 cubes for a completed simulation and writes a YAML file
in this shape; se-analysis-report reads it as its simulation-data input.

## Schema (YAML)

```yaml
schema_version: 1                 # required, integer. Always 1 for this version.
org_id: "org_abc123"              # required. Spare organization ID the sim ran in.
org_name: "Whitehorse Transit"    # required. Human-readable org/agency name.
sim_id: "sim_xyz789"              # required. Simulation ID the results came from.
date_range:                       # required. The simulated service window.
  start: "2026-05-04"             # ISO date
  end: "2026-05-10"               # ISO date
day_types:                        # required. One entry per simulated day type.
  - day_type: weekday             # weekday | saturday | sunday | holiday
    bpvh: 2.41                    # boardings per vehicle hour achieved
    trips: 4213                   # trips simulated for this day type
    otp_pct: 94.2                 # on-time performance achieved (%)
  - day_type: saturday
    bpvh: 2.18
    trips: 612
    otp_pct: 95.1
service_params:                   # optional map. Simulation configuration,
  boarding_time_s: 180            # free-form keys (boarding time, show rate,
  show_rate_pct: 92               # negotiation window, fleet size, service
  fleet_vehicles: 28              # hours, ...). Pass through what showtime
  service_hours: "05:00-22:00"    # captured; consumer treats as context.
notes: |                          # optional string. Anything the SE or
  Two runs per day type; figures   # showtime wants the report author to know
  are the run averages.            # (run counts, caveats, anomalies).
```

## Rules

- **Required fields**: `schema_version`, `org_id`, `org_name`, `sim_id`,
  `date_range.start`, `date_range.end`, `day_types` (each entry needs
  `day_type`, `bpvh`, `trips`, `otp_pct`). If any required field is missing,
  the consumer asks the user for it — never guesses or silently defaults.
- **Unknown fields are ignored.** Producers may add fields; consumers must
  not fail on extras. This is what makes the schema forward-compatible.
- **`service_params` and `notes` are optional.** When present they feed the
  Simulation Methodology and day-type narrative; when absent the consumer
  asks the SE for service parameters during Step 2.
- **Versioning**: breaking changes bump `schema_version`. A consumer that
  sees a version it doesn't know should say so and ask the user how to
  proceed rather than misreading the file.

## Flow

1. SE runs a sim via showtime, then invokes showtime's `roi-from-simulation`.
2. showtime writes `<slug>_sim_handoff.yaml` in this schema and points the
   user at encore's `se-analysis-report`.
3. se-analysis-report validates required fields, then uses the per-day-type
   BPVH / OTP / trip counts as the simulation input for the report (see the
   ROI walkthrough in `references/roi-math-walkthrough.md`).
