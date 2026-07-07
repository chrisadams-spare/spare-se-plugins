"""Standard /v1/* API client for org-prep operations.

Sibling of simcity_client. Uses the same TokenProvider (session JWT) and the
same UAT base URL. Wraps the operational endpoints Showtime needs to be
self-sufficient — fleets, services, zones, vehicles, drivers, riders, plus
the read endpoints the audit skill uses (requests, duties).

Why this exists: the standalone Spare MCP plugin requires API-key auth and
only works with UAT-org-scoped keys. Showtime authenticates with a session
JWT (your user's token), which can hit the same underlying endpoints
directly — no second auth surface, no dependency on a plugin we don't own.

Write safety: mutating requests (POST/PUT/PATCH/DELETE) are refused unless
the client points at the UAT host (api.uat.sparelabs.com) or
SHOWTIME_ALLOW_PROD=1 is set — same rail as simcity_client.

Endpoint paths follow Spare's standard REST convention:
    LIST    GET    /v1/{resource}?organizationId=...&limit=...&skip=...
    GET     GET    /v1/{resource}/{id}
    CREATE  POST   /v1/{resource}
    UPDATE  PATCH  /v1/{resource}/{id}    (some resources use PUT — see notes)
    DELETE  DELETE /v1/{resource}/{id}

Resources confirmed against Spare's published OpenAPI docs at
https://developers.sparelabs.com/docs/public/access — every method below
maps to a documented endpoint. If a payload shape needs adjustment, the
docs are the source of truth; this client deliberately keeps creates
schema-light so the SKILL.md prompt drives the body construction (and
schema drift over time doesn't require client updates).
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Iterator, List, Optional

import requests

from simcity_client import assert_write_allowed
from token_provider import TokenProvider

logger = logging.getLogger(__name__)


class OrgClientError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None, body: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class OrgClient:
    """Standard Spare /v1/* REST client using session JWT auth.

    All methods take an organization_id explicitly — your session has access
    across orgs (Superadmin role attached to your user), so the API key
    doesn't disambiguate which org you mean.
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

    def _headers_for(self, organization_id: Optional[str]) -> Dict[str, str]:
        """Build auth headers. If organization_id given, use that org's user
        token. If None, use the superAdmin token (for cross-org admin endpoints
        like /v1/global/organizations).
        """
        if organization_id:
            token = self.token_provider.get_user_token(organization_id)
        else:
            token = self.token_provider.get_superadmin_token()
        return {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def request(self, method: str, path: str, organization_id: Optional[str] = None, **kwargs: Any) -> Any:
        """Generic request helper. All other methods route through this.

        organization_id: pass the org whose user-token should be used for auth.
            If None, uses the superAdmin token (cross-org admin endpoints).

        Use directly for one-off calls to endpoints not wrapped below.
        """
        assert_write_allowed(self.base_url, method)
        url = f"{self.base_url}{path}"
        retry_done = False
        scope = f"user-{organization_id}" if organization_id else "superadmin"

        while True:
            response = requests.request(method, url, headers=self._headers_for(organization_id), timeout=self.timeout, **kwargs)

            if response.status_code == 401 and not retry_done:
                logger.info("401 on %s %s — invalidating %s token and retrying", method, path, scope)
                self.token_provider.invalidate(scope)
                retry_done = True
                continue

            if not response.ok:
                raise OrgClientError(
                    f"{method} {path} failed: {response.status_code}",
                    status_code=response.status_code,
                    body=response.text,
                )

            if not response.content:
                return None
            return response.json()

    def _list(self, resource: str, organization_id: str, **extra_params: Any) -> Dict[str, Any]:
        params = {"organizationId": organization_id, "limit": extra_params.pop("limit", 50),
                  "skip": extra_params.pop("skip", 0), **extra_params}
        return self.request("GET", f"/v1/{resource}", organization_id=organization_id, params=params)

    def _list_all(self, resource: str, organization_id: str, **extra_params: Any) -> Iterator[Dict[str, Any]]:
        # Keeps fetching while pages come back full, so pagination works even
        # when a response omits `total` (same fix as SimcityClient.list_all_simulations).
        skip = 0
        page_size = 100
        while True:
            page = self._list(resource, organization_id, limit=page_size, skip=skip, **extra_params)
            data = page.get("data", [])
            for item in data:
                yield item
            skip += page_size
            total = page.get("total")
            if total is not None:
                if skip >= total:
                    break
            elif len(data) < page_size:
                break

    # -- organizations (cross-org — uses superAdmin token) ------------------

    def list_organizations(self, limit: int = 50, **filters: Any) -> Dict[str, Any]:
        # No organization_id passed → uses superAdmin token
        params = {"limit": limit, "orderBy": "name", "orderDirection": "ASC", **filters}
        return self.request("GET", "/v1/global/organizations", params=params)

    def get_organization(self, organization_id: str) -> Dict[str, Any]:
        # Uses the org's own user token — endpoint allows reading own-org info
        return self.request("GET", f"/v1/organizations/{organization_id}", organization_id=organization_id)

    def get_organization_configuration(self, organization_id: str) -> Dict[str, Any]:
        return self.request("GET", f"/v1/organizations/{organization_id}/configuration", organization_id=organization_id)

    # -- fleets --------------------------------------------------------------

    def list_fleets(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("fleets", organization_id, **filters)

    def list_all_fleets(self, organization_id: str) -> Iterator[Dict[str, Any]]:
        return self._list_all("fleets", organization_id)

    def get_fleet(self, fleet_id: str) -> Dict[str, Any]:
        return self.request("GET", f"/v1/fleets/{fleet_id}")

    def create_fleet(self, fleet: Dict[str, Any]) -> Dict[str, Any]:
        """Create a fleet. Body should match the Spare fleet shape:

            {
                "organizationId": "...",
                "name": "Whitehorse Demand Response",
                "dispatchType": "auto" | "manual",
                "isActive": true,
                ...
            }

        Construct the body via the SKILL.md prompt rather than hardcoding —
        Spare's fleet model has many optional fields and they evolve.
        """
        return self.request("POST", "/v1/fleets", json=fleet)

    # -- services ------------------------------------------------------------

    def list_services(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("services", organization_id, **filters)

    def list_all_services(self, organization_id: str) -> Iterator[Dict[str, Any]]:
        return self._list_all("services", organization_id)

    def get_service(self, service_id: str) -> Dict[str, Any]:
        return self.request("GET", f"/v1/services/{service_id}")

    def create_service(self, service: Dict[str, Any]) -> Dict[str, Any]:
        return self.request("POST", "/v1/services", json=service)

    # -- zones ---------------------------------------------------------------

    def list_zones(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("zones", organization_id, **filters)

    def list_all_zones(self, organization_id: str) -> Iterator[Dict[str, Any]]:
        return self._list_all("zones", organization_id)

    def create_zone(self, zone: Dict[str, Any]) -> Dict[str, Any]:
        """Create a zone. Body shape:

            {
                "organizationId": "...",
                "name": "City Limits",
                "geography": { "type": "Polygon", "coordinates": [[[lng, lat], ...]] }
            }
        """
        return self.request("POST", "/v1/zones", json=zone)

    # -- vehicles ------------------------------------------------------------

    def list_vehicles(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("vehicles", organization_id, **filters)

    def list_all_vehicles(self, organization_id: str) -> Iterator[Dict[str, Any]]:
        return self._list_all("vehicles", organization_id)

    def create_vehicle(self, vehicle: Dict[str, Any]) -> Dict[str, Any]:
        return self.request("POST", "/v1/vehicles", json=vehicle)

    # -- drivers / riders (read-only for v1; sim engine creates them) -------

    def list_drivers(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("drivers", organization_id, **filters)

    def list_riders(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("riders", organization_id, **filters)

    # -- generated-data reads (used by audit-simulation) --------------------

    def list_requests(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("requests", organization_id, **filters)

    def list_all_requests(self, organization_id: str, **filters: Any) -> Iterator[Dict[str, Any]]:
        return self._list_all("requests", organization_id, **filters)

    def list_duties(self, organization_id: str, **filters: Any) -> Dict[str, Any]:
        return self._list("duties", organization_id, **filters)

    def list_all_duties(self, organization_id: str, **filters: Any) -> Iterator[Dict[str, Any]]:
        return self._list_all("duties", organization_id, **filters)

    # -- bulk inventory snapshot (convenience for audit) -------------------

    def inventory(self, organization_id: str) -> Dict[str, List[Dict[str, Any]]]:
        """Return a snapshot of an org's fleets, services, zones, vehicles,
        drivers, riders, in one bundle. Used by the audit skill to feed
        org context to audit_checks.run_all_checks().
        """
        return {
            "fleets": list(self.list_all_fleets(organization_id)),
            "services": list(self.list_all_services(organization_id)),
            "zones": list(self.list_all_zones(organization_id)),
            "vehicles": list(self.list_all_vehicles(organization_id)),
            "drivers": list(self._list_all("drivers", organization_id)),
            "riders": list(self._list_all("riders", organization_id)),
        }
