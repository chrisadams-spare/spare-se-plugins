"""Lever schema for DS tool calculations.

Confirmed from a real `POST /api/v1/levers/calculate` response: DS uses 5
lever categories with snake_case IDs. Each one has a typed `breakdown` shape
that echoes its inputs and intermediate values:

  optimization     — productivity improvement on dispatching
  self_serve       — Rider App adoption deflecting calls
  ai_voice         — AI Voice resolving calls before they hit a human
  commingling      — paratransit + microtransit shared service (only applies
                     when the agency runs both modes)
  open_fleet       — TNC/open-fleet overflow reducing dedicated fleet hours

Field naming is snake_case throughout. Build the calculation request body
with the same shape DS's UI sends.

Inferred request body (from breakdown fields in the response — verify the
exact wrapper structure on the next live run):

    {
        "client_name": "Whitehorse Transit",
        "annual_ridership": 500000,
        "annual_vehicle_hours": 250000,
        "annual_call_volume": 1250000,
        "cost_per_vehicle_hour": 95,
        "cost_per_call": 5,
        "service_types": ["paratransit"],
        "scenario": "midpoint",
        "levers": {
            "optimization": {"improvement_percent": 10},
            "self_serve": {
                "app_adoption_year1": 0.30,
                "app_adoption_long_run": 0.45,
                "impactable_call_percent": 0.90,
                "call_reduction_rate": 0.75
            },
            "ai_voice": {
                "ai_eligible_percent": 0.66,
                "resolution_rate_year1": 0.50,
                "resolution_rate_long_run": 0.80,
                "ai_cost_per_call": 0.75,
                "charge_failed_ai_calls": true
            },
            "open_fleet": {
                "fleet_reduction_percent": 0.10,
                "tnc_overflow_factor": 0.80,
                "tnc_cost_per_trip": 25
            }
        }
    }

(Commingling has no SE-tunable inputs — applies automatically when
service_types includes both paratransit and microtransit.)
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


# Documented levers and their tunable fields. The actual valid range for
# each comes from the schema response of GET /api/v1/levers/.
LEVER_FIELDS = {
    "optimization": ["improvement_percent"],
    "self_serve": [
        "app_adoption_year1",
        "app_adoption_long_run",
        "impactable_call_percent",
        "call_reduction_rate",
    ],
    "ai_voice": [
        "ai_eligible_percent",
        "resolution_rate_year1",
        "resolution_rate_long_run",
        "ai_cost_per_call",
        "charge_failed_ai_calls",
    ],
    "open_fleet": [
        "fleet_reduction_percent",
        "tnc_overflow_factor",
        "tnc_cost_per_trip",
    ],
    "commingling": [],  # no tunable inputs
}


# Reasonable defaults matching DS tool's UI defaults for the Midpoint scenario.
# Override via the /api/v1/levers/scenarios endpoint at runtime — these are
# fallbacks when the API call hasn't happened yet.
DEFAULT_MIDPOINT_LEVERS = {
    "optimization": {"improvement_percent": 10},
    "self_serve": {
        "app_adoption_year1": 0.30,
        "app_adoption_long_run": 0.45,
        "impactable_call_percent": 0.90,
        "call_reduction_rate": 0.75,
    },
    "ai_voice": {
        "ai_eligible_percent": 0.66,
        "resolution_rate_year1": 0.50,
        "resolution_rate_long_run": 0.80,
        "ai_cost_per_call": 0.75,
        "charge_failed_ai_calls": True,
    },
    "open_fleet": {
        "fleet_reduction_percent": 0.10,
        "tnc_overflow_factor": 0.80,
        "tnc_cost_per_trip": 25,
    },
}


def merge_lever_overrides(
    base_levers: Dict[str, Dict[str, Any]],
    overrides: Optional[Dict[str, Dict[str, Any]]],
) -> Dict[str, Dict[str, Any]]:
    """Apply per-lever overrides on top of a base preset.

    Overrides shape: {"optimization": {"improvement_percent": 15}, ...}.
    Unknown lever names or fields are flagged via ValueError.
    """
    if not overrides:
        return base_levers

    merged = {k: dict(v) if isinstance(v, dict) else v for k, v in base_levers.items()}

    for lever_id, fields in overrides.items():
        if lever_id not in LEVER_FIELDS:
            raise ValueError(f"Unknown lever: {lever_id!r}. Known: {list(LEVER_FIELDS.keys())}")
        valid_fields = LEVER_FIELDS[lever_id]
        for field, val in (fields or {}).items():
            if field not in valid_fields:
                raise ValueError(
                    f"Unknown field {field!r} on lever {lever_id!r}. "
                    f"Valid: {valid_fields}"
                )
            merged.setdefault(lever_id, {})[field] = val

    return merged


def build_calculation_payload(
    *,
    client_name: str,
    annual_ridership: int,
    annual_vehicle_hours: int,
    annual_call_volume: Optional[int] = None,
    cost_per_vehicle_hour: float = 95,
    cost_per_call: float = 5,
    service_types: Optional[List[str]] = None,
    scenario: str = "midpoint",
    scenario_presets: Optional[Dict[str, Any]] = None,
    lever_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Assemble the calculate request body.

    Pulls scenario lever defaults from `scenario_presets` (the
    /api/v1/levers/scenarios response). Falls back to DEFAULT_MIDPOINT_LEVERS
    if the scenario isn't found in the presets — better than crashing on
    first run if the scenarios endpoint shape differs from expectation.
    """
    base_levers = (
        (scenario_presets or {}).get(scenario)
        or (scenario_presets or {}).get(scenario, {}).get("levers")
        or DEFAULT_MIDPOINT_LEVERS
    )

    final_levers = merge_lever_overrides(base_levers, lever_overrides)

    return {
        "client_name": client_name,
        "annual_ridership": annual_ridership,
        "annual_vehicle_hours": annual_vehicle_hours,
        "annual_call_volume": annual_call_volume,
        "cost_per_vehicle_hour": cost_per_vehicle_hour,
        "cost_per_call": cost_per_call,
        "service_types": service_types or ["paratransit"],
        "scenario": scenario,
        "levers": final_levers,
    }
