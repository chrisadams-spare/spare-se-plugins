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
write cycle automatically, and pass a freshness guard (expected_updated_at)
so a concurrent edit between read and write aborts instead of being silently
overwritten.

Write safety: all mutating requests (POST/PUT/DELETE) are refused unless the
client points at the UAT host (api.uat.sparelabs.com) or SHOWTIME_ALLOW_PROD=1
is set. Simulations only run in UAT test-only orgs; this is a code-level rail
against accidentally pointing writes at a production API host.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import urlparse

import requests

from token_provider import TokenProvider

logger = logging.getLogger(__name__)

UAT_HOST = "api.uat.sparelabs.com"
_WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class SimcityError(Exception):
    """Raised when a simcity API call fails after retry."""

    def __init__(self, message: str, status_code: Optional[int] = None, body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class StaleSimulationError(SimcityError):
    """Raised when the simulation changed on the server between the read the
    edits were computed from and the PUT. Re-read and re-apply."""


class ProductionWriteRefused(SimcityError):
    """Raised when a write is attempted against a non-UAT host without
    SHOWTIME_ALLOW_PROD=1."""


def assert_write_allowed(base_url: str, method: str) -> None:
    """Refuse mutating requests against non-UAT hosts unless explicitly allowed.

    The org-level isTestOnly flag isn't visible at this layer (and its exact
    field name isn't verifiable from this codebase), so the enforceable rail
    is the API host: simcity and demo org-prep live on api.uat.sparelabs.com.
    Set SHOWTIME_ALLOW_PROD=1 to override deliberately.
    """
    if method.upper() not in _WRITE_METHODS:
        return
    if os.environ.get("SHOWTIME_ALLOW_PROD", "").strip() == "1":
        return
    host = (urlparse(base_url).hostname or "").lower()
    if host != UAT_HOST:
        raise ProductionWriteRefused(
            f"Refusing {method.upper()} against non-UAT host {host!r}. Showtime "
            f"writes are scoped to {UAT_HOST} (test-only orgs). Set "
            f"SHOWTIME_ALLOW_PROD=1 only if you are certain this is intended."
        )


class SimcityClient:
    """Thin REST wrapper for /v1/simcity/* endpoints.

    Default base URL targets the UAT environment (where simulations actually
    run — production orgs don't run sims). Override with the prod URL if Spare
    ever exposes simcity outside UAT (writes then require SHOWTIME_ALLOW_PROD=1).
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
        assert_write_allowed(self.base_url, method)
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
        """Iterate every simulation, paging behind the scenes.

        Keeps fetching while pages come back full, so pagination works even
        when the response omits `total`. Stops on the first short/empty page,
        or when `total` (if present) says we're done.
        """
        skip = 0
        page_size = 50
        while True:
            page = self.list_simulations(organization_id=organization_id, limit=page_size, skip=skip)
            data = page.get("data", [])
            for sim in data:
                yield sim
            skip += page_size
            total = page.get("total")
            if total is not None:
                if skip >= total:
                    break
            elif len(data) < page_size:
                break

    def get_simulation(self, simulation_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/v1/simcity/simulations/{simulation_id}")

    def create_simulation(self, simulation: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", "/v1/simcity/simulations", json=simulation)

    def update_simulation(
        self,
        simulation_id: str,
        simulation: Dict[str, Any],
        expected_updated_at: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Full-object PUT. Use the convenience methods below for partial updates.

        Freshness guard: pass expected_updated_at (the `updatedAt` value from
        the copy of the simulation your edits were computed from) and the
        client re-GETs the object immediately before the PUT. If the server's
        updatedAt no longer matches, the write aborts with
        StaleSimulationError instead of clobbering a concurrent edit —
        re-read the simulation and re-apply your changes.
        """
        if expected_updated_at is not None:
            current = self.get_simulation(simulation_id)
            current_updated_at = current.get("updatedAt")
            if current_updated_at != expected_updated_at:
                raise StaleSimulationError(
                    f"Simulation {simulation_id} changed since read "
                    f"(updatedAt was {expected_updated_at!r}, is now "
                    f"{current_updated_at!r}) — re-read the simulation and "
                    f"re-apply your edits before writing."
                )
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

    # -- convenience (read-modify-write, freshness-guarded) ------------------

    def enable(self, simulation_id: str, enabled_until_unix: int) -> Dict[str, Any]:
        sim = self.get_simulation(simulation_id)
        expected = sim.get("updatedAt")
        sim["status"] = "enabled"
        sim["enabledUntil"] = enabled_until_unix
        return self.update_simulation(simulation_id, sim, expected_updated_at=expected)

    def disable(self, simulation_id: str) -> Dict[str, Any]:
        # Re-fetch immediately before flipping status; the guarded update
        # re-checks updatedAt so a concurrent edit aborts rather than being
        # overwritten by this full-object PUT.
        sim = self.get_simulation(simulation_id)
        expected = sim.get("updatedAt")
        sim["status"] = "disabled"
        return self.update_simulation(simulation_id, sim, expected_updated_at=expected)

    def patch(self, simulation_id: str, **fields: Any) -> Dict[str, Any]:
        """Read-modify-write helper for partial updates. Top-level fields only.

        For nested updates (serviceSimulations, fleetSimulations) get the sim,
        mutate the structure, and call update_simulation directly — pass the
        original object's updatedAt as expected_updated_at to keep the
        freshness guard.
        """
        sim = self.get_simulation(simulation_id)
        expected = sim.get("updatedAt")
        sim.update(fields)
        return self.update_simulation(simulation_id, sim, expected_updated_at=expected)
