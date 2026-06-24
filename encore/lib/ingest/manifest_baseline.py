"""Trip-manifest offline full-year baseline ingester (v1.2.1).

The WTA engagement showed that the live-engine replay was unnecessarily
prominent in the narrative -- the trip manifest alone contains enough to
compute a full-year baseline (utilization, demand trend) without any
org writes. This module is the offline ingester. The live replay
becomes corroboration only.

Inputs:
    A trip-manifest CSV with at minimum these columns (case-insensitive,
    flexible naming):
      - a date / requested_time column (parseable as date)
      - a status column (we filter on completed / fulfilled)
    Optional but better:
      - a rider_id column for unique-rider counts
      - duration / vehicle_hours per trip

Outputs:
    {
      "trips_total":             int,
      "trips_by_quarter":        [Q1, Q2, Q3, Q4],
      "demand_growth_q1_q4_pct": float,   # ((Q4-Q1)/Q1)*100
      "estimated_growth_annual_pct": float,  # the demand_growth above,
                                             # annualized as one year
      "date_min":                 ISO date string,
      "date_max":                 ISO date string,
      "weekly_pattern":           list of 7 (Mon-Sun) counts,
      "sources":                  {field_path: source-record dict for the
                                   profile.sources block}
    }

The growth-rate output is intended to feed
`operational.demand_growth_q1_q4_pct` in the profile, which the renderer
reads when computing the Demand-vs-Capacity table and the growth-runway
formula. Cost-per-trip / cost-per-call are NOT derived here -- those
require platform-hours or cost data the manifest doesn't have, and
guessing them mislabels assumptions as agency data (the v1.1.7 sourcing
lint catches this).

CAVEATS the WTA engagement documented:
  - The manifest typically lacks platform-hours and per-run data, so
    *utilization* (revenue hours vs platform hours) cannot be computed
    from the manifest alone. The ingester only computes ridership +
    growth.
  - PickupMiles is an odometer reading, not deadhead. The ingester
    refuses to compute deadhead from manifest columns.
  - A single day of trips is NOT a full-year baseline. The ingester
    requires at least 60 distinct days; otherwise it flags the input as
    insufficient.
"""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Candidate column names we'll try, case-insensitive. First hit wins.
_DATE_COLS   = [
    "requested_time", "requested_date", "trip_date", "pickup_time",
    "pickup_date", "scheduled_pickup_time", "scheduled_pickup",
    "service_date", "date",
]
_STATUS_COLS = ["status", "trip_status", "ride_status", "completion_status"]
_RIDER_COLS  = ["rider_id", "passenger_id", "client_id", "client_name", "rider_name"]

# Status values that count as "this trip happened."
_COMPLETED_STATUSES = {
    "completed", "complete", "fulfilled", "delivered", "performed",
    "on_board", "dropped_off", "drop_off", "succeeded",
}


def _find_col(headers: List[str], candidates: List[str]) -> Optional[str]:
    lower = {h.lower().strip(): h for h in headers}
    for c in candidates:
        if c in lower:
            return lower[c]
    # Loose substring match
    for c in candidates:
        for h_lower, h_real in lower.items():
            if c in h_lower:
                return h_real
    return None


def _parse_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    s = str(value).strip()
    # Try a few common formats
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%d",
                "%m/%d/%Y %H:%M", "%m/%d/%Y", "%m/%d/%y",
                "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s[:len(fmt)+5], fmt).date()
        except ValueError:
            continue
    # Last resort: ISO-like prefix
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except Exception:                                              # noqa: BLE001
        return None


def _quarter(d: date) -> int:
    """Return 1..4 for the calendar quarter."""
    return (d.month - 1) // 3 + 1


