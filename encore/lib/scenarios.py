"""Canonical scenario presets — Conservative / Midpoint / Optimistic.

Derived from three real DS tool calculation responses (paratransit-only
agency, varying scenario). The constant fields (impactable_call_percent,
call_reduction_rate, ai_cost_per_call, charge_failed_ai_calls,
fleet_reduction_percent, tnc_cost_per_trip) are stable across scenarios.

If DS tool changes a default later, the divergence shows up as our local
result not matching DS's. Re-derive from a fresh sample then.
"""
from __future__ import annotations

from typing import Any, Dict


SCENARIO_PRESETS: Dict[str, Dict[str, Dict[str, Any]]] = {
    "conservative": {
        "optimization": {"improvement_percent": 5},
        "self_serve": {
            "app_adoption_year1": 0.20,
            "app_adoption_long_run": 0.30,
            "impactable_call_percent": 0.90,
            "call_reduction_rate": 0.75,
        },
        "ai_voice": {
            "ai_eligible_percent": 0.50,
            "resolution_rate_year1": 0.40,
            "resolution_rate_long_run": 0.70,
            "ai_cost_per_call": 0.75,
            "charge_failed_ai_calls": True,
        },
        "open_fleet": {
            "fleet_reduction_percent": 0.10,
            "tnc_overflow_factor": 0.90,
            "tnc_cost_per_trip": 25,
        },
    },
    "midpoint": {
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
    },
    "optimistic": {
        "optimization": {"improvement_percent": 15},
        "self_serve": {
            "app_adoption_year1": 0.40,
            "app_adoption_long_run": 0.60,
            "impactable_call_percent": 0.90,
            "call_reduction_rate": 0.75,
        },
        "ai_voice": {
            "ai_eligible_percent": 0.75,
            "resolution_rate_year1": 0.60,
            "resolution_rate_long_run": 0.90,
            "ai_cost_per_call": 0.75,
            "charge_failed_ai_calls": True,
        },
        "open_fleet": {
            "fleet_reduction_percent": 0.10,
            "tnc_overflow_factor": 0.70,
            "tnc_cost_per_trip": 25,
        },
    },
}


def get_scenario(name: str) -> Dict[str, Dict[str, Any]]:
    """Return the lever preset dict for a scenario, or raise ValueError."""
    name = (name or "").lower()
    if name not in SCENARIO_PRESETS:
        raise ValueError(
            f"Unknown scenario {name!r}. Valid: {list(SCENARIO_PRESETS.keys())}"
        )
    # Deep-ish copy so callers can mutate without affecting presets
    return {k: dict(v) for k, v in SCENARIO_PRESETS[name].items()}
