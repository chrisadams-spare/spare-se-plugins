"""NTD agency data lookup against the FTA's open data portal.

Verified live endpoints (data.transportation.gov, Socrata-backed):

  - dataset 6y83-7vuw   "NTD Annual Data View - Service (by Agency)"
        One row per (agency x report_year). All-mode totals. The agency-level
        rollup encore wants for start-roi's headline mode.

  - dataset 4fir-qbim   "2022-2024 NTD Annual Data - Service (by Mode)"
        One row per (agency x mode x time_period). Filter
        max_time_period=Annual Total to get the annual rollup per mode.
        Used when encore needs a paratransit-only or fixed-route-only
        baseline (e.g., when the prospect only contracts demand-response).

Strategy:

  1. Try the live FTA Socrata endpoint (with a 30-day local cache).
  2. Fall back to bundled `lib/data/ntd_agencies.csv` if live fails.

The bundled CSV is a small illustrative snapshot for offline / smoke tests
- the real data lives at FTA. It is a DATED snapshot: each row carries its
data year (currently 2024). Maintainers should refresh it annually by
exporting the latest annual CSV from the dataset page (a yearly scheduled
task is a good reminder).

Usage:

    agency = lookup_agency("Whitehorse Transit")
    # -> {"name": "...", "annual_ridership": ..., "annual_vehicle_hours": ...,
    #     "annual_vehicle_miles": ..., "service_types": [...],
    #     "ntd_id": "...", "year": 2024, "source": "fta_live" | "bundled"}
"""
from __future__ import annotations

import csv
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

logger = logging.getLogger(__name__)


# How long fetched data stays fresh before we refetch
CACHE_TTL_DAYS = 30

# Verified FTA dataset IDs - update when newer years publish.
FTA_DATASET_AGENCY_ROLLUP = "6y83-7vuw"   # NTD Annual Data View - Service (by Agency)
FTA_DATASET_BY_MODE = "4fir-qbim"         # 2022-2024 NTD Annual Data - Service (by Mode)
FTA_BASE = "https://data.transportation.gov/resource"

# How many rows to ask for in one shot. The full dataset is ~25k rows so this
# is generous; if Socrata starts to throttle, lower this and paginate.
FTA_PAGE_LIMIT = 5000

# Mapping NTD service modes -> encore service_types
# DR = Demand Response, DT = Demand Response Taxi (both paratransit)
# MB = Motorbus, CB = Commuter Bus, RB = Rapid Bus (fixed route)
# Microtransit reports under DR-MTM/DR or one of several codes; agencies vary.
PARATRANSIT_MODES = {"DR", "DT"}
FIXED_ROUTE_MODES = {"MB", "CB", "RB", "TB", "LR", "HR", "CR", "YR"}


def cache_dir() -> Path:
    """Where we keep fetched NTD data + cache metadata."""
    override = os.environ.get("ENCORE_CACHE_DIR")
    if override:
        return Path(override)
    return Path.home() / ".encore" / "cache"


def bundled_data_path() -> Path:
    """Path to the bundled historical NTD snapshot (shipped with the plugin)."""
    return Path(__file__).parent / "data" / "ntd_agencies.csv"


# -- Public API ---------------------------------------------------------------


def lookup_agency(query: str, *, prefer_live: bool = True) -> Optional[Dict[str, Any]]:
    """Find an agency by free-text query (name, city, or state).

    Returns the most relevant match, or None if nothing's found.

    Search order:
      1. If `prefer_live` and fresh-cached FTA data exists: use it
      2. If `prefer_live` and cache is stale or missing: try live fetch
      3. Fall back to bundled historical snapshot
    """
    agencies = list(_load_agencies(prefer_live=prefer_live))
    if not agencies:
        return None

    q = query.lower().strip()
    candidates = []
    for a in agencies:
        name = (a.get("name") or "").lower()
        city = (a.get("city") or "").lower()
        state = (a.get("state") or "").lower()
        if name == q:
            score = 100
        elif name.startswith(q):
            score = 80
        elif q in name:
            score = 60
        elif q in city:
            score = 40
        elif q in state:
            score = 20
        else:
            continue
        candidates.append((score, a))

    if not candidates:
        return None
    candidates.sort(key=lambda x: -x[0])
    return candidates[0][1]


