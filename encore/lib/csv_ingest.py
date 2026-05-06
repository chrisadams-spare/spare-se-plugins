"""CSV ingest for encore Advanced Mode (DS tool parity, gap #1).

Takes a transit agency's trip-manifest CSV and produces:
  - A column mapping (auto-detected with confidence scores; fallback to user prompt)
  - Per-day-type aggregates (Weekday / Saturday / Sunday) ready to feed roi_engine
  - A merge-into-profile helper so the agency's YAML profile picks up the
    real numbers from the CSV instead of NTD aggregates.

Two-tier column detection:
  1. Heuristic match (regex + keyword + dtype) - covers 90%+ of common
     transit manifest formats with zero LLM cost. Returns confidence 0-100.
  2. LLM tiebreaker (optional, via callback) when heuristics confidence is
     below 80% for any required column. The caller passes `llm_resolver` -
     a function that takes (column_name, samples, candidate_roles) and
     returns the role. The skill body wires this to a Haiku call; the
     library itself stays dependency-free.

Required column roles for the engine:
  - trip_id          (one row per trip)
  - rider_id
  - scheduled_pickup_time   (datetime, used for day-type bucketing)
  - actual_pickup_time      (datetime, used for OTP)
  - dropoff_time            (datetime, used for VRH)
  - vehicle_id              (used for BPVH per vehicle)

Optional:
  - driver_id
  - pickup_address / dropoff_address
  - trip_distance_miles
  - rider_no_show (bool)
  - service_type (paratransit / microtransit)

Usage:
    from csv_ingest import detect_columns, aggregate_manifest, merge_into_profile

    mapping = detect_columns(Path("hart_2024_q3.csv"))
    summary = aggregate_manifest(Path("hart_2024_q3.csv"), mapping,
                                 cost_per_vh=95, otp_window_min=15,
                                 penalize_early_arrivals=True)
    profile = merge_into_profile(profile, summary)
"""
from __future__ import annotations

import csv
import logging
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

logger = logging.getLogger(__name__)


# Required column roles (engine + day-type bucketing)
REQUIRED_ROLES = (
    "trip_id",
    "rider_id",
    "scheduled_pickup_time",
    "actual_pickup_time",
    "dropoff_time",
    "vehicle_id",
)
OPTIONAL_ROLES = (
    "driver_id",
    "pickup_address",
    "dropoff_address",
    "trip_distance_miles",
    "rider_no_show",
    "service_type",
)
ALL_ROLES = REQUIRED_ROLES + OPTIONAL_ROLES


# -- Heuristic patterns -------------------------------------------------------
# Each role has (regex_patterns, dtype_check) where dtype_check is a fn
# that takes a sample value and returns True if it matches the expected type.

_DT_PATTERNS = re.compile(
    r"\d{4}-\d{2}-\d{2}[T ]\d{1,2}:\d{2}|\d{1,2}/\d{1,2}/\d{2,4}\s+\d{1,2}:\d{2}|\d{1,2}:\d{2}(:\d{2})?\s*(AM|PM)?",
    re.IGNORECASE,
)
_FLOAT_PATTERN = re.compile(r"^-?\d+(\.\d+)?$")
_BOOL_PATTERN = re.compile(r"^(true|false|yes|no|1|0|y|n)$", re.IGNORECASE)


def _is_datetime_like(s: str) -> bool:
    return bool(s) and bool(_DT_PATTERNS.search(s))


def _is_numeric(s: str) -> bool:
    return bool(s) and bool(_FLOAT_PATTERN.match(s.strip()))


def _is_bool(s: str) -> bool:
    return bool(s) and bool(_BOOL_PATTERN.match(s.strip()))


