"""Analytics V2 cube queries for the ROI handoff.

The roi-from-simulation skill needs three categories of metrics from the test org's
Analytics V2:

  - BPVH (boardings per vehicle hour) by day type (weekday/Saturday/Sunday)
  - OTP (on-time performance rate)
  - Trip counts by day type

These come from cubes — the Spare data model. As of 2026 the relevant cubes
are:

  - Request cube — primary source for trip counts and OTP basis rate
  - Duty Report cube — primary source for BPVH (sum boardings ÷ sum revenue hours)
  - Ridership Report cube — alternate source for trip counts

This module is a thin adapter. Each function takes an org ID and a date range
and returns a single number (or a small dict for breakdowns). It does NOT
implement the full cube query language — it builds a minimal POST body and
ships it to the analytics endpoint.

NOTE: cube endpoint paths are inferred and should be verified against the
production analytics API. Expect minor naming drift; the structure is right
even if specific field names change.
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

        TODO: verify exact endpoint path and request body shape against the
        live API. The structure here mirrors the pattern visible in the
        platform UI's network requests when running an analytics query.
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
    """Return {weekday: float, saturday: float, sunday: float} BPVH values."""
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
    """Return {weekday: float, saturday: float, sunday: float} OTP rates (0..1)."""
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
    """Return {weekday: count, saturday: count, sunday: count} trip totals."""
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
) -> Dict[str, Any]:
    """Pull boarding times, show rate, negotiation window, service hours from
    the underlying service definitions. Not analytics V2 — this hits the
    standard /v1/services endpoint.

    Returns a merged dict — if the sim has multiple services, takes the union
    of fields with sensible aggregation (e.g., averages for boarding times).
    """
    # TODO: implement using the same TokenProvider but against /v1/services/{id}
    # for each service_id, then aggregate.
    raise NotImplementedError("Wire to /v1/services in v0.2")