def search_agencies(query: str, limit: int = 10, *, prefer_live: bool = True) -> List[Dict[str, Any]]:
    """Return up to `limit` agencies matching the query, ranked."""
    agencies = list(_load_agencies(prefer_live=prefer_live))
    q = query.lower().strip()
    out = []
    for a in agencies:
        for f in ("name", "city", "state"):
            v = (a.get(f) or "").lower()
            if q in v:
                out.append(a)
                break
        if len(out) >= limit:
            break
    return out


# -- Loading -------------------------------------------------------------------


def _load_agencies(*, prefer_live: bool) -> Iterator[Dict[str, Any]]:
    """Yield agency records from whichever sources are available.

    Always returns the union of (live or cached) FTA data + bundled snapshot,
    deduplicated by ntd_id. Live data wins when both have an entry. The
    bundled snapshot covers Canadian / non-NTD-reporting agencies that don't
    appear in FTA at all (e.g., Whitehorse Transit).
    """
    primary: List[Dict[str, Any]] = []

    if prefer_live:
        primary = _load_cached() or []
        if not primary:
            fetched = _try_fetch_live()
            if fetched:
                _save_cache(fetched)
                primary = fetched
                logger.info("NTD: fetched live FTA data (%d agencies)", len(primary))
        else:
            logger.info("NTD: using cached FTA data (%d agencies)", len(primary))

    bundled = _load_bundled()

    # Merge: live first, then bundled entries that aren't already represented.
    seen_ids = {a.get("ntd_id") for a in primary if a.get("ntd_id")}
    seen_names = {(a.get("name") or "").lower() for a in primary if a.get("name")}

    for a in primary:
        yield a

    for a in bundled:
        if a.get("ntd_id") and a["ntd_id"] in seen_ids:
            continue
        if (a.get("name") or "").lower() in seen_names:
            continue
        yield a

    if not primary and not bundled:
        logger.warning("NTD: no live data and no bundled snapshot available")


def _load_cached() -> Optional[List[Dict[str, Any]]]:
    cache_file = cache_dir() / "ntd_agencies.json"
    if not cache_file.exists():
        return None

    try:
        data = json.loads(cache_file.read_text())
    except Exception as e:
        logger.warning("NTD cache read failed: %s", e)
        return None

    fetched_at = data.get("fetched_at", 0)
    if time.time() - fetched_at > CACHE_TTL_DAYS * 86400:
        logger.info("NTD cache stale (>%dd old), will refetch", CACHE_TTL_DAYS)
        return None

    return data.get("agencies", [])


def _save_cache(agencies: List[Dict[str, Any]]) -> None:
    cache_file = cache_dir() / "ntd_agencies.json"
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps({
        "fetched_at": time.time(),
        "agencies": agencies,
    }, indent=2))


def _try_fetch_live() -> Optional[List[Dict[str, Any]]]:
    """Fetch the latest annual rollup from FTA's by-agency dataset.

    Returns None on any failure - caller falls back to bundled.

    Implementation:
      - Pull the by-Agency rollup (6y83-7vuw): one row per agency per year.
      - Pull the by-Mode rollup (4fir-qbim, max_time_period=Annual Total) so
        we can derive service_types per agency.
      - For each agency, take the most recent report_year row, attach inferred
        service_types from the by-mode data.
    """
    try:
        import urllib.request
    except ImportError:
        return None

    by_agency = _socrata_get(
        FTA_DATASET_AGENCY_ROLLUP,
        params={"$limit": FTA_PAGE_LIMIT, "$order": "report_year DESC"},
    )
    if not by_agency:
        return None

    by_mode = _socrata_get(
        FTA_DATASET_BY_MODE,
        params={"$limit": FTA_PAGE_LIMIT, "max_time_period": "Annual Total"},
    ) or []

    # Aggregate modes per (ntd_id, report_year)
    mode_index: Dict[tuple, set] = {}
    for r in by_mode:
        key = (r.get("_5_digit_ntd_id"), r.get("report_year"))
        mode_index.setdefault(key, set()).add((r.get("mode") or "").upper())

    # Take the most recent record per agency
    most_recent: Dict[str, Dict[str, Any]] = {}
    for r in by_agency:
        nid = r.get("_5_digit_ntd_id")
        if not nid:
            continue
        existing = most_recent.get(nid)
        if existing and (existing.get("report_year") or "") >= (r.get("report_year") or ""):
            continue
        most_recent[nid] = r

    out = []
    for nid, r in most_recent.items():
        modes = mode_index.get((nid, r.get("report_year")), set())
        out.append(_normalize_fta_row(r, modes))

    out = [a for a in out if a]
    return out or None