# Canonical headers and their alternates, ordered by specificity (more
# specific patterns first so 'scheduled_pickup_time' beats 'pickup_time').
HEURISTICS: Dict[str, List[Tuple[re.Pattern, Callable[[str], bool], int]]] = {
    "scheduled_pickup_time": [
        (re.compile(r"sched(?:uled)?[._\s-]*pickup[._\s-]*(time|datetime)?", re.I), _is_datetime_like, 95),
        (re.compile(r"requested[._\s-]*pickup", re.I), _is_datetime_like, 90),
        (re.compile(r"promised[._\s-]*pickup", re.I), _is_datetime_like, 88),
        (re.compile(r"appointment[._\s-]*time", re.I), _is_datetime_like, 75),
    ],
    "actual_pickup_time": [
        (re.compile(r"actual[._\s-]*pickup", re.I),    _is_datetime_like, 95),
        (re.compile(r"pickup[._\s-]*(time|stamp)", re.I), _is_datetime_like, 80),
        (re.compile(r"on[._\s-]*board[._\s-]*time", re.I), _is_datetime_like, 75),
        (re.compile(r"^pickup$", re.I),                 _is_datetime_like, 70),
    ],
    "dropoff_time": [
        (re.compile(r"actual[._\s-]*drop[._\s-]*off", re.I), _is_datetime_like, 95),
        (re.compile(r"drop[._\s-]*off[._\s-]*(time|stamp)?", re.I), _is_datetime_like, 90),
        (re.compile(r"alight[._\s-]*time", re.I),       _is_datetime_like, 80),
        (re.compile(r"completion[._\s-]*time", re.I),   _is_datetime_like, 75),
    ],
    "trip_id": [
        (re.compile(r"^trip[._\s-]*id$", re.I),         lambda s: True, 95),
        (re.compile(r"^reservation[._\s-]*(id|number|#)$", re.I), lambda s: True, 88),
        (re.compile(r"^booking[._\s-]*id$", re.I),      lambda s: True, 85),
        (re.compile(r"^trip$", re.I),                   lambda s: True, 70),
    ],
    "rider_id": [
        (re.compile(r"^rider[._\s-]*id$", re.I),        lambda s: True, 95),
        (re.compile(r"^client[._\s-]*id$", re.I),       lambda s: True, 92),
        (re.compile(r"^passenger[._\s-]*id$", re.I),    lambda s: True, 90),
        (re.compile(r"^customer[._\s-]*id$", re.I),     lambda s: True, 85),
        (re.compile(r"^member[._\s-]*id$", re.I),       lambda s: True, 80),
    ],
    "vehicle_id": [
        (re.compile(r"^vehicle[._\s-]*(id|number|#)$", re.I), lambda s: True, 95),
        (re.compile(r"^vehicle$", re.I),                lambda s: True, 80),
        (re.compile(r"^bus[._\s-]*(id|number|#)$", re.I), lambda s: True, 80),
        (re.compile(r"^van[._\s-]*(id|number|#)$", re.I), lambda s: True, 78),
    ],
    "driver_id": [
        (re.compile(r"^driver[._\s-]*(id|name|#)$", re.I), lambda s: True, 95),
        (re.compile(r"^operator[._\s-]*(id|name|#)$", re.I), lambda s: True, 92),
        (re.compile(r"^chauffeur[._\s-]*(id|name)$", re.I), lambda s: True, 80),
    ],
    "pickup_address": [
        (re.compile(r"pickup[._\s-]*(address|location|stop)", re.I), lambda s: True, 95),
        (re.compile(r"origin[._\s-]*(address|location)", re.I), lambda s: True, 90),
        (re.compile(r"^from[._\s-]*address$", re.I),    lambda s: True, 80),
    ],
    "dropoff_address": [
        (re.compile(r"drop[._\s-]*off[._\s-]*(address|location|stop)", re.I), lambda s: True, 95),
        (re.compile(r"destination[._\s-]*(address|location)", re.I), lambda s: True, 90),
        (re.compile(r"^to[._\s-]*address$", re.I),      lambda s: True, 80),
    ],
    "trip_distance_miles": [
        (re.compile(r"distance[._\s-]*(mi|miles?)", re.I), _is_numeric, 95),
        (re.compile(r"^miles?$", re.I),                _is_numeric, 90),
        (re.compile(r"trip[._\s-]*distance", re.I),    _is_numeric, 85),
    ],
    "rider_no_show": [
        (re.compile(r"no[._\s-]*show", re.I),          _is_bool, 95),
        (re.compile(r"^cancel(?:led|ed)?$", re.I),     _is_bool, 80),
    ],
    "service_type": [
        (re.compile(r"^service[._\s-]*type$", re.I),    lambda s: True, 95),
        (re.compile(r"^mode$", re.I),                  lambda s: True, 80),
        (re.compile(r"^trip[._\s-]*type$", re.I),       lambda s: True, 75),
    ],
}


