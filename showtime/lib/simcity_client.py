"""SimCity API client.

Wraps the (undocumented but stable) /v1/simcity/* endpoints. Authentication is
provided via a TokenProvider — see token_provider.py.

Endpoint surface, all confirmed against api.uat.sparelabs.com:
  GET    /v1/simcity/simulations                     list, paginated
  GET    /v1/simcity/simulations/{id}                read one
  POST   /v1/simcity/simulations                     create
  PUT    /v1/simcity/simulations/{id}                update (full-replace, not PATCH)
  DELETE /v1/simcity/simulations/{id}                delete
  POST   /v1/simcity/simulations/{id}/resetRequests  empty body
  POST   /v1/simcity/simulations/{id}/resetDuties    empty body

Important quirk: updates are PUT with the full simulation object as body, not
PATCH. The convenience methods (enable/disable, set_*) handle the read-modify-
write cycle automatically.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Iterator, List, Optional

import requests

from token_provider import TokenProvider

logger = logging.getLogger(__name__)


class SimcityError(Exception):
    """Raised when a simcity API call fails after retry."""

    def __init__(self, message: str, status_code: Optional[int] = None, body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class SimcityClient:
    """Thin REST wrapper for /v1/simcity/* endpoints.

    Default base URL targets the UAT environment (where simulations actually
    run — production orgs don't run sims). Override with the prod URL if Spare
    ever exposes simcity outside UAT.
    """

    DEFAULT_BASE_URL = "https://api.uat.sparelabs.com"

    def __init__(
        self,
        token_provider: TokenProvider,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 30,
    ) -> None:
        self.token_provider = token_provider
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # -- internal -----------------------------------------------------------

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token_provider.get_superadmin_token()}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, **kwargs) -> Any:
        url = f"{self.base_url}{path}"
        retry_done = False

        while True:
            response = requests.request(method, url, headers=self._headers(), timeout=self.timeout, **kwargs)

            # 401: token likely expired. Invalidate and retry once.
            if response.status_code == 401 and not retry_done:
                logger.info("simcity returned 401 on %s %s — invalidating token and retrying", method, path)
                self.token_provider.invalidate("superadmin")
                retry_done = True
                continue

            if not response.ok:
                raise SimcityError(
                    f"{method} {path} failed: {response.status_code}",
                    status_code=response.status_code,
                    body=response.text,
                )

            if not response.content:
                return None
            return response.json()

    # -- CRUD ---------------------------------------------------------------

    def list_simulations(
        self,
        organization_id: Optional[str] = None,
        limit: int = 20,
        skip: int = 0,
    ) -> Dict[str, Any]:
        """List simulations. Standard Spare pagination shape: {data, skip, limit, total}."""
        params: Dict[str, Any] = {"limit": limit, "skip": skip}
        if organization_id:
            params["organizationId"] = organization_id
        return self._request("GET", "/v1/simcity/simulations", params=params)

    def list_all_simulations(self, organization_id: Optional[str] = None) -> Iterator[Dict[str, Any]]:
        """Iterate every simulation, paging behind the scenes."""
        skip = 0
        page_size = 50
        while True:
            page = self.list_simulations(organization_id=organization_id, limit=page_size, skip=skip)
            for sim in page.get("data", []):
                yield sim
            total = page.get("total", 0)
            skip += page_size
            if skip >= total:
                break

    def get_simulation(self, simulation_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/v1/simcity/simulations/{simulation_id}")

    def create_simulation(self, simulation: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/v1/simcity/simulations", json=simulation)

    def update_simulation(self, simulation_id: str, simulation: Dict[str, Any]) -> Dict[str, Any]:
        """Full-object PUT. Use the convenience methods below for partial updates."""
        return self._request("PUT", f"/v1/simcity/simulations/{simulation_id}", json=simulation)

    def delete_simulation(self, simulation_id: str) -> None:
        self._request("DELETE", f"/v1/simcity/simulations/{simulation_id}")

    # -- actions ------------------------------------------------------------

    def reset_requests(self, simulation_id: str) -> Dict[str, Any]:
        """Wipe generated requests so the sim regenerates them on next tick."""
        return self._request("POST", f"/v1/simcity/simulations/{simulation_id}/resetRequests", json={})

    def reset_duties(self, simulation_id: str) -> Dict[str, Any]:
        """Wipe generated duties so the sim regenerates them on next tick."""
        return self._request("POST", f"/v1/simcity/simulations/{simulation_id}/resetDuties", json={})

    # -- convenience (read-modify-write) -----------------------------------

    def enable(self, simulation_id: str, enabled_until_unix: int) -> Dict[str, Any]:
        sim = self.get_simulation(simulation_id)
        sim["status"] = "enabled"
        sim["enabledUntil"] = enabled_until_unix
        return self.update_simulation(simulation_id, sim)

    def disable(self, simulation_id: str) -> Dict[str, Any]:
        sim = self.get_simulation(simulation_id)
        sim["status"] = "disabled"
        return self.update_simulation(simulation_id, sim)

    def patch(self, simulation_id: str, **fields: Any) -> Dict[str, Any]:
        """Read-modify-write helper for partial updates. Top-level fields only.

        For nested updates (serviceSimulations, fleetSimulations) get the sim,
        mutate the structure, and call update_simulation directly.
        """
        sim = self.get_simulation(simulation_id)
        sim.update(fields)
        return self.update_simulation(simulation_id, sim)
