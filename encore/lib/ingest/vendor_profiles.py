"""Vendor-specific CSV column profiles.

Each profile maps a vendor's column names to canonical roles. Detection
runs the file header against each profile and scores by # of matched
columns; the highest-scoring profile wins. A confidence < 50% falls back
to the generic heuristic detector.

Canonical roles (consumed by aggregators):
  trip_id, rider_id,
  scheduled_pickup_time, actual_pickup_time, dropoff_time, request_time,
  vehicle_id, driver_id,
  pickup_address, dropoff_address,
  trip_distance_miles,
  status,                  # completed | canceled | no_show
  event_type,              # set for event-pivoted vendors
  shift_id,                # set for shift CSVs
  shift_start, shift_end,
"""
from __future__ import annotations

from dataclasses import dataclass, field as _field
from typing import Dict, List, Optional, Tuple


@dataclass
class VendorProfile:
    name: str                          # display name
    slug: str                          # short ID
    schema_type: str                   # "trip_row" | "event_row" | "shift_row"
    column_map: Dict[str, List[str]]   # role -> list of accepted column names (case-insensitive)
    # Optional column hints used during scoring (e.g. signature columns)
    signature_columns: List[str] = _field(default_factory=list)
    notes: str = ""


# Trapeze PASS / Novus — the most common legacy paratransit stack.
# Event-row schema: each event of a trip is one row.
TRAPEZE_PASS = VendorProfile(
    name="Trapeze PASS / Novus",
    slug="trapeze_pass",
    schema_type="event_row",
    column_map={
        "trip_id":        ["TRIP_ID", "TRIP_REQUEST_ID", "TRIP_NO", "REQUEST_ID"],
        "rider_id":       ["CUSTOMER_ID", "CLIENT_ID", "RIDER_ID", "PASSENGER_ID"],
        "request_time":   ["REQUEST_TIME", "BOOKING_TIME", "RESERVATION_TIME"],
        "scheduled_pickup_time": ["PICKUP_TIME_REQUESTED", "SCHED_PU_TIME", "SCHED_PICKUP_TIME"],
        "actual_pickup_time":    ["PICKUP_TIME_ACTUAL", "ACT_PU_TIME", "ACTUAL_PICKUP_TIME"],
        "dropoff_time":   ["DROPOFF_TIME", "ACT_DO_TIME", "ACTUAL_DROPOFF_TIME"],
        "vehicle_id":     ["VEHICLE_ID", "VEH_ID", "RUN_ID"],
        "driver_id":      ["DRIVER_ID", "DRV_ID", "OPERATOR_ID"],
        "status":         ["TRIP_STATUS", "STATUS", "EVENT_TYPE"],
        "event_type":     ["EVENT_TYPE", "EVENT", "EVENT_CODE"],
        "pickup_address": ["PICKUP_ADDR", "PU_ADDR", "ORIGIN"],
        "dropoff_address": ["DROPOFF_ADDR", "DO_ADDR", "DESTINATION"],
    },
    signature_columns=["TRIP_REQUEST_ID", "PICKUP_TIME_REQUESTED", "VEHICLE_ID"],
    notes="Trapeze PASS / Novus is typically all-caps and event-pivoted (one row per event per trip).",
)

# RideCo — cleaner snake_case schema, one row per trip.
RIDECO = VendorProfile(
    name="RideCo",
    slug="rideco",
    schema_type="trip_row",
    column_map={
        "trip_id":        ["trip_id", "id"],
        "rider_id":       ["rider_id", "passenger_id", "customer_external_id"],
        "request_time":   ["requested_at", "booking_time"],
        "scheduled_pickup_time": ["requested_pickup_at", "scheduled_pickup_at"],
        "actual_pickup_time":    ["actual_pickup_at", "pickup_completed_at"],
        "dropoff_time":   ["dropoff_completed_at", "actual_dropoff_at"],
        "vehicle_id":     ["vehicle_id", "vehicle_external_id"],
        "driver_id":      ["driver_id", "driver_external_id"],
        "status":         ["status", "trip_status"],
        "pickup_address": ["pickup_address", "origin_address"],
        "dropoff_address": ["dropoff_address", "destination_address"],
    },
    signature_columns=["requested_pickup_at", "driver_external_id"],
    notes="RideCo exports use snake_case with `_at` time-stamp suffixes.",
)