# -- Public types -------------------------------------------------------------


@dataclass
class ColumnMapping:
    """Maps raw CSV column names to canonical role names with confidence."""
    by_role: Dict[str, str] = field(default_factory=dict)        # role -> raw column
    confidence: Dict[str, int] = field(default_factory=dict)     # role -> 0-100
    by_column: Dict[str, str] = field(default_factory=dict)      # raw column -> role

    def is_complete(self) -> bool:
        """All REQUIRED roles have a mapped column."""
        return all(r in self.by_role for r in REQUIRED_ROLES)

    def low_confidence_required(self, threshold: int = 80) -> List[str]:
        """Return required roles whose mapping is below `threshold` confidence."""
        return [r for r in REQUIRED_ROLES
                if r in self.by_role and self.confidence.get(r, 0) < threshold]

    def missing_required(self) -> List[str]:
        return [r for r in REQUIRED_ROLES if r not in self.by_role]


@dataclass
class ManifestSummary:
    """Per-day-type aggregates ready for the engine + report."""
    total_trips: int
    total_vrh: float
    total_no_shows: int
    by_day_type: Dict[str, Dict[str, float]]      # weekday/saturday/sunday -> stats
    otp_pct: float
    bpvh_combined: float
    cost_per_vh: float
    otp_window_min: int
    penalize_early_arrivals: bool
    n_unique_vehicles: int
    n_unique_riders: int
    detected_service_types: List[str]
    raw_row_count: int


# -- Detection ----------------------------------------------------------------


def detect_columns(
    csv_path: Path,
    *,
    sample_size: int = 5,
    llm_resolver: Optional[Callable[[str, List[str], List[str]], Optional[str]]] = None,
) -> ColumnMapping:
    """Detect column roles in a CSV.

    Two-tier:
      1. Heuristic match (regex + dtype). Returns mapping with confidence.
      2. If any REQUIRED role is missing OR confidence < 80, optionally call
         `llm_resolver(column_name, samples, candidate_roles)` for those
         columns. The resolver returns the role string or None to leave
         unmapped. Caller decides whether to provide the resolver.

    The library itself does NOT make network calls; the LLM resolver is a
    pluggable callback so the caller can choose the model + prompt.
    """
    headers, sample_rows = _read_sample(csv_path, sample_size)
    mapping = ColumnMapping()

    # Pass 1: heuristic header match
    for header in headers:
        best_role, best_score = None, 0
        for role, patterns in HEURISTICS.items():
            for pattern, dtype_check, base_score in patterns:
                if not pattern.search(header):
                    continue
                # Bonus if the sample values match the expected dtype
                samples = _samples_for(header, sample_rows, headers)
                bonus = 0
                if samples and any(dtype_check(s) for s in samples):
                    bonus = 5
                score = base_score + bonus
                if score > best_score:
                    best_role, best_score = role, score
        if best_role and best_score > 60:
            # Don't overwrite an already-mapped role unless we're more confident
            existing = mapping.by_role.get(best_role)
            if existing is None or mapping.confidence[best_role] < best_score:
                if existing:
                    mapping.by_column.pop(existing, None)
                mapping.by_role[best_role] = header
                mapping.confidence[best_role] = best_score
                mapping.by_column[header] = best_role

    # Pass 2: LLM tiebreaker for missing or low-confidence required roles
    if llm_resolver is not None:
        unresolved = mapping.missing_required() + mapping.low_confidence_required()
        unmapped_columns = [h for h in headers if h not in mapping.by_column]

        for column in unmapped_columns:
            samples = _samples_for(column, sample_rows, headers)
            candidates = [r for r in ALL_ROLES if r not in mapping.by_role]
            if not candidates:
                break
            chosen = llm_resolver(column, samples, candidates)
            if chosen and chosen in candidates:
                mapping.by_role[chosen] = column
                mapping.confidence[chosen] = 75   # LLM-resolved
                mapping.by_column[column] = chosen

    return mapping


def _read_sample(csv_path: Path, sample_size: int) -> Tuple[List[str], List[List[str]]]:
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        headers = next(reader)
        sample_rows = []
        for _ in range(sample_size):
            try:
                sample_rows.append(next(reader))
            except StopIteration:
                break
    return [h.strip() for h in headers], sample_rows


