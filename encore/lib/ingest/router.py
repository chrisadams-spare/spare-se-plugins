"""Top-level ingest dispatcher.

`ingest_file(path)` figures out what kind of file it is, routes to the
right ingest path, and returns an IngestResult that the severity engine
can merge into a profile.

Recognized file types:
  - CSV (trip rows, event rows, or shift rows)
  - PDF (TDP, SRP, operational summary)
  - text/markdown (paste blob with key:value metrics)
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field as _field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .vendor_profiles import VendorProfile, detect_vendor
from . import event_pivot


@dataclass
class IngestResult:
    """The structured output of an ingest.

    `derived` is a dict of canonical field name -> value, ready to be
    merged into a profile via severity.record_source().
    """
    source_path: str
    file_kind: str                     # csv | pdf | text
    vendor: Optional[str] = None       # vendor profile slug, if matched
    vendor_confidence: float = 0.0
    schema_type: Optional[str] = None  # trip_row | event_row | shift_row | metrics
    row_count: int = 0
    trip_count: int = 0
    derived: Dict[str, Any] = _field(default_factory=dict)
    warnings: List[str] = _field(default_factory=list)
    raw_trips: List[Dict[str, Any]] = _field(default_factory=list)   # for downstream day-type aggregation
    raw_shifts: List[Dict[str, Any]] = _field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_path": self.source_path,
            "file_kind": self.file_kind,
            "vendor": self.vendor,
            "vendor_confidence": self.vendor_confidence,
            "schema_type": self.schema_type,
            "row_count": self.row_count,
            "trip_count": self.trip_count,
            "derived": self.derived,
            "warnings": self.warnings,
            # raw rows are large; omit by default
        }


def ingest_file(path: str | Path) -> IngestResult:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(p)

    suffix = p.suffix.lower()
    if suffix == ".csv":
        return _ingest_csv(p)
    if suffix == ".pdf":
        return IngestResult(
            source_path=str(p),
            file_kind="pdf",
            warnings=["PDF ingest is handled by fetch/tdp_pdf.py, not ingest/. Pass to fetch."],
        )
    # Treat anything else as text/paste
    return _ingest_text(p)


# ---------------------------------------------------------------------------
# CSV ingest
# ---------------------------------------------------------------------------


def _ingest_csv(p: Path) -> IngestResult:
    with open(p, newline="", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        rows = list(reader)

    result = IngestResult(
        source_path=str(p),
        file_kind="csv",
        row_count=len(rows),
    )

    if not headers:
        result.warnings.append("Empty CSV (no header row).")
        return result

    # Try the metrics-CSV path first (two-column key:value layout)
    metrics = _try_metrics_csv(headers, rows)
    if metrics:
        result.schema_type = "metrics"
        result.derived = metrics
        return result

    # Detect vendor profile
    profile, confidence, mapping = detect_vendor(headers)
    if profile:
        result.vendor = profile.slug
        result.vendor_confidence = confidence
        result.schema_type = profile.schema_type

    # If it's a shift schema, hand to the shifts aggregator
    if profile and profile.schema_type == "shift_row":
        result.raw_shifts = rows
        result.derived = _aggregate_shifts(rows, mapping)
        return result

    # Event-row or trip-row schema -> aggregate to trip metrics
    if profile and profile.schema_type == "event_row":
        # Need an event-type column. If not present, fall back to trip_row aggregation.
        event_col = mapping.get("event_type") or mapping.get("status")
        if event_col and event_pivot.looks_like_event_rows(rows, event_col):
            trips = event_pivot.pivot_events_to_trips(rows, mapping)
        else:
            trips = _materialize_trip_rows(rows, mapping)
        result.raw_trips = trips
        result.trip_count = len(trips)
        result.derived = _aggregate_trips(trips)
        return result

    if profile and profile.schema_type == "trip_row":
        trips = _materialize_trip_rows(rows, mapping)
        result.raw_trips = trips
        result.trip_count = len(trips)
        result.derived = _aggregate_trips(trips)
        return result

    # Unknown schema; record what we found and let the SE intervene.
    result.warnings.append(
        f"Could not match CSV header to any known vendor profile. "
        f"Headers: {', '.join(headers[:8])}{'...' if len(headers) > 8 else ''}"
    )
    return result


def _materialize_trip_rows(
    rows: List[Dict[str, Any]],
    mapping: Dict[str, str],
) -> List[Dict[str, Any]]:
    """Rename each row's columns to canonical role names."""
    out = []
    for row in rows:
        trip = {}
        for role, col in mapping.items():
            v = row.get(col)
            if v not in (None, ""):
                trip[role] = v
        if trip:
            out.append(trip)
    return out


# ---------------------------------------------------------------------------
# Metrics-paste CSV (key, value)
# ---------------------------------------------------------------------------


_METRIC_KEY_ALIASES = {
    "annual_ridership": ["annual_ridership", "total_ridership", "star_ridership", "ridership"],
    "annual_vehicle_hours": ["annual_vehicle_hours", "annual_vrh", "vehicle_revenue_hours", "vrh"],
    "annual_call_volume": ["annual_call_volume", "call_volume", "calls_per_year", "total_calls"],
    "cost_per_vehicle_hour": ["cost_per_vehicle_hour", "cost_per_vh", "cost_per_revenue_hour"],
    "cost_per_call": ["cost_per_call"],
    "current_otp_pct": ["current_otp", "current_otp_pct", "otp", "otp_pct"],
}