def _socrata_get(dataset_id: str, params: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    """GET a Socrata resource and return its JSON body, or None on failure."""
    try:
        import urllib.parse
        import urllib.request
    except ImportError:
        return None

    qs = urllib.parse.urlencode(params)
    url = f"{FTA_BASE}/{dataset_id}.json?{qs}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "encore/0.5"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            if resp.status != 200:
                logger.debug("NTD %s: HTTP %d", dataset_id, resp.status)
                return None
            data = json.loads(resp.read())
            if not isinstance(data, list):
                return None
            return data
    except Exception as e:  # noqa: BLE001
        logger.debug("NTD %s fetch failed: %s", dataset_id, e)
        return None


def _normalize_fta_row(row: Dict[str, Any], modes: set) -> Optional[Dict[str, Any]]:
    """Normalize one by-Agency row + the agency's mode set into encore's schema."""
    name = row.get("agency") or row.get("max_agency")
    if not name:
        return None

    def _num(*keys) -> Optional[float]:
        for k in keys:
            if k in row and row[k] not in (None, ""):
                try:
                    return float(row[k])
                except (TypeError, ValueError):
                    continue
        return None

    service_types: List[str] = []
    if modes & PARATRANSIT_MODES:
        service_types.append("paratransit")
    if modes & FIXED_ROUTE_MODES:
        service_types.append("fixed_route")
    if not service_types:
        service_types.append("paratransit")  # default

    upt = _num("sum_unlinked_passenger_trips_upt")
    vrh = _num(
        "sum_actual_vehicles_passenger_car_revenue_hours",
        "sum_train_revenue_hours",
    )
    vrm = _num(
        "sum_actual_vehicles_passenger_car_revenue_miles",
        "sum_train_revenue_miles",
    )

    return {
        "name": name,
        "city": row.get("max_city"),
        "state": row.get("max_state"),
        "ntd_id": row.get("_5_digit_ntd_id"),
        "annual_ridership": int(upt) if upt else None,
        "annual_vehicle_hours": int(vrh) if vrh else None,
        "annual_vehicle_miles": int(vrm) if vrm else None,
        "annual_call_volume": None,    # not in NTD; encore estimates
        "service_types": service_types,
        "year": row.get("report_year"),
        "source": "fta_live",
        "modes": sorted(modes),
    }


def _load_bundled() -> List[Dict[str, Any]]:
    """Load the bundled historical snapshot. Always returns a list (possibly empty)."""
    p = bundled_data_path()
    if not p.exists():
        logger.warning("NTD bundled snapshot missing at %s", p)
        return []

    out = []
    try:
        with open(p, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                out.append(_normalize_bundled_row(row))
    except Exception as e:  # noqa: BLE001
        logger.warning("NTD bundled read failed: %s", e)
        return []

    return [a for a in out if a]


def _normalize_bundled_row(row: Dict[str, str]) -> Optional[Dict[str, Any]]:
    name = row.get("agency_name") or row.get("name")
    if not name:
        return None

    def _int(key: str) -> Optional[int]:
        v = row.get(key, "").strip()
        if not v:
            return None
        try:
            return int(float(v))
        except ValueError:
            return None

    service_types = [s.strip() for s in (row.get("service_types") or "paratransit").split("|")]

    return {
        "name": name,
        "city": row.get("city"),
        "state": row.get("state"),
        "ntd_id": row.get("ntd_id"),
        "annual_ridership": _int("annual_ridership"),
        "annual_vehicle_hours": _int("annual_vehicle_hours"),
        "annual_vehicle_miles": _int("annual_vehicle_miles"),
        "annual_call_volume": _int("annual_call_volume"),
        "service_types": service_types,
        "year": row.get("year"),
        "source": "bundled",
    }


# -- Pattern / growth analysis (uses historical regardless of fresh data) ----


def historical_patterns(agency_name: str) -> Optional[Dict[str, Any]]:
    """Pull multi-year trends for an agency from historical bundled data.

    Even when fresh FTA data is available, growth/decline patterns benefit
    from historical context. This function reads from the bundled snapshot
    only.

    Returns:
        {
            "ridership_trend": "growing" | "stable" | "declining",
            "yoy_ridership_change_pct": float,
            "years_available": [...]
        }
    or None if the agency isn't in the historical data.

    Future enhancement: bundled CSV needs multi-year rows per agency for
    this to do anything beyond a single snapshot. Currently returns None.
    """
    return None