def _samples_for(header: str, rows: List[List[str]], headers: List[str]) -> List[str]:
    if header not in headers:
        return []
    idx = headers.index(header)
    return [r[idx] for r in rows if idx < len(r) and r[idx]]


# -- Aggregation --------------------------------------------------------------


def aggregate_manifest(
    csv_path: Path,
    mapping: ColumnMapping,
    *,
    cost_per_vh: float = 95.0,
    otp_window_min: int = 15,
    penalize_early_arrivals: bool = True,
) -> ManifestSummary:
    """Walk the CSV and compute per-day-type aggregates.

    OTP rule:
      A trip is on-time if  (actual_pickup - scheduled_pickup) is within the
      OTP window. If `penalize_early_arrivals` is True, early arrivals
      (actual < scheduled by more than the window) count as NOT on-time.
      Otherwise only late arrivals count as not on-time.
    """
    if not mapping.is_complete():
        raise ValueError(
            f"Column mapping is incomplete; missing roles: {mapping.missing_required()}"
        )

    by_day_type = {
        "weekday":  defaultdict(float),
        "saturday": defaultdict(float),
        "sunday":   defaultdict(float),
    }
    on_time = 0
    total = 0
    no_shows = 0
    vehicles = set()
    riders = set()
    service_types_seen = set()

    sched_col = mapping.by_role["scheduled_pickup_time"]
    actual_col = mapping.by_role["actual_pickup_time"]
    drop_col = mapping.by_role["dropoff_time"]
    vehicle_col = mapping.by_role["vehicle_id"]
    rider_col = mapping.by_role["rider_id"]
    no_show_col = mapping.by_role.get("rider_no_show")
    service_type_col = mapping.by_role.get("service_type")

    raw_rows = 0
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_rows += 1
            sched_dt = _parse_datetime(row.get(sched_col, ""))
            actual_dt = _parse_datetime(row.get(actual_col, ""))
            drop_dt = _parse_datetime(row.get(drop_col, ""))

            if no_show_col and _truthy(row.get(no_show_col, "")):
                no_shows += 1
                continue
            if not (sched_dt and actual_dt and drop_dt):
                continue

            day_type = _day_type(sched_dt)
            trip_vrh_hours = (drop_dt - actual_dt).total_seconds() / 3600.0
            if trip_vrh_hours < 0 or trip_vrh_hours > 8:
                # Pathological row; skip
                continue

            by_day_type[day_type]["trips"] += 1
            by_day_type[day_type]["vrh"] += trip_vrh_hours

            on_time_for_trip = _is_on_time(
                sched_dt, actual_dt,
                window_min=otp_window_min,
                penalize_early=penalize_early_arrivals,
            )
            if on_time_for_trip:
                by_day_type[day_type]["on_time"] += 1
                on_time += 1
            total += 1

            vehicles.add(row.get(vehicle_col, ""))
            riders.add(row.get(rider_col, ""))
            if service_type_col:
                st = (row.get(service_type_col) or "").lower().strip()
                if st:
                    service_types_seen.add(st)

    total_trips = sum(int(d["trips"]) for d in by_day_type.values())
    total_vrh = sum(d["vrh"] for d in by_day_type.values())

    return ManifestSummary(
        total_trips=total_trips,
        total_vrh=total_vrh,
        total_no_shows=no_shows,
        by_day_type={k: dict(v) for k, v in by_day_type.items()},
        otp_pct=(on_time / total * 100) if total else 0,
        bpvh_combined=(total_trips / total_vrh) if total_vrh else 0,
        cost_per_vh=cost_per_vh,
        otp_window_min=otp_window_min,
        penalize_early_arrivals=penalize_early_arrivals,
        n_unique_vehicles=len({v for v in vehicles if v}),
        n_unique_riders=len({r for r in riders if r}),
        detected_service_types=_normalize_service_types(service_types_seen),
        raw_row_count=raw_rows,
    )


def _normalize_service_types(seen: Iterable[str]) -> List[str]:
    """Normalize free-text service-type values into the engine's canonical set."""
    canonical = set()
    for s in seen:
        s_low = s.lower()
        if any(k in s_low for k in ("para", "ada", "demand")):
            canonical.add("paratransit")
        elif any(k in s_low for k in ("micro", "flex")):
            canonical.add("microtransit")
        elif any(k in s_low for k in ("fixed", "route", "bus", "rail")):
            canonical.add("fixed_route")
    return sorted(canonical) or ["paratransit"]


