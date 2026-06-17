"""Self-contained ROI calculation engine.

Reverse-engineered from three real `POST /api/v1/levers/calculate` response
samples (Conservative, Midpoint, Optimistic) — see test_engine_matches_ds()
for the validation. Every formula reproduces DS tool's output to the cent.

Why this exists: when encore runs the calculation locally, the SE doesn't
need to log into DS tool, deal with Google OAuth, or worry about Cowork
sandbox networking. Faster, no auth friction, works offline.

The engine produces the exact same response shape DS returns:

    {
        "levers": {
            "optimization":  {"year1", "long_run", "applicable", "breakdown"},
            "self_serve":    {"year1", "long_run", "applicable", "breakdown"},
            "ai_voice":      {"year1", "long_run", "applicable", "breakdown"},
            "commingling":   {"year1", "long_run", "applicable", "breakdown"},
            "open_fleet":    {"year1", "long_run", "applicable", "breakdown"}
        },
        "total": {"year1", "long_run"}
    }

so existing presenters (lib/results.py) work against either DS-derived or
locally-computed responses interchangeably.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


# Year-1 ramp factors: long-run = full potential; year-1 = full × ramp.
# These came from a HART-era set of DS-tool calculation responses where every
# scenario showed the exact same Year-1 / long-run ratio per lever. They are
# reasonable defaults across paratransit deployments but agencies with
# materially different adoption curves should override via
# `assumptions.ramp_overrides.{optimization|open_fleet}` in the profile.
RAMP_OPTIMIZATION = 0.8
RAMP_OPEN_FLEET = 0.5


def calculate(
    *,
    client_name: str = "(unnamed)",
    annual_ridership: int,
    annual_vehicle_hours: int,
    annual_call_volume: Optional[int] = None,
    cost_per_vehicle_hour: float = 95,
    cost_per_call: float = 5,
    service_types: Optional[List[str]] = None,
    microtransit: Optional[Dict[str, Any]] = None,
    levers: Dict[str, Dict[str, Any]],
    # v1.1.0 multi-modal pillars. Each is optional; absent blocks
    # contribute $0 and old DR-only profiles render identically.
    fixed_route: Optional[Dict[str, Any]] = None,
    eam:         Optional[Dict[str, Any]] = None,
    extras:      Optional[Dict[str, Any]] = None,
    fr_levers:   Optional[Dict[str, Any]] = None,
    eam_levers:  Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compute the full ROI calculation locally. Returns the same shape DS
    tool's /api/v1/levers/calculate endpoint returns.

    `levers` is the per-category settings dict (see DEFAULT_MIDPOINT_LEVERS in
    lever_schema.py for an example). Validated by the schema layer before
    reaching here.
    """
    service_types = service_types or ["paratransit"]

    # Pass the agency's actual current BPVH so the engine projects from THAT,
    # not from a generic 2.0 baseline. Critical for SE credibility -- a CDTA-
    # style agency at 1.57 BPVH should project to ~1.73 at the midpoint, not 2.20.
    current_bpvh = (annual_ridership / annual_vehicle_hours) if annual_vehicle_hours else 0
    opt = _compute_optimization(
        current_vehicle_hours=annual_vehicle_hours,
        cost_per_vehicle_hour=cost_per_vehicle_hour,
        improvement_percent=levers["optimization"]["improvement_percent"],
        current_bpvh=current_bpvh,
    )

    # self_serve operates on annual_call_volume; if not provided, treat as 0
    # (all self-serve and ai_voice savings will be 0)
    if annual_call_volume:
        ss = _compute_self_serve(
            annual_call_volume=annual_call_volume,
            cost_per_call=cost_per_call,
            **levers["self_serve"],
        )
        ai = _compute_ai_voice(
            remaining_call_volume_year1=ss["breakdown"]["year1"]["remaining_calls"],
            remaining_call_volume_long_run=ss["breakdown"]["long_run"]["remaining_calls"],
            cost_per_call=cost_per_call,
            **levers["ai_voice"],
        )
    else:
        ss = _no_call_volume_lever()
        ai = _no_call_volume_lever()

    of = _compute_open_fleet(
        improved_vehicle_hours=opt["breakdown"]["improved_vehicle_hours"],
        cost_per_vehicle_hour=cost_per_vehicle_hour,
        annual_ridership=annual_ridership,
        **levers["open_fleet"],
    )

    cm = _compute_commingling(
        service_types=service_types,
        microtransit=microtransit,
        paratransit_cost_per_vh=cost_per_vehicle_hour,
    )

    # v1.1.0 pillars: Fixed Route, EAM, Extras. Each contributes $0 when its
    # input block is absent so DR-only profiles render identically.
    fr_in    = fixed_route or {}
    eam_in   = eam or {}
    fr_l     = fr_levers  or {}
    eam_l    = eam_levers or {}
    fr_result = _compute_fixed_route(
        annual_vrh=float(fr_in.get("annual_vrh") or 0),
        cost_per_vrh=float(fr_in.get("cost_per_vrh") or 0),
        driver_count=float(fr_in.get("driver_count") or 0),
        supervisor_count=float(fr_in.get("supervisor_count") or 0),
        loaded_cost_per_fte=float(fr_in.get("loaded_cost_per_fte") or 95000),
        optimization_pct_y1=float(fr_l.get("optimization_pct_y1") or 0),
        optimization_pct_long_run=float(fr_l.get("optimization_pct_long_run") or 0),
        dispatch_efficiency_pct_y1=float(fr_l.get("dispatch_efficiency_pct_y1") or 0),
        dispatch_efficiency_pct_long_run=float(fr_l.get("dispatch_efficiency_pct_long_run") or 0),
    )
    eam_result = _compute_eam(
        annual_maintenance_spend=float(eam_in.get("annual_maintenance_spend") or 0),
        fleet_size=int(eam_in.get("fleet_size") or 0),
        incumbent_license_cost=float(eam_in.get("incumbent_license_cost") or 0),
        retire_incumbent_license=bool(eam_in.get("retire_incumbent_license", True)),
        maintenance_efficiency_pct_y1=float(eam_l.get("maintenance_efficiency_pct_y1") or 0),
        maintenance_efficiency_pct_long_run=float(eam_l.get("maintenance_efficiency_pct_long_run") or 0),
    )
    extras_result = _compute_extras(extras)

    total_year1 = (opt["year1"] + ss["year1"] + ai["year1"] + cm["year1"] + of["year1"]
                   + fr_result["year1"] + eam_result["year1"] + extras_result["year1"])
    total_long_run = (
        opt["long_run"] + ss["long_run"] + ai["long_run"] + cm["long_run"] + of["long_run"]
        + fr_result["long_run"] + eam_result["long_run"] + extras_result["long_run"]
    )

    return {
        "levers": {
            "optimization": opt,
            "self_serve":   ss,
            "ai_voice":     ai,
            "commingling":  cm,
            "open_fleet":   of,
        },
        "pillars": {
            "fixed_route": fr_result,
            "eam":         eam_result,
            "extras":      extras_result,
        },
        "total": {"year1": total_year1, "long_run": total_long_run},
    }


