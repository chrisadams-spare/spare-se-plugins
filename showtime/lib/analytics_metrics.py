"""Analytics V2 cube queries for the ROI handoff.

The roi-from-simulation skill needs three categories of metrics from the test org's
Analytics V2:

  - BPVH (boardings per vehicle hour) by day type (weekday/Saturday/Sunday)
  - OTP (on-time performance rate) — OPTIONAL; see caveat below
  - Trip counts by day type

These come from cubes — the Spare data model. As of 2026 the relevant cubes
are:

  - Request cube — primary source for trip counts and OTP basis rate
  - Duty Report cube — primary source for BPVH (sum boardings ÷ sum revenue hours)
  - Ridership Report cube — alternate source for trip counts

This module is a thin adapter. Each function takes an AnalyticsClient, an org
ID, and a date range, and returns a per-day-type dict. It does NOT implement
the full cube query language — it builds a minimal POST body and ships it to
the analytics endpoint.

CAVEAT — endpoints inferred, verify before trusting numbers: the cube
endpoint path (/v1/analytics/queries) and measure/dimension names are
inferred from the platform UI's network traffic, not from published docs.
Expect naming drift. If a query fails (404/400), the roi-from-simulation
skill falls back to asking the SE for the numbers they already have from the
sim run; OTP in particular is optional in the handoff.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from token_provider import TokenProvider

logger = logging.getLogger(__name__)


class AnalyticsClient:
    """Light wrapper around Analytics V2 cube queries.

    Cube queries are POSTs to /v1/analytics/queries (verify path). The body
    describes a measure + dimensions + filters; response is a row set.
    """

    DEFAULT_BASE_URL = "https://api.uat.sparelabs.com"

    def __init__(self, token_provider: TokenProvider, base_url: str = DEFAULT_BASE_URL):
        self.token_provider = token_provider
        self.base_url = base_url.rstrip("/")

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token_provider.get_superadmin_token()}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def query_cube(
        self,
        cube: str,
        measures: List[str],
        dimensions: Optional[List[str]] = None,
        filters: Optional[List[Dict[str, Any]]] = None,
        time_dimension: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Run a cube query and return the row set.

        NOTE: exact endpoint path and request body shape are inferred from the
        platform UI's network requests and should be verified against the live
        API before the numbers go into a deliverable.
        """
        body = {
            "cube": cube,
            "measures": measures,
            "dimensions": dimensions or [],
            "filters": filters or [],
        }
        if time_dimension:
            body["timeDimensions"] = [time_dimension]

        url = f"{self.base_url}/v1/analytics/queries"
        response = requests.post(url, headers=self._headers(), json=body, timeout=60)

        if response.status_code == 401:
            self.token_provider.invalidate("superadmin")
            response = requests.post(url, headers=self._headers(), json=body, timeout=60)

        response.raise_for_status()
        return response.json().get("data", [])


# -- Metric fetchers ----------------------------------------------------------


def fetch_bpvh_by_day_type(
    client: AnalyticsClient,
    organization_id: str,
    start: datetime,
    end: datetime,
) -> Dict[str, Optional[float]]:
    """Return {weekday: float, saturday: float, sunday: float} BPVH values.

    One call returns ALL day types — do not call per day type.
    """
    rows = client.query_cube(
        cube="DutyReport",
        measures=["DutyReport.totalBoardings", "DutyReport.totalRevenueHours"],
        dimensions=["DutyReport.dayType"],
        filters=[
            {"member": "DutyReport.organizationId", "operator": "equals", "values": [organization_id]},
        ],
        time_dimension={
            "dimension": "DutyReport.date",
            "dateRange": [start.isoformat(), end.isoformat()],
        },
    )
    out: Dict[str, Optional[float]] = {"weekday": None, "saturday": None, "sunday": None}
    for r in rows:
        day_type = (r.get("DutyReport.dayType") or "").lower()
        boardings = r.get("DutyReport.totalBoardings", 0)
        hours = r.get("DutyReport.totalRevenueHours", 0)
        if day_type in out and hours:
            out[day_type] = round(boardings / hours, 2)
    return out


def fetch_otp_by_day_type(
    client: AnalyticsClient,
    organization_id: str,
    start: datetime,
    end: datetime,
) -> Dict[str, Optional[float]]:
    """Return {weekday: float, saturday: float, sunday: float} OTP rates (0..1).

    One call returns ALL day types. OPTIONAL metric: the Request-cube
    otpBasisRate measure is inferred and unverified — if this query fails,
    the skill should pull OTP from the sim results the SE already has and
    mark it optional in the handoff.
    """
    rows = client.query_cube(
        cube="Request",
        measures=["Request.otpBasisRate"],
        dimensions=["Request.dayType"],
        filters=[
            {"member": "Request.organizationId", "operator": "equals", "values": [organization_id]},
        ],
        time_dimension={
            "dimension": "Request.scheduledPickupTimestamp",
            "dateRange": [start.isoformat(), end.isoformat()],
        },
    )
    out: Dict[str, Optional[float]] = {"weekday": None, "saturday": None, "sunday": None}
    for r in rows:
        day_type = (r.get("Request.dayType") or "").lower()
        rate = r.get("Request.otpBasisRate")
        if day_type in out and rate is not None:
            out[day_type] = float(rate)
    return out


def fetch_trip_counts_by_day_type(
    client: AnalyticsClient,
    organization_id: str,
    start: datetime,
    end: datetime,
) -> Dict[str, int]:
    """Return {weekday: count, saturday: count, sunday: count} trip totals.

    One call returns ALL day types.
    """
    rows = client.query_cube(
        cube="Request",
        measures=["Request.count"],
        dimensions=["Request.dayType"],
        filters=[
            {"member": "Request.organizationId", "operator": "equals", "values": [organization_id]},
            {"member": "Request.status", "operator": "equals", "values": ["completed"]},
        ],
        time_dimension={
            "dimension": "Request.scheduledPickupTimestamp",
            "dateRange": [start.isoformat(), end.isoformat()],
        },
    )
    out: Dict[str, int] = {"weekday": 0, "saturday": 0, "sunday": 0}
    for r in rows:
        day_type = (r.get("Request.dayType") or "").lower()
        count = int(r.get("Request.count", 0))
        if day_type in out:
            out[day_type] = count
    return out


def fetch_service_parameters(
    client: Any,  # SimcityClient or generic API client
    organization_id: str,
    service_ids: List[str],
) -> Optional[Dict[str, Any]]:
    """Pull boarding times, show rate, negotiation window, service hours from
    the underlying service definitions (standard /v1/services, not Analytics V2).

    NOT YET IMPLEMENTED: returns None so callers can proceed with partial
    data instead of crashing. The handoff writer must OMIT the optional
    service_params block when this returns None; the SE can read the values
    off the sim object's serviceSimulations[] and the platform UI instead.
    (Implementation would GET /v1/services/{id} for each service_id via
    OrgClient and aggregate — averages for boarding times, union of hours.)
    """
    logger.info(
        "fetch_service_parameters not implemented — returning None; "
        "omit service_params from the handoff."
    )
    return None
