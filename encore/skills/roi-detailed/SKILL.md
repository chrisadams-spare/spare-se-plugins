---
name: roi-detailed
description: Run an Advanced Mode ROI analysis via the DS tool - uploads a CSV of real operational data (driver schedules + ridership/trips), uses DS tool's AI column detection to map columns, runs the detailed calculation, presents the results. Use when the SE says "run an advanced ROI", "I have a CSV for [agency]", "do a detailed ROI from this data", "analyze this CSV for ROI". For when NTD aggregates aren't precise enough for the prospect.
---

# ROI Detailed (Advanced Mode)

When NTD aggregates are too rough — typically because the prospect has shared their actual operational data — encore uploads the CSV through DS tool's Advanced Mode and runs a detailed calculation.

## Step 0 — Ensure auth

Same as roi-quick. Probe `provider.get_token()`, run auth inline if missing. See `skills/auth/SKILL.md`.

## When to use this vs roi-quick

| | roi-quick (Simple Mode) | roi-detailed (Advanced Mode) |
|---|---|---|
| Input | NTD aggregates or 4 numbers from SE | Real CSV from prospect |
| Precision | Estimated | Exact |
| Setup time | 30 seconds | A few minutes (CSV format check, column mapping) |
| When | Pre-deal exploration, quick gut-check | Mid-cycle prospect with shared data |

If the SE has the data, default to detailed — the fidelity matters once a prospect is committed.

## The flow

### 1. Get the CSV (Cowork: drag it into chat; terminal: provide a path)

In Cowork: tell the SE to drag-and-drop the CSV file into the chat. Cowork copies it into the session's uploads directory, where the plugin sandbox can read it. Look for newly-attached files there:

```python
from pathlib import Path
import os
# Cowork uploads directory — files attached to chat land here
UPLOADS = Path(os.environ.get("CLAUDE_UPLOADS_DIR", str(Path.home() / "uploads")))
# Find the most recent .csv in uploads
csvs = sorted(UPLOADS.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
csv_path = csvs[0] if csvs else None
```

If running in terminal claude (not Cowork), accept an absolute path the SE provides.

DS tool supports two formats:

- **Single combined file** — one CSV with both schedule and trip data
- **Separate files** — driver schedules in one CSV, ridership/trips in another

Ask which format. Default to single combined.

### 2. Validate the file exists and looks like a CSV

```python
if not csv_path or not csv_path.exists():
    # Tell the SE: "I don't see a CSV in the uploads. Drag the file into chat
    # (Cowork) or paste the absolute path (terminal)."
    ...
if csv_path.suffix.lower() != ".csv":
    # Confirm with the SE — DS tool might still accept it but flag the mismatch
    ...
```

### 3. Upload via DS tool's API

```python
from ds_client import DSClient
client = DSClient(provider)
upload_result = client.upload_csv(str(csv_path), ai_column_detection=True)
```

The `aiColumnDetection` flag matches the toggle DS tool's UI exposes. Default ON — DS tool's AI maps non-standard column names automatically. Turn OFF only if the SE confirms their CSV uses DS tool's documented standard column names.

The upload response should include:

- An identifier for the uploaded data (use it in subsequent calls)
- The detected column mappings (so the SE can verify the AI got it right)
- Any validation warnings (missing data, etc.)

Present the column mappings to the SE for confirmation:

> *"DS tool detected the following columns:*
>
> - `pickup_time` -> Trip Pickup Time
> - `vehicle_id` -> Vehicle
> - `driver_name` -> Driver
> - `passenger_count` -> Boardings
>
> *Look right? If anything's wrong, I can retry with a manual mapping."*

If the SE says it looks wrong, support a re-upload with `ai_column_detection=False` and a manual mapping. (Mapping endpoint may differ — check `client.get_levers()` or DS tool docs.)

### 4. Run the detailed calculation

```python
result = client._request(
    "POST",
    "/api/v1/levers/calculate",
    json={
        "uploadId": upload_result["id"],
        "scenario": scenario,
        "levers": ...,  # from lever_schema.build_calculation_payload, see roi-quick
    },
)
```

Note: the calculate payload for Advanced Mode probably looks different from Simple Mode (references the upload by ID instead of providing aggregates inline). Verify on first run by inspecting what the UI sends.

### 5. Present results

Same format as roi-quick:

> **[Agency] ROI - [Scenario] - Advanced**
>
> Based on [N] days of operational data ([M] trips, [K] vehicle hours)
>
> Annual savings: $X
> Cost per trip: was $Y, projected $Z
> ...
>
> [optional callouts based on the actual data — e.g., "Saturday peak inefficiency was the largest single contributor"]
>
> Want the branded PDF? Run `download-report`.

Advanced Mode results often have richer breakdowns (per-day-type, per-route, etc.) — use them when they're available.

## Common failure modes

- **CSV parse error from DS** — the file isn't valid CSV (maybe Excel saved as XLSX). Ask the SE to re-export as `.csv` (UTF-8).
- **AI column detection mismaps** — show the mapping, let the SE correct, retry.
- **Upload endpoint returns 4xx with "schema mismatch" or similar** — DS tool may require specific column names even with AI detection on. Surface the error and ask the SE if they can rename a column.
- **Calculation returns "incomplete data"** — the CSV is missing fields DS tool needs. The error response should name them; ask the SE for a richer export.

## What this skill does NOT do

- Inspect or transform the CSV locally. Keep the file as-is and let DS tool's AI do the column mapping.
- Cache the upload. Re-uploading is cheap; the SE will typically iterate on assumptions, not data.