# -- Optimization / Dispatching ----------------------------------------------


def _compute_optimization(
    *,
    current_vehicle_hours: float,
    cost_per_vehicle_hour: float,
    improvement_percent: float,
    current_bpvh: float = 0,
) -> Dict[str, Any]:
    # Project from the agency's actual current BPVH if provided. Fall back to a
    # 2.0 baseline only if no BPVH was passed (legacy callers). This is what
    # makes the productivity projection defensible -- it scales with where the
    # agency starts, not from a hardcoded HART-era reference.
    current_productivity = current_bpvh if current_bpvh else 2.0
    improved_productivity = current_productivity * (1 + improvement_percent / 100)
    improved_vehicle_hours = current_vehicle_hours / (1 + improvement_percent / 100)
    vehicle_hours_saved = current_vehicle_hours - improved_vehicle_hours
    full_potential_savings = vehicle_hours_saved * cost_per_vehicle_hour

    return {
        "year1": full_potential_savings * RAMP_OPTIMIZATION,
        "long_run": full_potential_savings,
        "applicable": True,
        "breakdown": {
            "current_productivity": current_productivity,
            "improved_productivity": improved_productivity,
            "improvement_percent": improvement_percent,
            "current_vehicle_hours": current_vehicle_hours,
            "improved_vehicle_hours": improved_vehicle_hours,
            "vehicle_hours_saved": vehicle_hours_saved,
            "full_potential_savings": full_potential_savings,
            "cost_per_vehicle_hour": cost_per_vehicle_hour,
        },
    }


