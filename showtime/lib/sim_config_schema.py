"""Simulation config schema and validators.

The simcity API takes a single nested JSON object whose shape is:

  {
    organizationId: str,
    status: "enabled" | "disabled",
    daysToSchedule: int | null,
    simulationType: "demo" | "loadTest",
    enabledUntil: int (unix seconds),
    serviceSimulations: [ ServiceSimulation, ... ],
    fleetSimulations: [ FleetSimulation, ... ],
  }

Each service/fleet simulation has TWO modes — `manual` (configure distributions
from scratch) and `copyDay` (mirror a real production day). The shape differs
between modes; this module documents both and provides factory functions that
build valid payloads.

Why not Pydantic: keeping the dependency surface small. Plain dicts + helper
constructors + a runtime validator give us most of the value with zero install
overhead.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

# -- Defaults -----------------------------------------------------------------
# The HART-style daily request distribution most demos use as a starting point.
# Indexed by hour of day (0..23). Sums to 100.
DEFAULT_REQUEST_DISTRIBUTION: List[float] = [
    0, 0, 0, 0.2, 0.2, 1.4, 4.8, 7.2, 8.6, 8, 7.8, 7.8,
    7.8, 7.6, 10, 9.2, 6.8, 5, 3.2, 2.2, 1, 0.6, 0.4, 0.2,
]

# Reasonable mid-density duty start distribution. Sums to 100.
DEFAULT_DUTY_DISTRIBUTION: List[int] = [
    0, 0, 0, 0, 0, 0, 6, 6, 11, 12, 11, 9,
    7, 8, 10, 10, 6, 3, 1, 0, 0, 0, 0, 0,
]

DEFAULT_DRIVING_SPEED = {
    "drivingSpeedSlowPercentage": 10,
    "drivingSpeedFastPercentage": 10,
    "drivingSpeedSlowMultiplier": 0.9,
    "drivingSpeedFastMultiplier": 1.1,
}

DEFAULT_BOARDING = {"fastBoardingTimePercentage": 10, "slowBoardingTimePercentage": 10}

DEFAULT_CANCELLATIONS = {
    "cancellationsPercentageNoShow": 10,
    "cancellationsPercentageSameDay": 10,
    "cancellationsPercentageEarly": 10,
}


# -- Builders -----------------------------------------------------------------


def build_simulation(
    organization_id: str,
    simulation_type: str = "demo",
    days_to_schedule: int = 14,
    service_simulations: Optional[List[Dict[str, Any]]] = None,
    fleet_simulations: Optional[List[Dict[str, Any]]] = None,
    enabled_until_unix: Optional[int] = None,
) -> Dict[str, Any]:
    """Top-level simulation object factory.

    `enabled_until_unix` defaults to now + 14 days (the API max). For a `demo`
    sim, you'll typically want to start `disabled` and flip to `enabled` after
    creation; for `loadTest` similar. The status field is implicitly set to
    "disabled" here — call SimcityClient.enable() to flip it.
    """
    if simulation_type not in ("demo", "loadTest"):
        raise ValueError(f"simulation_type must be 'demo' or 'loadTest', got {simulation_type!r}")

    if enabled_until_unix is None:
        enabled_until_unix = int(time.time()) + 14 * 24 * 3600

    return {
        "organizationId": organization_id,
        "status": "disabled",
        "simulationType": simulation_type,
        "daysToSchedule": days_to_schedule if simulation_type == "demo" else None,
        "enabledUntil": enabled_until_unix,
        "demoDriverIds": None,
        "demoRiderIds": None,
        "serviceSimulations": service_simulations or [],
        "fleetSimulations": fleet_simulations or [],
    }


def build_service_simulation_manual(
    simulation_service_id: str,
    next_available_per_day: int = 0,
    leave_at_per_day: int = 75,
    arrive_by_per_day: int = 25,
    misbookings_percentage: int = 0,
    enable_overrides: bool = False,
    requests_distribution: Optional[List[float]] = None,
    cancellations: Optional[Dict[str, int]] = None,
    boarding: Optional[Dict[str, int]] = None,
    accessibility_features: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Manual-mode service simulation. Distributions configured from scratch."""
    return {
        "mode": "manual",
        "simulationServiceId": simulation_service_id,
        "enableOverrides": enable_overrides,
        "misbookingsPercentage": misbookings_percentage,
        "nextAvailableRequestsPerDay": next_available_per_day,
        "leaveAtRequestsPerDay": leave_at_per_day,
        "arriveByRequestsPerDay": arrive_by_per_day,
        "requestsDistribution": requests_distribution or list(DEFAULT_REQUEST_DISTRIBUTION),
        **(cancellations or DEFAULT_CANCELLATIONS),
        **(boarding or DEFAULT_BOARDING),
        "requestAccessibilityFeatureDistribution": accessibility_features or [],
    }