# Via — broadly similar to RideCo, slightly different naming.
VIA = VendorProfile(
    name="Via",
    slug="via",
    schema_type="trip_row",
    column_map={
        "trip_id":        ["request_id", "trip_id"],
        "rider_id":       ["rider_id", "passenger_external_id"],
        "request_time":   ["request_time", "created_at"],
        "scheduled_pickup_time": ["pickup_requested_time", "pickup_quoted_time"],
        "actual_pickup_time":    ["pickup_completed_time", "actual_pickup"],
        "dropoff_time":   ["dropoff_completed_time"],
        "vehicle_id":     ["vehicle_id"],
        "driver_id":      ["driver_id"],
        "status":         ["status", "request_status"],
    },
    signature_columns=["pickup_requested_time", "pickup_completed_time"],
)

# Adept (HBSS) — another legacy paratransit stack. Like PASS, often event-pivoted.
ADEPT = VendorProfile(
    name="Adept (HBSS)",
    slug="adept",
    schema_type="event_row",
    column_map={
        "trip_id":        ["TRIP_NO", "TRIP_ID"],
        "rider_id":       ["CLIENT_NO", "CLIENT_ID"],
        "request_time":   ["RES_TIME", "REQ_TIME"],
        "scheduled_pickup_time": ["REQ_PU_TIME", "SCH_PU_TIME"],
        "actual_pickup_time":    ["ACT_PU_TIME", "PU_TIME"],
        "dropoff_time":   ["ACT_DO_TIME", "DO_TIME"],
        "vehicle_id":     ["VEH_NO", "VEHICLE_NO"],
        "driver_id":      ["DRV_NO", "DRIVER_NO"],
        "event_type":     ["EVENT_CODE", "EVENT_TYPE"],
        "status":         ["TRIP_STATUS", "STATUS"],
    },
    signature_columns=["TRIP_NO", "REQ_PU_TIME"],
    notes="Adept (HBSS) is another legacy stack, similar all-caps schema to PASS.",
)

# Spare's own export format — passthrough.
SPARE = VendorProfile(
    name="Spare export",
    slug="spare",
    schema_type="trip_row",
    column_map={
        "trip_id":        ["trip_id"],
        "rider_id":       ["rider_id"],
        "request_time":   ["requested_at"],
        "scheduled_pickup_time": ["scheduled_pickup_time"],
        "actual_pickup_time":    ["actual_pickup_time"],
        "dropoff_time":   ["dropoff_time"],
        "vehicle_id":     ["vehicle_id"],
        "driver_id":      ["driver_id"],
        "status":         ["status"],
    },
)

# Driver shift schemas (separate from trip rows). Vendors typically export
# these as a different file. The shifts profile is matched first when the
# header contains shift-specific columns.
SHIFTS_GENERIC = VendorProfile(
    name="Driver shifts (generic)",
    slug="shifts_generic",
    schema_type="shift_row",
    column_map={
        "shift_id":     ["shift_id", "SHIFT_ID", "RUN_ID"],
        "driver_id":    ["driver_id", "DRIVER_ID", "operator_id"],
        "vehicle_id":   ["vehicle_id", "VEHICLE_ID"],
        "shift_start":  ["shift_start", "start_time", "SHIFT_START"],
        "shift_end":    ["shift_end", "end_time", "SHIFT_END"],
    },
    signature_columns=["shift_start", "shift_end"],
)


VENDOR_PROFILES: List[VendorProfile] = [
    TRAPEZE_PASS, RIDECO, VIA, ADEPT, SPARE, SHIFTS_GENERIC,
]


def detect_vendor(headers: List[str]) -> Tuple[Optional[VendorProfile], float, Dict[str, str]]:
    """Return (best_profile, confidence_pct, role_to_column_map).

    Confidence = (# canonical roles matched / # roles in profile) * 100,
    with a bonus for matching every signature column (signals high
    certainty even when many optional columns are absent).
    """
    headers_lc = {h.strip().lower(): h for h in headers}  # lowercased -> original
    headers_upper = {h.strip().upper(): h for h in headers}

    best: Optional[VendorProfile] = None
    best_score = 0.0
    best_mapping: Dict[str, str] = {}

    for profile in VENDOR_PROFILES:
        mapping: Dict[str, str] = {}
        for role, candidates in profile.column_map.items():
            for cand in candidates:
                # Try case-insensitive match against headers
                hit = headers_lc.get(cand.strip().lower())
                if hit is None:
                    hit = headers_upper.get(cand.strip().upper())
                if hit:
                    mapping[role] = hit
                    break
        if not mapping:
            continue

        sig_hits = sum(1 for c in profile.signature_columns
                       if c.lower() in headers_lc or c.upper() in headers_upper)
        sig_bonus = (sig_hits / max(1, len(profile.signature_columns))) * 30 if profile.signature_columns else 0
        coverage = (len(mapping) / max(1, len(profile.column_map))) * 70
        score = coverage + sig_bonus

        if score > best_score:
            best = profile
            best_score = score
            best_mapping = mapping

    return best, round(best_score, 1), best_mapping