# -- Self-Serve Tools (Rider App) --------------------------------------------


def _compute_self_serve(
    *,
    annual_call_volume: int,
    cost_per_call: float,
    impactable_call_percent: float = 0.9,
    call_reduction_rate: float = 0.75,
    app_adoption_year1: float,
    app_adoption_long_run: float,
) -> Dict[str, Any]:
    impactable_calls = annual_call_volume * impactable_call_percent

    calls_avoided_y1 = impactable_calls * call_reduction_rate * app_adoption_year1
    remaining_y1 = impactable_calls - calls_avoided_y1
    year1 = calls_avoided_y1 * cost_per_call

    calls_avoided_lr = impactable_calls * call_reduction_rate * app_adoption_long_run
    remaining_lr = impactable_calls - calls_avoided_lr
    long_run = calls_avoided_lr * cost_per_call

    return {
        "year1": year1,
        "long_run": long_run,
        "applicable": True,
        "breakdown": {
            "annual_call_volume": annual_call_volume,
            "impactable_call_percent": impactable_call_percent,
            "impactable_calls": impactable_calls,
            "call_reduction_rate": call_reduction_rate,
            "cost_per_call": cost_per_call,
            "year1": {
                "app_adoption": app_adoption_year1,
                "calls_avoided": calls_avoided_y1,
                "remaining_calls": remaining_y1,
            },
            "long_run": {
                "app_adoption": app_adoption_long_run,
                "calls_avoided": calls_avoided_lr,
                "remaining_calls": remaining_lr,
            },
        },
    }


# -- AI Voice ----------------------------------------------------------------


def _compute_ai_voice(
    *,
    remaining_call_volume_year1: float,
    remaining_call_volume_long_run: float,
    cost_per_call: float,
    ai_eligible_percent: float,
    resolution_rate_year1: float,
    resolution_rate_long_run: float,
    ai_cost_per_call: float = 0.75,
    charge_failed_ai_calls: bool = True,
) -> Dict[str, Any]:
    """AI voice savings.

    Subtle quirk: each horizon (year1 / long_run) operates on its OWN
    remaining-calls base. After long-run app adoption pulls more calls out
    of the queue, fewer calls remain for AI voice to handle — so
    long-run AI voice savings are computed against a smaller base than
    year-1's. The breakdown display field `remaining_call_volume` shows the
    year-1 base for human-readable consistency, but the long_run subcalc
    uses its own base.
    """

    def _horizon(remaining: float, resolution_rate: float) -> Dict[str, Any]:
        ai_forwarded = remaining * ai_eligible_percent
        direct = remaining - ai_forwarded
        current_cost = remaining * cost_per_call
        ai_resolved = ai_forwarded * resolution_rate
        ai_escalated = ai_forwarded - ai_resolved
        if charge_failed_ai_calls:
            new_cost = (
                direct * cost_per_call
                + ai_resolved * ai_cost_per_call
                + ai_escalated * (ai_cost_per_call + cost_per_call)
            )
        else:
            new_cost = (
                direct * cost_per_call
                + ai_resolved * ai_cost_per_call
                + ai_escalated * cost_per_call
            )
        return {
            "remaining": remaining,
            "current_cost": current_cost,
            "ai_forwarded": ai_forwarded,
            "direct": direct,
            "resolution_rate": resolution_rate,
            "ai_resolved_calls": ai_resolved,
            "ai_escalated_calls": ai_escalated,
            "new_cost": new_cost,
            "savings": current_cost - new_cost,
        }

    y1 = _horizon(remaining_call_volume_year1, resolution_rate_year1)
    lr = _horizon(remaining_call_volume_long_run, resolution_rate_long_run)

    # Breakdown surfaces year1's call-volume figures (matching DS's display
    # convention) but computes long_run savings against long_run base.
    return {
        "year1": y1["savings"],
        "long_run": lr["savings"],
        "applicable": True,
        "breakdown": {
            "remaining_call_volume": y1["remaining"],
            "ai_eligible_percent": ai_eligible_percent,
            "ai_forwarded_calls": y1["ai_forwarded"],
            "direct_to_human_calls": y1["direct"],
            "human_cost_per_call": cost_per_call,
            "ai_cost_per_call": ai_cost_per_call,
            "charge_failed_ai_calls": charge_failed_ai_calls,
            "current_cost": y1["current_cost"],
            "year1": {
                "resolution_rate": resolution_rate_year1,
                "ai_resolved_calls": y1["ai_resolved_calls"],
                "ai_escalated_calls": y1["ai_escalated_calls"],
                "new_cost": y1["new_cost"],
            },
            "long_run": {
                "resolution_rate": resolution_rate_long_run,
                # DS displays long_run resolved/escalated as if computed on
                # the year1 forwarded count — keeping that convention for
                # consistency with the API's response shape:
                "ai_resolved_calls": y1["ai_forwarded"] * resolution_rate_long_run,
                "ai_escalated_calls": y1["ai_forwarded"] * (1 - resolution_rate_long_run),
                "new_cost": (
                    y1["direct"] * cost_per_call
                    + y1["ai_forwarded"] * resolution_rate_long_run * ai_cost_per_call
                    + y1["ai_forwarded"] * (1 - resolution_rate_long_run) * (
                        (ai_cost_per_call + cost_per_call) if charge_failed_ai_calls
                        else cost_per_call
                    )
                ),
            },
        },
    }


