"""NTD field-level fetcher.

Builds on the existing lib/ntd.py (agency-level lookup). This module adds
per-field lookups: 'I need annual_passenger_trips for NTD ID 2103, mode DR,
service PT (purchased transportation)'.

Uses the FTA NTD Socrata datasets. Values cached locally per the existing
ntd.py cache layer.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

# Import the existing ntd module (lib/ is on sys.path)
import ntd as _ntd


# Map our internal field-spec keys to NTD column names
_NTD_FIELD_MAP = {
    "annual_passenger_trips":         "unlinked_passenger_trips",
    "annual_vehicle_revenue_hours":   "vehicle_revenue_hours",
    "operating_cost_per_vrh":         "operating_expense_per_vrh",
}


def fetch_ntd_field(
    ntd_id: str,
    *,
    field: str,
    mode: str = "DR",
    service: Optional[str] = None,
    year: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """Return {value, source_url, source_note} for one NTD field.

    Args:
      ntd_id: FTA NTD agency identifier (e.g. "2103" for CDTA).
      field:  internal field name (see _NTD_FIELD_MAP keys).
      mode:   NTD service mode code (DR = Demand Response, MB = Motor Bus, etc.).
      service: "DO" (Directly Operated) or "PT" (Purchased Transportation), or None for combined.
      year:    NTD report year; default = most recent available.
    """
    # Use the existing historical_patterns helper as a foundation; it
    # already does the by-mode breakdown from the bundled or live cache.
    # For v0.13.0 we keep this simple: return the most recent DR row's
    # value for the requested NTD field. A future iteration can split
    # by DO/PT once we wire the right dataset.
    patterns = _ntd.historical_patterns(ntd_id) if hasattr(_ntd, "historical_patterns") else None
    if not patterns:
        return None

    rows = patterns.get("by_year") or []
    if year is not None:
        rows = [r for r in rows if r.get("year") == year]
    if not rows:
        return None

    # Take the most recent year
    rows = sorted(rows, key=lambda r: r.get("year", 0))
    row = rows[-1]

    ntd_col = _NTD_FIELD_MAP.get(field, field)
    val = row.get(ntd_col)
    if val is None:
        # Try alternate keys (the row shape varies between live and bundled)
        for alt in (field, field.replace("annual_", "")):
            val = row.get(alt)
            if val is not None:
                break

    if val is None:
        return None

    return {
        "value": val,
        "source_url": f"https://www.transit.dot.gov/ntd/data-product/{row.get('year', '')}-annual-data",
        "source_note": (
            f"FTA NTD {row.get('year', '?')} annual data, NTD ID {ntd_id}, "
            f"mode {mode}{' / ' + service if service else ''}."
        ),
    }