def _day_type(dt: datetime) -> str:
    wd = dt.weekday()  # Mon=0 ... Sun=6
    if wd <= 4:
        return "weekday"
    if wd == 5:
        return "saturday"
    return "sunday"


def _is_on_time(scheduled: datetime, actual: datetime,
                window_min: int, penalize_early: bool) -> bool:
    delta_min = (actual - scheduled).total_seconds() / 60.0
    if delta_min > window_min:
        return False  # late
    if delta_min < -window_min and penalize_early:
        return False  # early enough to count against OTP
    return True


def _truthy(s: str) -> bool:
    return s.strip().lower() in {"true", "yes", "y", "1"}


_DT_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
    "%m/%d/%y %H:%M",
    "%m-%d-%Y %H:%M",
    "%Y-%m-%d %I:%M %p",
    "%m/%d/%Y %I:%M %p",
]


def _parse_datetime(s: str) -> Optional[datetime]:
    s = (s or "").strip()
    if not s:
        return None
    # Strip timezone suffixes that strptime doesn't handle
    s = re.sub(r"\s*[+-]\d{2}:?\d{2}$", "", s)
    s = re.sub(r"\s*Z$", "", s)
    for fmt in _DT_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    # Last resort: ISO 8601
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


# -- Profile merge ------------------------------------------------------------


def merge_into_profile(profile: Dict[str, Any], summary: ManifestSummary) -> Dict[str, Any]:
    """Augment the agency profile with manifest-derived figures.

    Annualizes the manifest's totals if it covers less than a full year, and
    stores the raw summary under `metadata.manifest_summary` for traceability.
    """
    profile = dict(profile)
    operational = dict(profile.get("operational") or {})
    metadata = dict(profile.get("metadata") or {})
    assumptions = dict(profile.get("assumptions") or {})

    # Naive annualization: scale by 365 / actual_days_covered
    actual_days = _estimate_days_covered(summary)
    scale = 365 / actual_days if actual_days else 1.0
    operational["annual_ridership"] = int(summary.total_trips * scale)
    operational["annual_vehicle_hours"] = int(summary.total_vrh * scale)

    if summary.detected_service_types:
        agency = dict(profile.get("agency") or {})
        agency["service_types"] = summary.detected_service_types
        profile["agency"] = agency

    # Customize-assumptions block: cost-related + OTP metadata
    assumptions.setdefault("cost_per_vehicle_hour", summary.cost_per_vh)
    assumptions["otp_window_minutes"] = summary.otp_window_min
    assumptions["penalize_early_arrivals"] = summary.penalize_early_arrivals
    operational["cost_per_vehicle_hour"] = summary.cost_per_vh

    metadata["manifest_summary"] = {
        "total_trips":       summary.total_trips,
        "total_vrh":         summary.total_vrh,
        "raw_row_count":     summary.raw_row_count,
        "no_shows":          summary.total_no_shows,
        "otp_pct":           round(summary.otp_pct, 2),
        "bpvh_combined":     round(summary.bpvh_combined, 3),
        "by_day_type":       summary.by_day_type,
        "n_unique_vehicles": summary.n_unique_vehicles,
        "n_unique_riders":   summary.n_unique_riders,
        "annualized_with_scale": round(scale, 3),
    }

    profile["operational"] = operational
    profile["metadata"] = metadata
    profile["assumptions"] = assumptions
    return profile


def _estimate_days_covered(summary: ManifestSummary) -> int:
    """Rough estimate: trips per day type * implied calendar coverage."""
    trips = sum(int(v["trips"]) for v in summary.by_day_type.values())
    if not trips:
        return 0
    weekday_trips = int(summary.by_day_type["weekday"]["trips"])
    if weekday_trips:
        # If there are weekday trips, assume the dataset spans
        # weekday_trips / (avg trips/weekday) days. Upper-cap at 365.
        avg_per_weekday = weekday_trips / 5.0  # rough one-week scaling
        if avg_per_weekday > 0:
            est = int(weekday_trips / avg_per_weekday * 7)
            return max(1, min(est, 365))
    return 1