# -- Open Fleet / TNC Utilization --------------------------------------------


def _compute_open_fleet(
    *,
    improved_vehicle_hours: float,
    cost_per_vehicle_hour: float,
    annual_ridership: int,
    fleet_reduction_percent: float,
    tnc_overflow_factor: float,
    tnc_cost_per_trip: float,
) -> Dict[str, Any]:
    vh_saved = improved_vehicle_hours * fleet_reduction_percent
    vh_savings_value = vh_saved * cost_per_vehicle_hour
    trips_to_tnc = annual_ridership * fleet_reduction_percent * tnc_overflow_factor
    tnc_cost = trips_to_tnc * tnc_cost_per_trip
    full_potential_savings = vh_savings_value - tnc_cost

    # If TNC overflow would cost more than the VH savings, the lever isn't
    # net-positive for this profile - typical for high-ridership-per-VH
    # agencies (e.g., dense fixed-route systems). Mark inapplicable so it
    # contributes $0 instead of dragging the total negative.
    if full_potential_savings <= 0:
        return {
            "year1": 0,
            "long_run": 0,
            "applicable": False,
            "breakdown": {
                "reason": (
                    "TNC overflow cost exceeds vehicle-hour savings at this "
                    "agency's ridership-per-VH ratio. Lever is net-negative "
                    "for the current operational profile."
                ),
                "vh_savings_value": vh_savings_value,
                "tnc_cost": tnc_cost,
                "full_potential_savings": full_potential_savings,
            },
        }

    return {
        "year1": full_potential_savings * RAMP_OPEN_FLEET,
        "long_run": full_potential_savings,
        "applicable": True,
        "breakdown": {
            "fleet_reduction_percent": fleet_reduction_percent,
            "tnc_overflow_factor": tnc_overflow_factor,
            "annual_vehicle_hours": improved_vehicle_hours,
            "vh_saved": vh_saved,
            "vh_savings_value": vh_savings_value,
            "annual_ridership": annual_ridership,
            "trips_to_tnc": trips_to_tnc,
            "tnc_cost_per_trip": tnc_cost_per_trip,
            "tnc_cost": tnc_cost,
            "full_potential_savings": full_potential_savings,
            "cost_per_vehicle_hour": cost_per_vehicle_hour,
        },
    }


# -- Commingling --------------------------------------------------------------


