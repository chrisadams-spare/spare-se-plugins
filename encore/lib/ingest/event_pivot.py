"""Event-pivot transformer.

Vendors like Trapeze PASS and Adept export trip data as one row per event
(REQUEST_CREATED, ASSIGNED, PICKUP, DROPOFF, CANCEL). Aggregators expect
one row per trip with multiple timestamp columns. This module pivots.

Strategy:
  group by trip_id -> for each event_type, capture its timestamp into the
  canonical role column. The mapping is configurable per vendor profile.

Default event-type to role:
  REQUEST_CREATED / BOOKED        -> request_time
  PICKUP_SCHEDULED / SCHEDULED    -> scheduled_pickup_time
  PICKUP / PICKED_UP / PU         -> actual_pickup_time
  DROPOFF / DROPPED_OFF / DO      -> dropoff_time
  CANCEL / NO_SHOW                -> status (and dropoff_time = None)

Output rows have the canonical role columns plus the most-common
non-temporal field per trip (rider_id, vehicle_id, etc.).
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List


# Default event-type -> role mapping. Overridable per call.
DEFAULT_EVENT_MAP: Dict[str, str] = {
    "REQUEST_CREATED":   "request_time",
    "BOOKED":            "request_time",
    "BOOKING":           "request_time",
    "RESERVED":          "request_time",
    "PICKUP_SCHEDULED":  "scheduled_pickup_time",
    "SCHEDULED":         "scheduled_pickup_time",
    "SCHED_PU":          "scheduled_pickup_time",
    "PICKUP":            "actual_pickup_time",
    "PICKED_UP":         "actual_pickup_time",
    "PU":                "actual_pickup_time",
    "ARRIVED":           "actual_pickup_time",
    "DROPOFF":           "dropoff_time",
    "DROPPED_OFF":       "dropoff_time",
    "DO":                "dropoff_time",
    "COMPLETED":         "dropoff_time",
    "CANCEL":            "_status_cancel",
    "CANCELED":          "_status_cancel",
    "CANCELLED":         "_status_cancel",
    "NO_SHOW":           "_status_no_show",
}


# Static non-temporal roles whose value is the same across a trip's events
_STATIC_ROLES = (
    "rider_id", "vehicle_id", "driver_id",
    "pickup_address", "dropoff_address",
)


def pivot_events_to_trips(
    rows: List[Dict[str, Any]],
    role_columns: Dict[str, str],
    *,
    event_role: str = "event_type",
    timestamp_role: str = "actual_pickup_time",
    event_map: Dict[str, str] = None,
) -> List[Dict[str, Any]]:
    """Pivot event-row rows to trip-row rows.

    Args:
      rows: parsed CSV rows (each is a dict keyed by the original header).
      role_columns: role -> column name (from vendor_profiles.detect_vendor).
      event_role: the role that names the event-type column (default
                  "event_type"; some vendors use "status" as event-type).
      timestamp_role: the role that holds the single event timestamp on
                      each row (default "actual_pickup_time" — picks up
                      the timestamp regardless of which event-type the row is).
      event_map: override DEFAULT_EVENT_MAP if a vendor uses non-standard codes.

    Returns: one dict per trip with canonical role keys populated where
    we have data.
    """
    em = {**DEFAULT_EVENT_MAP, **(event_map or {})}
    trip_col = role_columns.get("trip_id")
    if not trip_col:
        # Can't pivot without a trip ID column. Return rows unchanged.
        return rows

    event_col = role_columns.get(event_role) or role_columns.get("event_type")
    ts_col = role_columns.get(timestamp_role) or role_columns.get("actual_pickup_time")

    # Group events by trip
    by_trip: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        tid = row.get(trip_col)
        if tid is None or tid == "":
            continue
        by_trip[tid].append(row)

    out: List[Dict[str, Any]] = []
    for tid, events in by_trip.items():
        trip: Dict[str, Any] = {"trip_id": tid}

        # Determine static fields (rider_id, vehicle_id, etc.) — take the
        # first non-empty value across the trip's events.
        for role in _STATIC_ROLES:
            col = role_columns.get(role)
            if not col:
                continue
            for ev in events:
                val = ev.get(col)
                if val not in (None, ""):
                    trip[role] = val
                    break

        # Map event types -> role timestamps
        status = "completed"
        for ev in events:
            etype_raw = (ev.get(event_col) if event_col else None) or ""
            etype = str(etype_raw).strip().upper()
            target = em.get(etype)
            if target == "_status_cancel":
                status = "canceled"
                continue
            if target == "_status_no_show":
                status = "no_show"
                continue
            if not target:
                continue
            ts = ev.get(ts_col) if ts_col else None
            if ts in (None, ""):
                continue
            if target not in trip:
                trip[target] = ts

        trip["status"] = status
        out.append(trip)

    return out


def looks_like_event_rows(rows: List[Dict[str, Any]], event_col: str) -> bool:
    """Heuristic — same trip_id appears in multiple rows with different
    event_type values. If yes, it's event-pivoted."""
    if not rows:
        return False
    # Count distinct event types in the first 200 rows
    seen = set()
    for row in rows[:200]:
        e = row.get(event_col)
        if e:
            seen.add(str(e).strip().upper())
    return len(seen) >= 2