def _try_metrics_csv(headers: List[str], rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Detect a two-column 'metric, value' layout."""
    if len(headers) < 2:
        return None
    h0, h1 = headers[0].strip().lower(), headers[1].strip().lower()
    if h0 not in ("metric", "key", "field", "name", "label"):
        return None
    if h1 not in ("value", "amount", "number"):
        return None

    out: Dict[str, Any] = {}
    for row in rows:
        key = (row.get(headers[0]) or "").strip().lower().replace(" ", "_")
        val_raw = (row.get(headers[1]) or "").strip()
        if not key or not val_raw:
            continue
        canonical = _resolve_metric_key(key)
        if not canonical:
            continue
        v = _parse_numeric(val_raw)
        if v is not None:
            out[f"operational.{canonical}"] = v
    return out or None


def _resolve_metric_key(key: str) -> Optional[str]:
    for canonical, aliases in _METRIC_KEY_ALIASES.items():
        if key in aliases:
            return canonical
    return None


def _parse_numeric(s: str) -> Optional[float]:
    s = s.replace(",", "").replace("$", "").replace("%", "").strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Trip aggregation -> ROI inputs
# ---------------------------------------------------------------------------


def _aggregate_trips(trips: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Trip-level aggregates that map to canonical profile fields.

    Conservative — we only emit fields when we have enough data to
    compute them confidently. Other fields are left for the severity
    engine to flag as needs-input.
    """
    if not trips:
        return {}

    completed = [t for t in trips if t.get("status", "completed") == "completed"]
    out: Dict[str, Any] = {}

    # If the CSV is a single-day sample, we cannot extrapolate to annual.
    # Instead emit a per-day-sample summary that the artifact can multiply.
    out["_csv_sample"] = {
        "rows": len(trips),
        "completed": len(completed),
        "no_show": sum(1 for t in trips if t.get("status") == "no_show"),
        "canceled": sum(1 for t in trips if t.get("status") == "canceled"),
    }

    # OTP if we have scheduled + actual pickup
    otp_samples = []
    for t in completed:
        sch = t.get("scheduled_pickup_time")
        act = t.get("actual_pickup_time")
        if not sch or not act:
            continue
        try:
            from datetime import datetime
            sch_dt = _parse_datetime(sch)
            act_dt = _parse_datetime(act)
            if sch_dt and act_dt:
                delta_min = (act_dt - sch_dt).total_seconds() / 60
                otp_samples.append(delta_min)
        except Exception:
            continue
    if otp_samples:
        # Window of [-1, +5] minutes is fixed-route; default to ADA 25-min for paratransit.
        # OTP engine reads the window from assumptions.otp_window_minutes; here we just
        # surface the raw delta-minute samples.
        out["_otp_delta_samples"] = otp_samples[:5000]  # cap memory

    return out


def _parse_datetime(s: str):
    from datetime import datetime
    if not s:
        return None
    s = str(s).strip()
    # Try a handful of common formats
    fmts = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y %I:%M %p",
    ]
    for fmt in fmts:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    # ISO with timezone
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def _aggregate_shifts(rows: List[Dict[str, Any]], mapping: Dict[str, str]) -> Dict[str, Any]:
    """Driver shifts -> total vehicle hours for the sample period."""
    start_col = mapping.get("shift_start")
    end_col = mapping.get("shift_end")
    if not start_col or not end_col:
        return {"_shifts_sample": {"rows": len(rows), "warning": "missing start/end columns"}}

    total_minutes = 0.0
    counted = 0
    for r in rows:
        start = _parse_datetime(r.get(start_col, ""))
        end = _parse_datetime(r.get(end_col, ""))
        if not start or not end:
            continue
        delta = (end - start).total_seconds() / 60
        if 0 < delta < 60 * 24:  # sanity-check single-shift span
            total_minutes += delta
            counted += 1

    return {
        "_shifts_sample": {
            "rows": len(rows),
            "counted": counted,
            "total_hours": round(total_minutes / 60, 1),
        }
    }


# ---------------------------------------------------------------------------
# Text / paste-block ingest
# ---------------------------------------------------------------------------


def _ingest_text(p: Path) -> IngestResult:
    text = p.read_text(encoding="utf-8", errors="replace")
    derived = _extract_metrics_from_text(text)
    return IngestResult(
        source_path=str(p),
        file_kind="text",
        schema_type="metrics" if derived else None,
        derived=derived,
        row_count=text.count("\n") + 1,
    )


def _extract_metrics_from_text(text: str) -> Dict[str, Any]:
    """Pull 'STAR Ridership: 367,862'-style key:value lines."""
    import re
    out: Dict[str, Any] = {}
    label_patterns = {
        "operational.annual_ridership": [
            r"(?:STAR|Paratransit) Ridership[^0-9]*([0-9,]{4,})",
            r"Annual Ridership[^0-9]*([0-9,]{4,})",
            r"Total Ridership[^0-9]*([0-9,]{4,})",
        ],
        "operational.annual_vehicle_hours": [
            r"Annual Vehicle (?:Revenue )?Hours[^0-9]*([0-9,.]{3,})",
        ],
        "operational.annual_call_volume": [
            r"Total Calls Answered(?: Annually)?[^0-9]*([0-9,]{4,})",
            r"Annual Call Volume[^0-9]*([0-9,]{4,})",
        ],
        "operational.current_otp_pct": [
            r"OTP[^0-9]*([0-9]{2,3}(?:\.[0-9])?)\s*%",
            r"On-Time Performance[^0-9]*([0-9]{2,3}(?:\.[0-9])?)\s*%",
        ],
        "operational.cost_per_vehicle_hour": [
            r"Cost per (?:Vehicle|Revenue) Hour[^0-9]*\$?\s*([0-9,.]+)",
        ],
    }
    for field, patterns in label_patterns.items():
        for pat in patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                v = m.group(1).replace(",", "")
                try:
                    out[field] = float(v) if "." in v or field.endswith("_pct") else int(v)
                    break
                except ValueError:
                    continue
    return out