def _compute_commingling(
    *,
    service_types: List[str],
    microtransit: Optional[Dict[str, Any]] = None,
    paratransit_cost_per_vh: float = 95,
) -> Dict[str, Any]:
    """Commingling lever: value of running paratransit + microtransit on one
    Spare platform with shared dispatch, shared fleet flexibility, and a single
    software stack.

    Two savings buckets:
    1. Platform consolidation -- retire the second vendor stack for the second
       mode. Default $75K/year; overridable per profile via
       microtransit.platform_consolidation_savings. Set to 0 if the agency does
       not run a separate vendor for the second mode.
    2. Operational efficiency on the microtransit fleet -- cross-mode dispatch,
       shared analytics, and fleet flexibility into peak paratransit demand at
       marginal cost. Default Year-1: 5% of microtransit operating cost.
       Default Long-run: 8%. Both rates overridable per profile.

    When microtransit annual_vehicle_hours and cost_per_vh aren't provided, the
    operational-efficiency bucket is skipped and only platform consolidation
    contributes.
    """
    multi_modal_set = {"paratransit", "microtransit"}
    has_both = len(set(service_types) & multi_modal_set) >= 2

    if not has_both and not microtransit:
        return {
            "year1": 0,
            "long_run": 0,
            "applicable": False,
            "breakdown": {
                "reason": (
                    "Commingling requires both paratransit and microtransit. "
                    "Provide service_types=['paratransit','microtransit'] and a "
                    "microtransit profile block to unlock this lever."
                ),
                "service_types": service_types,
            },
        }

    mt = microtransit or {}
    mt_vrh = float(mt.get("annual_vehicle_hours") or 0)
    mt_cost_per_vh = float(mt.get("cost_per_vh") or paratransit_cost_per_vh)
    mt_opex = mt_vrh * mt_cost_per_vh
    platform_savings = float(mt.get("platform_consolidation_savings", 75000))

    eff_y1_pct = float(mt.get("efficiency_y1_pct", 0.05))
    eff_lr_pct = float(mt.get("efficiency_long_run_pct", 0.08))
    eff_y1 = mt_opex * eff_y1_pct
    eff_lr = mt_opex * eff_lr_pct

    year1 = eff_y1 + platform_savings
    long_run = eff_lr + platform_savings

    return {
        "year1": year1,
        "long_run": long_run,
        "applicable": True,
        "breakdown": {
            "service_types": service_types,
            "microtransit_vrh": mt_vrh,
            "microtransit_cost_per_vh": mt_cost_per_vh,
            "microtransit_opex_estimate": mt_opex,
            "platform_consolidation_savings": platform_savings,
            "efficiency_y1_pct": eff_y1_pct,
            "efficiency_long_run_pct": eff_lr_pct,
            "efficiency_y1_savings": eff_y1,
            "efficiency_long_run_savings": eff_lr,
            "note": (
                "Year-1 = (microtransit_opex x efficiency_y1_pct) + "
                "platform_consolidation_savings. Long-run uses efficiency_long_run_pct."
            ),
        },
    }


def _no_call_volume_lever() -> Dict[str, Any]:
    """Returned for self_serve / ai_voice when annual_call_volume is unknown."""
    return {
        "year1": 0,
        "long_run": 0,
        "applicable": False,
        "breakdown": {"reason": "annual_call_volume not provided"},
    }


# ===========================================================================
# v1.1.0: multi-modal pillars (Fixed Route, EAM, Extras)
# ===========================================================================
#
# These complement the five demand-response levers above. Each pillar returns
# a {year1, long_run, applicable, breakdown} dict that mirrors the DR-lever
# shape, and the calculate() roll-up sums them into the total. When a pillar's
# input block is absent from the profile, the pillar is non-applicable and
# contributes $0 — keeps DR-only profiles rendering identically to pre-v1.1.
#
# Pillar ramp factors (analogous to RAMP_OPTIMIZATION):
RAMP_FR_OPTIMIZATION = 0.75    # FR optimization ramps a bit slower than DR
RAMP_EAM             = 0.70    # EAM efficiency takes longer to materialize


# -- Fixed Route -------------------------------------------------------------