def build_service_simulation_copyday(
    simulation_service_id: str,
    production_organization_id: str,
    production_service_id: str,
    date_to_copy: str,  # "YYYY-MM-DD"
    date_to_start_scheduling: str,  # "YYYY-MM-DD"
    misbookings_percentage: int = 0,
    enable_overrides: bool = True,
    boarding: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """copyDay-mode service simulation. Replays a production day."""
    return {
        "mode": "copyDay",
        "simulationServiceId": simulation_service_id,
        "productionOrganizationId": production_organization_id,
        "productionServiceId": production_service_id,
        "dateToCopy": date_to_copy,
        "dateToStartScheduling": date_to_start_scheduling,
        "enableOverrides": enable_overrides,
        "misbookingsPercentage": misbookings_percentage,
        **(boarding or DEFAULT_BOARDING),
    }


def build_fleet_simulation_manual(
    simulation_fleet_id: str,
    duties_per_day: int = 5,
    duty_duration_seconds: int = 28800,  # 8 hours
    depot_lat_lng: Tuple[float, float] = (0.0, 0.0),
    duties_distribution: Optional[List[int]] = None,
    driving_speed: Optional[Dict[str, Any]] = None,
    simulate_live_messages: bool = True,
) -> Dict[str, Any]:
    """Manual-mode fleet simulation. Depot lat/lng is (lat, lng) but the API
    stores [lng, lat] (GeoJSON convention) — this function flips it for you."""
    lat, lng = depot_lat_lng
    return {
        "mode": "manual",
        "simulationFleetId": simulation_fleet_id,
        "dutiesPerDay": duties_per_day,
        "dutyDuration": duty_duration_seconds,
        "dutiesDepotLocation": {"type": "Point", "coordinates": [lng, lat]},
        "dutiesDistribution": duties_distribution or list(DEFAULT_DUTY_DISTRIBUTION),
        **(driving_speed or DEFAULT_DRIVING_SPEED),
        "simulateLiveMessages": simulate_live_messages,
    }


def build_fleet_simulation_copyday(
    simulation_fleet_id: str,
    production_organization_id: str,
    production_fleet_id: str,
    date_to_copy: str,
    date_to_start_scheduling: str,
    driving_speed: Optional[Dict[str, Any]] = None,
    simulate_live_messages: bool = True,
) -> Dict[str, Any]:
    """copyDay-mode fleet simulation. Mirrors a production day's duties."""
    return {
        "mode": "copyDay",
        "simulationFleetId": simulation_fleet_id,
        "productionOrganizationId": production_organization_id,
        "productionFleetId": production_fleet_id,
        "dateToCopy": date_to_copy,
        "dateToStartScheduling": date_to_start_scheduling,
        **(driving_speed or DEFAULT_DRIVING_SPEED),
        "simulateLiveMessages": simulate_live_messages,
    }


# -- Validation ---------------------------------------------------------------


class SimConfigError(ValueError):
    pass


def validate(simulation: Dict[str, Any]) -> List[str]:
    """Return a list of error strings (empty if the config looks valid)."""
    errors: List[str] = []

    required_top = ["organizationId", "simulationType", "enabledUntil",
                    "serviceSimulations", "fleetSimulations"]
    for field in required_top:
        if field not in simulation:
            errors.append(f"missing top-level field: {field}")

    if simulation.get("simulationType") not in ("demo", "loadTest"):
        errors.append("simulationType must be 'demo' or 'loadTest'")

    for i, svc in enumerate(simulation.get("serviceSimulations", [])):
        prefix = f"serviceSimulations[{i}]"
        mode = svc.get("mode")
        if mode not in ("manual", "copyDay"):
            errors.append(f"{prefix}: mode must be 'manual' or 'copyDay'")
            continue
        if "simulationServiceId" not in svc:
            errors.append(f"{prefix}: missing simulationServiceId")
        if mode == "manual":
            dist = svc.get("requestsDistribution", [])
            if len(dist) != 24:
                errors.append(f"{prefix}: requestsDistribution must be length 24, got {len(dist)}")
            elif abs(sum(dist) - 100) > 0.5:
                errors.append(f"{prefix}: requestsDistribution must sum to ~100, got {sum(dist)}")
        if mode == "copyDay":
            for f in ("productionOrganizationId", "productionServiceId", "dateToCopy", "dateToStartScheduling"):
                if f not in svc:
                    errors.append(f"{prefix}: missing {f}")

    for i, fleet in enumerate(simulation.get("fleetSimulations", [])):
        prefix = f"fleetSimulations[{i}]"
        mode = fleet.get("mode")
        if mode not in ("manual", "copyDay"):
            errors.append(f"{prefix}: mode must be 'manual' or 'copyDay'")
            continue
        if "simulationFleetId" not in fleet:
            errors.append(f"{prefix}: missing simulationFleetId")
        if mode == "manual":
            dist = fleet.get("dutiesDistribution", [])
            if len(dist) != 24:
                errors.append(f"{prefix}: dutiesDistribution must be length 24, got {len(dist)}")
            depot = fleet.get("dutiesDepotLocation") or {}
            coords = depot.get("coordinates", [])
            if len(coords) != 2:
                errors.append(f"{prefix}: dutiesDepotLocation must have [lng, lat]")
        if mode == "copyDay":
            for f in ("productionOrganizationId", "productionFleetId", "dateToCopy", "dateToStartScheduling"):
                if f not in fleet:
                    errors.append(f"{prefix}: missing {f}")

    return errors


def validate_or_raise(simulation: Dict[str, Any]) -> None:
    errors = validate(simulation)
    if errors:
        raise SimConfigError("Simulation config invalid:\n  - " + "\n  - ".join(errors))