def ingest_manifest(csv_text: str,
                    *,
                    source_filename: str = "trip_manifest.csv",
                    completed_only: bool = True) -> Dict[str, Any]:
    """Parse a trip-manifest CSV and return the full-year-baseline
    summary plus a source-record block ready to merge into
    profile.sources.

    csv_text:  the CSV contents as a string.
    completed_only:  when True (default), filter to status values
        recognized as "trip happened" (see _COMPLETED_STATUSES). Set
        False when the manifest's status column doesn't match the
        recognized values and you want to count every row.
    """
    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames is None:
        return {"error": "Manifest CSV had no header row.",
                "trips_total": 0}

    date_col   = _find_col(reader.fieldnames, _DATE_COLS)
    status_col = _find_col(reader.fieldnames, _STATUS_COLS)
    rider_col  = _find_col(reader.fieldnames, _RIDER_COLS)

    if date_col is None:
        return {"error": (
            "Manifest CSV has no recognizable date column. Expected one of: "
            f"{', '.join(_DATE_COLS)}. The ingester needs a date column to "
            "compute the demand trend."
        ), "trips_total": 0}

    daily_counts: Dict[date, int] = defaultdict(int)
    quarter_counts: Dict[int, int] = defaultdict(int)
    weekday_counts: List[int] = [0] * 7
    unique_riders: set = set()
    total = 0

    for row in reader:
        if completed_only and status_col:
            status = str(row.get(status_col) or "").strip().lower()
            if status and status not in _COMPLETED_STATUSES:
                continue
        d = _parse_date(row.get(date_col))
        if d is None:
            continue
        total += 1
        daily_counts[d] += 1
        quarter_counts[_quarter(d)] += 1
        weekday_counts[d.weekday()] += 1
        if rider_col:
            rid = str(row.get(rider_col) or "").strip()
            if rid:
                unique_riders.add(rid)

    if not daily_counts:
        return {"error": (
            "Manifest CSV had a date column but no parseable trip dates. "
            "Confirm the column format and that the file contains at least "
            "60 days of data."
        ), "trips_total": 0}

    days = sorted(daily_counts.keys())
    if len(days) < 60:
        return {"error": (
            f"Manifest has only {len(days)} distinct days. A full-year "
            f"baseline requires at least 60 distinct days; otherwise the "
            f"growth-rate derivation is misleading. Use a longer export."
        ), "trips_total": total, "distinct_days": len(days)}

    q1 = quarter_counts.get(1, 0)
    q4 = quarter_counts.get(4, 0)
    growth_pct = 0.0
    if q1 > 0 and q4 > 0:
        growth_pct = ((q4 - q1) / q1) * 100.0

    by_quarter = [quarter_counts.get(i, 0) for i in (1, 2, 3, 4)]
    out: Dict[str, Any] = {
        "trips_total":                 total,
        "distinct_days":               len(days),
        "unique_riders":               (len(unique_riders) if rider_col else None),
        "trips_by_quarter":            by_quarter,
        "demand_growth_q1_q4_pct":     round(growth_pct, 2),
        "estimated_growth_annual_pct": round(growth_pct, 2),
        "date_min":                    days[0].isoformat(),
        "date_max":                    days[-1].isoformat(),
        "weekly_pattern":              weekday_counts,
        "warning":                     None,
        "sources": {
            "operational.annual_ridership": {
                "value":        total,
                "source_kind":  "agency_provided",
                "source_note":  (f"Counted from agency trip manifest "
                                 f"{source_filename!r}; "
                                 f"{len(days)} distinct days from "
                                 f"{days[0].isoformat()} to "
                                 f"{days[-1].isoformat()}."),
            },
            "operational.demand_growth_q1_q4_pct": {
                "value":        round(growth_pct, 2),
                "source_kind":  "derived",
                "source_note":  (f"Derived from manifest: "
                                 f"((Q4 trips - Q1 trips) / Q1 trips) x 100 "
                                 f"= (({q4} - {q1}) / {q1 if q1 else 1}) x 100 "
                                 f"= {growth_pct:.2f}%."),
            },
        },
    }

    # Sanity checks the WTA engagement called out.
    if len(days) < 300:
        out["warning"] = (
            f"Manifest covers {len(days)} distinct days (~{len(days)/30.5:.1f} "
            f"months). A full-year baseline is usually 300+ days. The growth-"
            f"rate figure should be treated as preliminary until a longer "
            f"export is available."
        )

    return out


def merge_into_profile(profile: Dict[str, Any],
                       ingest_result: Dict[str, Any]) -> Dict[str, Any]:
    """Merge the ingester's output into a profile dict in place,
    populating operational.* fields and the profile.sources block. Does
    not overwrite values that are already set in the profile (the SE's
    intake wins over the ingester's derivations)."""
    if ingest_result.get("error"):
        return profile

    op = profile.setdefault("operational", {})
    op.setdefault("annual_ridership",
                  ingest_result.get("trips_total"))
    op.setdefault("demand_growth_q1_q4_pct",
                  ingest_result.get("demand_growth_q1_q4_pct"))

    sources = profile.setdefault("sources", {})
    for field, src in (ingest_result.get("sources") or {}).items():
        sources.setdefault(field, src)

    meta = profile.setdefault("metadata", {})
    meta.setdefault("manifest_baseline", {
        "trips_total":                 ingest_result.get("trips_total"),
        "distinct_days":               ingest_result.get("distinct_days"),
        "trips_by_quarter":            ingest_result.get("trips_by_quarter"),
        "demand_growth_q1_q4_pct":     ingest_result.get("demand_growth_q1_q4_pct"),
        "date_range":                  [ingest_result.get("date_min"),
                                        ingest_result.get("date_max")],
    })
    return profile