def _compute_fixed_route(
    *,
    annual_vrh: float = 0,
    cost_per_vrh: float = 0,
    driver_count: float = 0,
    supervisor_count: float = 0,
    loaded_cost_per_fte: float = 95000,
    optimization_pct_y1: float = 0,
    optimization_pct_long_run: float = 0,
    dispatch_efficiency_pct_y1: float = 0,
    dispatch_efficiency_pct_long_run: float = 0,
) -> Dict[str, Any]:
    """Fixed Route pillar. Two sub-levers:

      1. Service-design / optimization on FR VRH. Modest by default
         (FR ops are tighter than DR), tunable via scenario presets.
      2. Dispatch + supervisor time recovery. Percent of labor cost
         freed by automating routine dispatch tasks (driver assignment,
         schedule adjustments, real-time recovery).

    AI Voice deflection is NOT modeled here. When the call center is
    system-wide (FR+DR), the DR ai_voice lever already runs on the
    combined call volume; double-counting would inflate the figure.
    When the call center is DR-only, FR call deflection isn't available
    today, so no contribution either way.
    """
    if not annual_vrh or not cost_per_vrh:
        return {
            "year1": 0,
            "long_run": 0,
            "applicable": False,
            "breakdown": {"reason": (
                "Fixed Route requires annual_vrh and cost_per_vrh. "
                "Add operational.fixed_route.{annual_vrh, cost_per_vrh} "
                "to the profile to enable."
            )},
        }

    annual_opex   = annual_vrh * cost_per_vrh
    fr_labor_cost = (driver_count + supervisor_count) * loaded_cost_per_fte

    opt_y1 = annual_opex * (optimization_pct_y1 or 0)
    opt_lr = annual_opex * (optimization_pct_long_run or 0)

    disp_y1 = fr_labor_cost * (dispatch_efficiency_pct_y1 or 0)
    disp_lr = fr_labor_cost * (dispatch_efficiency_pct_long_run or 0)

    year1    = opt_y1 + disp_y1
    long_run = opt_lr + disp_lr

    return {
        "year1":      year1,
        "long_run":   long_run,
        "applicable": True,
        "breakdown": {
            "annual_vrh":                       annual_vrh,
            "cost_per_vrh":                     cost_per_vrh,
            "annual_opex":                      annual_opex,
            "fr_labor_cost":                    fr_labor_cost,
            "optimization_pct_y1":              optimization_pct_y1,
            "optimization_pct_long_run":        optimization_pct_long_run,
            "optimization_y1_savings":          opt_y1,
            "optimization_long_run_savings":    opt_lr,
            "dispatch_efficiency_pct_y1":       dispatch_efficiency_pct_y1,
            "dispatch_efficiency_pct_long_run": dispatch_efficiency_pct_long_run,
            "dispatch_y1_savings":              disp_y1,
            "dispatch_long_run_savings":        disp_lr,
            "note": (
                "Year-1 = (annual_opex x optimization_pct_y1) + "
                "(fr_labor_cost x dispatch_efficiency_pct_y1). "
                "AI Voice deflection is modeled once in the DR ai_voice lever "
                "against the combined system-wide call volume; not double-counted here."
            ),
        },
    }


# -- EAM (Fleet Maintenance) -------------------------------------------------

def _compute_eam(
    *,
    annual_maintenance_spend: float = 0,
    fleet_size: int = 0,
    incumbent_license_cost: float = 0,
    maintenance_efficiency_pct_y1: float = 0,
    maintenance_efficiency_pct_long_run: float = 0,
    retire_incumbent_license: bool = True,
) -> Dict[str, Any]:
    """EAM (Enterprise Asset Management) pillar. Two sub-levers:

      1. Maintenance efficiency: percent reduction on annual maintenance
         spend from preventive scheduling, parts-inventory optimization,
         and downtime reduction. Default Y1 3-5%, long-run 5-10%.
      2. License retirement: incumbent EAM license cost (e.g., RTA Fleet
         360, Maximus) retired when Spare's EAM module replaces it. Folds
         into the platform-consolidation argument alongside the DR
         platform retirement.

    Skipped (applicable=False) if annual_maintenance_spend is 0 or if
    the agency hasn't indicated they want EAM in scope.
    """
    if not annual_maintenance_spend:
        return {
            "year1": 0,
            "long_run": 0,
            "applicable": False,
            "breakdown": {"reason": (
                "EAM requires operational.eam.annual_maintenance_spend "
                "to enable. Anchor from NTD vehicle maintenance + an "
                "estimate for FR maintenance when both modes are in scope."
            )},
        }

    eff_y1 = annual_maintenance_spend * (maintenance_efficiency_pct_y1 or 0)
    eff_lr = annual_maintenance_spend * (maintenance_efficiency_pct_long_run or 0)

    license_y1 = float(incumbent_license_cost or 0) if retire_incumbent_license else 0
    license_lr = license_y1                                # retired = full-year savings

    year1    = eff_y1 * RAMP_EAM + license_y1
    long_run = eff_lr + license_lr

    return {
        "year1":      year1,
        "long_run":   long_run,
        "applicable": True,
        "breakdown": {
            "annual_maintenance_spend":          annual_maintenance_spend,
            "fleet_size":                        fleet_size,
            "incumbent_license_cost":            incumbent_license_cost,
            "retire_incumbent_license":          retire_incumbent_license,
            "maintenance_efficiency_pct_y1":     maintenance_efficiency_pct_y1,
            "maintenance_efficiency_pct_long_run": maintenance_efficiency_pct_long_run,
            "efficiency_y1_savings_full":        eff_y1,
            "efficiency_y1_savings_ramped":      eff_y1 * RAMP_EAM,
            "efficiency_long_run_savings":       eff_lr,
            "license_y1_savings":                license_y1,
            "license_long_run_savings":          license_lr,
            "note": (
                "Year-1 = (annual_maintenance_spend x efficiency_pct_y1 x "
                f"{RAMP_EAM}) + license_retirement. Long-run replaces the "
                "Y1 ramp with the long-run efficiency percent."
            ),
        },
    }


