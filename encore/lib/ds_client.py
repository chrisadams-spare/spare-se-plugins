"""DS tool API client.

Wraps the (undocumented) /api/v1/* endpoints at ds-platform.int.sparelabs.ca.

Endpoints confirmed via Claude in Chrome network capture during plugin scoping:
  GET   /api/v1/levers/                  list lever definitions (assumptions schema)
  GET   /api/v1/levers/scenarios         pre-defined scenarios (Conservative/Midpoint/Optimistic)
  GET   /api/v1/roi/formats              output format options
  POST  /api/v1/levers/calculate         run ROI calculation (the headline)
  POST  /api/v1/analytics/track          telemetry — ignore

Inferred from convention (verify on first live run):
  POST  /api/v1/roi/upload               CSV upload for Advanced Mode
  POST  /api/v1/roi/report               request branded PDF for a calculation result
  GET   /api/v1/roi/report/{id}          download generated PDF

If a path turns out different, fix in one place — every method routes
through self._request().
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import requests

from token_provider import DSTokenProvider

logger = logging.getLogger(__name__)


class DSClientError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None, body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class DSClient:
    DEFAULT_BASE_URL = "https://ds-platform.int.sparelabs.ca"

    def __init__(
        self,
        token_provider: DSTokenProvider,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 60,
    ) -> None:
        self.token_provider = token_provider
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _headers(self, content_type: str = "application/json") -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token_provider.get_token()}",
            "Accept": "application/json",
            "Content-Type": content_type,
        }

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self.base_url}{path}"
        retry_done = False

        while True:
            response = requests.request(method, url, headers=self._headers(), timeout=self.timeout, **kwargs)

            if response.status_code == 401 and not retry_done:
                logger.info("DS returned 401 on %s %s — invalidating token and retrying", method, path)
                self.token_provider.invalidate()
                retry_done = True
                continue

            if not response.ok:
                raise DSClientError(
                    f"{method} {path} failed: {response.status_code}",
                    status_code=response.status_code,
                    body=response.text,
                )

            if not response.content:
                return None
            try:
                return response.json()
            except Exception:
                return response.content

    # -- Lever / scenario metadata ----------------------------------------

    def get_levers(self) -> Dict[str, Any]:
        """Fetch the lever schema. Returns the assumptions structure (productivity,
        AI Voice, fleet reduction, etc.) plus likely the NTD agency list bundled in.
        """
        return self._request("GET", "/api/v1/levers/")

    def get_scenarios(self) -> Any:
        """Pre-defined scenario presets — Conservative / Midpoint / Optimistic."""
        return self._request("GET", "/api/v1/levers/scenarios")

    def get_formats(self) -> Any:
        """Output format options for the ROI report (PDF, etc.)."""
        return self._request("GET", "/api/v1/roi/formats")

    # -- ROI calculation --------------------------------------------------

    def calculate(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Run the ROI calculation.

        Payload shape (inferred from the Simple Mode form — verify against
        actual /api/v1/levers/calculate request body on first live run):

            {
                "clientName": "Whitehorse Transit",
                "annualRidership": 150000,
                "annualVehicleHours": 85000,
                "annualCallVolume": null,
                "costPerVehicleHour": 75,
                "costPerCall": 4,
                "scenario": "midpoint",   # or "conservative" / "optimistic"
                "levers": {
                    "productivityImprovement": 0.10,
                    "appAdoptionYear1": 0.30,
                    "appAdoptionLongRun": 0.45,
                    "aiEligible": 0.66,
                    "aiResolutionYear1": 0.50,
                    "aiResolutionLongRun": 0.80,
                    "fleetReduction": 0.10,
                    "tncCostPerTrip": 25,
                    # ...other levers from /api/v1/levers/
                }
            }

        Build the payload from get_levers() + the SE's inputs. Don't hardcode
        the lever keys — read them from the schema response so we stay in sync
        as DS tool adds/removes assumptions.
        """
        return self._request("POST", "/api/v1/levers/calculate", json=payload)

    # -- Advanced mode (CSV upload) --------------------------------------

    def upload_csv(self, csv_path: str, ai_column_detection: bool = True) -> Dict[str, Any]:
        """Upload a CSV for Advanced Mode analysis.

        ENDPOINT INFERRED — verify on first run. Likely shapes:
            POST /api/v1/roi/upload  (multipart/form-data with 'file' field)
            POST /api/v1/levers/calculate-csv (multipart)
        """
        with open(csv_path, "rb") as f:
            files = {"file": (csv_path.split("/")[-1], f, "text/csv")}
            data = {"aiColumnDetection": "true" if ai_column_detection else "false"}
            url = f"{self.base_url}/api/v1/roi/upload"
            response = requests.post(
                url,
                headers={"Authorization": f"Bearer {self.token_provider.get_token()}"},
                files=files,
                data=data,
                timeout=self.timeout,
            )
            if response.status_code == 401:
                self.token_provider.invalidate()
                raise DSClientError("CSV upload 401 — re-auth needed", status_code=401)
            if not response.ok:
                raise DSClientError(
                    f"POST /api/v1/roi/upload failed: {response.status_code}",
                    status_code=response.status_code,
                    body=response.text,
                )
            return response.json()

    # -- Report download --------------------------------------------------

    def request_report(self, calculation_id: str, format: str = "pdf") -> Dict[str, Any]:
        """Request a branded report for a completed calculation. ENDPOINT INFERRED."""
        return self._request(
            "POST",
            "/api/v1/roi/report",
            json={"calculationId": calculation_id, "format": format},
        )

    def download_report(self, report_id: str) -> bytes:
        """Download the generated report binary. ENDPOINT INFERRED.

        Returns raw bytes (typically PDF). Caller writes to disk.
        """
        url = f"{self.base_url}/api/v1/roi/report/{report_id}"
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {self.token_provider.get_token()}"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.content