# -- Extras (SE-supplied savings outside the lever model) --------------------

def _compute_extras(extras: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Roll up the SE-captured extras block from agency-intake's
    list_extras_prompts. Each entry flows in as a flat year1 + long_run
    contribution (no ramp, no escalation — these are already deal-specific
    line items the SE confirmed with the agency).

    Recognized keys:
      software_retiring          list of {name, annual_cost}
      on_prem_server_annual_cost number (one-line entry)
      dispatch_headcount_reduction {fte_count, loaded_cost_per_fte}
      other_savings              list of {label, year1, long_run}
    """
    extras = extras or {}
    line_items: List[Dict[str, Any]] = []
    year1_total    = 0.0
    long_run_total = 0.0

    # software_retiring -> sum annual_costs (full-year both Y1 and LR; license
    # retirement is binary, not a ramp).
    for sw in (extras.get("software_retiring") or []):
        cost = float(sw.get("annual_cost") or 0)
        if cost <= 0:
            continue
        line_items.append({
            "label":    f"Retire {sw.get('name') or 'incumbent software'}",
            "category": "software_retiring",
            "year1":    cost,
            "long_run": cost,
        })
        year1_total    += cost
        long_run_total += cost

    # on_prem_server_annual_cost -> single line
    onprem = float(extras.get("on_prem_server_annual_cost") or 0)
    if onprem > 0:
        line_items.append({
            "label":    "Retire on-premises servers",
            "category": "infrastructure",
            "year1":    onprem,
            "long_run": onprem,
        })
        year1_total    += onprem
        long_run_total += onprem

    # dispatch_headcount_reduction -> fte_count x loaded_cost_per_fte. We
    # apply a 50% Y1 ramp here so the line item reflects the transition
    # period; long-run shows full savings.
    dhc = extras.get("dispatch_headcount_reduction") or {}
    fte = float(dhc.get("fte_count") or 0)
    loaded_cost = float(dhc.get("loaded_cost_per_fte") or 95000)
    if fte > 0:
        full = fte * loaded_cost
        line_items.append({
            "label":     (f"Dispatch headcount reduction "
                          f"({fte:g} FTE x ${loaded_cost:,.0f})"),
            "category":  "headcount",
            "year1":     full * 0.5,
            "long_run":  full,
        })
        year1_total    += full * 0.5
        long_run_total += full

    # other_savings -> list of {label, year1, long_run}
    for o in (extras.get("other_savings") or []):
        y1 = float(o.get("year1") or 0)
        lr = float(o.get("long_run") or 0)
        if y1 == 0 and lr == 0:
            continue
        line_items.append({
            "label":    o.get("label") or "Other savings",
            "category": "other",
            "year1":    y1,
            "long_run": lr,
        })
        year1_total    += y1
        long_run_total += lr

    return {
        "year1":      year1_total,
        "long_run":   long_run_total,
        "applicable": bool(line_items),
        "breakdown":  {
            "line_items": line_items,
            "note": (
                "Extras flow in as SE-confirmed line items (no ramp on "
                "software/infrastructure retirements; 50% Y1 ramp on "
                "headcount reductions; verbatim on other_savings)."
            ),
        },
    }
