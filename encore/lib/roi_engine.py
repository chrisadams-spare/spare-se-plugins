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

    # v1.1.2: per-lever enabled toggle. When `levers.<name>.enabled` is
    # False (or `levers.<name>` is explicitly False), the lever is
    # skipped entirely -- contribution = $0, applicable = False -- and
    # downstream consumers (the Section 7 table, the lever-table prose)
    # treat the lever as not in scope. Defaults to True (lever enabled)
    # so v1.0/v1.1 profiles keep their existing behavior.
    def _lever_enabled(name: str) -> bool:
        v = levers.get(name)
        if v is False:
            return False
        if isinstance(v, dict) and v.get("enabled") is False:
            return False
        return True

    def _disabled_lever_result(reason_lever: str) -> Dict[str, Any]:
        return {
            "year1": 0,
            "long_run": 0,
            "applicable": False,
            "breakdown": {"reason": f"{reason_lever} disabled via lever_overrides.{reason_lever}.enabled=false"},
        }

    # Pass the agency's actual current BPVH so the engine projects from THAT,
    # not from a generic 2.0 baseline. Critical for SE credibility -- a CDTA-
    # style agency at 1.57 BPVH should project to ~1.73 at the midpoint, not 2.20.
    current_bpvh = (annual_ridership / annual_vehicle_hours) if annual_vehicle_hours else 0
    if _lever_enabled("optimization"):
        opt = _compute_optimization(
            current_vehicle_hours=annual_vehicle_hours,
            cost_per_vehicle_hour=cost_per_vehicle_hour,
            improvement_percent=levers["optimization"]["improvement_percent"],
            current_bpvh=current_bpvh,
        )
    else:
        opt = _disabled_lever_result("optimization")

    # self_serve operates on annual_call_volume; if not provided, treat as 0
    # (all self-serve and ai_voice savings will be 0). v1.1.2: also honors
    # the per-lever enabled toggle.
    if annual_call_volume and _lever_enabled("self_serve"):
        ss = _compute_self_serve(
            annual_call_volume=annual_call_volume,
            cost_per_call=cost_per_call,
            **{k: v for k, v in levers["self_serve"].items() if k != "enabled"},
        )
    elif not annual_call_volume:
        ss = _no_call_volume_lever()
    else:
        ss = _disabled_lever_result("self_serve")

    if annual_call_volume and _lever_enabled("ai_voice"):
        ai = _compute_ai_voice(
            remaining_call_volume_year1=(ss.get("breakdown", {}).get("year1", {}).get("remaining_calls")
                                         or annual_call_volume),
            remaining_call_volume_long_run=(ss.get("breakdown", {}).get("long_run", {}).get("remaining_calls")
                                            or annual_call_volume),
            cost_per_call=cost_per_call,
            **{k: v for k, v in levers["ai_voice"].items() if k != "enabled"},
        )
    elif not annual_call_volume:
        ai = _no_call_volume_lever()
    else:
        ai = _disabled_lever_result("ai_voice")

    if _lever_enabled("open_fleet"):
        of = _compute_open_fleet(
            improved_vehicle_hours=(opt.get("breakdown") or {}).get(
                "improved_vehicle_hours", annual_vehicle_hours),
            cost_per_vehicle_hour=cost_per_vehicle_hour,
            annual_ridership=annual_ridership,
            **{k: v for k, v in levers["open_fleet"].items() if k != "enabled"},
        )
    else:
        of = _disabled_lever_result("open_fleet")

    if _lever_enabled("commingling"):
        cm = _compute_commingling(
            service_types=service_types,
            microtransit=microtransit,
            paratransit_cost_per_vh=cost_per_vehicle_hour,
        )
    else:
        cm = _disabled_lever_result("commingling")

    # v1.1.1 pillars: Fixed Route, EAM, Extras. Each contributes $0 when its
    # input block is absent so DR-only profiles render identically.
    fr_in  = fixed_route or {}
    eam_in = eam or {}
    fr_l   = fr_levers  or {}
    eam_l  = eam_levers or {}
    fr_result = _compute_fixed_route(
        annual_revenue_hours=float(fr_in.get("annual_revenue_hours")
                                   or fr_in.get("annual_vrh") or 0),
        cost_per_revenue_hour=float(fr_in.get("cost_per_revenue_hour")
                                    or fr_in.get("cost_per_vrh") or 0),
        route_deviations_per_month=float(fr_in.get("route_deviations_per_month") or 0),
        loaded_dispatcher_rate=float(fr_in.get("loaded_dispatcher_rate") or 95000),
        fte_equiv_recovered=float(fr_l.get("fte_equiv_recovered") or 0),
        deviation_minutes_saved_each=float(
            fr_l.get("deviation_minutes_saved_each") or 7.5),
        deviation_automation_pct=float(fr_l.get("deviation_automation_pct") or 0),
        call_center_is_systemwide=bool(fr_in.get("call_center_is_systemwide", True)),
    )
    eam_result = _compute_eam(
        annual_maintenance_spend=float(eam_in.get("annual_maintenance_spend") or 0),
        fleet_size=int(eam_in.get("fleet_size") or 0),
        incumbent_license_cost=float(eam_in.get("incumbent_license_cost") or 0),
        retire_incumbent_license=bool(eam_in.get("retire_incumbent_license", True)),
        efficiency_pct_y1=float(eam_l.get("efficiency_pct_y1") or 0),
        efficiency_pct_long_run=float(eam_l.get("efficiency_pct_long_run") or 0),
    )
    extras_result = _compute_extras(extras)

    # v1.2.0 Scout + Eligibility levers. Both honor the per-lever enabled
    # toggle. Inputs come from levers.scout.* / levers.eligibility.* in
    # the profile (or scenarios kwargs); when absent, applicable=False.
    _scout_in = (levers.get("scout") if isinstance(levers.get("scout"), dict) else {}) or {}
    if _lever_enabled("scout") and _scout_in.get("reporting_hours_per_week"):
        scout_result = _compute_scout(
            reporting_hours_per_week=float(_scout_in.get("reporting_hours_per_week") or 0),
            productive_fte_hours=float(_scout_in.get("productive_fte_hours") or DEFAULT_PRODUCTIVE_FTE_HOURS),
            loaded_cost_per_fte=float(_scout_in.get("loaded_cost_per_fte") or DEFAULT_FTE_LOADED_COST),
            replaces_unstaffed_analyst=bool(_scout_in.get("replaces_unstaffed_analyst", False)),
        )
    else:
        scout_result = _compute_scout(reporting_hours_per_week=0)

    _elig_in = (levers.get("eligibility") if isinstance(levers.get("eligibility"), dict) else {}) or {}
    if _lever_enabled("eligibility") and _elig_in.get("determinations_per_year"):
        eligibility_result = _compute_eligibility(
            determinations_per_year=int(_elig_in.get("determinations_per_year") or 0),
            minutes_per_determination=float(_elig_in.get("minutes_per_determination") or 12.0),
            productive_fte_hours=float(_elig_in.get("productive_fte_hours") or DEFAULT_PRODUCTIVE_FTE_HOURS),
            loaded_cost_per_fte=float(_elig_in.get("loaded_cost_per_fte") or DEFAULT_FTE_LOADED_COST),
        )
    else:
        eligibility_result = _compute_eligibility(determinations_per_year=0)

    total_year1 = (opt["year1"] + ss["year1"] + ai["year1"] + cm["year1"] + of["year1"]
                   + fr_result["year1"] + eam_result["year1"] + extras_result["year1"]
                   + scout_result["year1"] + eligibility_result["year1"])
    total_long_run = (
        opt["long_run"] + ss["long_run"] + ai["long_run"] + cm["long_run"] + of["long_run"]
        + fr_result["long_run"] + eam_result["long_run"] + extras_result["long_run"]
        + scout_result["long_run"] + eligibility_result["long_run"]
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
            "scout":       scout_result,
            "eligibility": eligibility_result,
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


# ===========================================================================
# v1.2.0: Scout (analytics) + Eligibility levers, plus growth-runway helper
# ===========================================================================
#
# Both levers fit the "operational-value" framing the WTA engagement asked
# for: capacity returned to operations expressed as FTE-equivalents, not
# dollar savings. Each computes a `fte_equivalent` field in addition to
# the standard {year1, long_run, applicable, breakdown} shape, so the
# value_mode=operational renderer can lead with FTE-equiv and demote the
# dollar conversion to "notional value (opportunity cost)."

DEFAULT_PRODUCTIVE_FTE_HOURS = 1750     # net of holidays, training, leave
DEFAULT_FTE_LOADED_COST      = 95000    # for the dollar back-conversion


def _compute_scout(
    *,
    reporting_hours_per_week: float = 0,
    productive_fte_hours: float = DEFAULT_PRODUCTIVE_FTE_HOURS,
    loaded_cost_per_fte: float = DEFAULT_FTE_LOADED_COST,
    replaces_unstaffed_analyst: bool = False,
) -> Dict[str, Any]:
    """Scout (analytics / reporting) lever (v1.2.0). Computes the
    analyst-FTE-equivalent freed when Spare automates the agency's
    routine reporting work (NTD reconciliation, triannual prep,
    determination counts, SSRS upkeep).

    Framed as the data-analyst FTE the agency typically doesn't staff:
    the work is being done today by whoever has bandwidth, often at the
    cost of work they would otherwise do. When
    replaces_unstaffed_analyst=True, the value is the unstaffed-role's
    cost of NOT doing the work, not a headcount reduction.

    Returns a 50% Y1 ramp + full LR, matching the headcount-reduction
    pattern in _compute_extras.
    """
    if not reporting_hours_per_week:
        return {
            "year1": 0, "long_run": 0, "applicable": False,
            "fte_equivalent": 0,
            "breakdown": {"reason": (
                "Scout requires reporting_hours_per_week. Set levers."
                "scout.reporting_hours_per_week to enable."
            )},
        }
    annual_hours = float(reporting_hours_per_week) * 52.0
    fte_equiv = annual_hours / float(productive_fte_hours or DEFAULT_PRODUCTIVE_FTE_HOURS)
    full_dollar_value = fte_equiv * float(loaded_cost_per_fte or DEFAULT_FTE_LOADED_COST)
    return {
        "year1":           full_dollar_value * 0.5,
        "long_run":        full_dollar_value,
        "applicable":      True,
        "fte_equivalent":  fte_equiv,
        "breakdown": {
            "reporting_hours_per_week": reporting_hours_per_week,
            "annual_hours":             annual_hours,
            "productive_fte_hours":     productive_fte_hours,
            "fte_equivalent":           fte_equiv,
            "loaded_cost_per_fte":      loaded_cost_per_fte,
            "replaces_unstaffed_analyst": replaces_unstaffed_analyst,
            "note": (
                "FTE-equiv = (reporting_hours_per_week * 52) / "
                "productive_fte_hours. Dollar value = FTE-equiv * "
                "loaded_cost_per_fte. Y1 = 50% ramp; LR = full. "
                "Framing: capacity returned to operations, not a "
                "headcount reduction. When replaces_unstaffed_analyst "
                "is true, the value is the unstaffed-role's cost of "
                "not doing the work."
            ),
        },
    }


def _compute_eligibility(
    *,
    determinations_per_year: int = 0,
    minutes_per_determination: float = 12.0,
    productive_fte_hours: float = DEFAULT_PRODUCTIVE_FTE_HOURS,
    loaded_cost_per_fte: float = DEFAULT_FTE_LOADED_COST,
) -> Dict[str, Any]:
    """Eligibility lever (v1.2.0). Admin FTE freed when Spare's Engage
    module digitizes the eligibility-determination workflow. Computed
    from `determinations_per_year * minutes_per_determination`,
    converted to FTE-equivalent at the agency's productive_fte_hours.

    Default minutes_per_determination = 12 (industry estimate). When
    the agency hasn't measured this, the field's source_kind should be
    'assumption', not 'agency_provided' -- the sourcing lint flags it.
    """
    if not determinations_per_year:
        return {
            "year1": 0, "long_run": 0, "applicable": False,
            "fte_equivalent": 0,
            "breakdown": {"reason": (
                "Eligibility requires determinations_per_year. Set "
                "levers.eligibility.determinations_per_year to enable."
            )},
        }
    annual_minutes = float(determinations_per_year) * float(minutes_per_determination)
    annual_hours = annual_minutes / 60.0
    fte_equiv = annual_hours / float(productive_fte_hours or DEFAULT_PRODUCTIVE_FTE_HOURS)
    full_dollar_value = fte_equiv * float(loaded_cost_per_fte or DEFAULT_FTE_LOADED_COST)
    return {
        "year1":           full_dollar_value * 0.6,        # 60% Y1 ramp (faster than scout)
        "long_run":        full_dollar_value,
        "applicable":      True,
        "fte_equivalent":  fte_equiv,
        "breakdown": {
            "determinations_per_year":  determinations_per_year,
            "minutes_per_determination": minutes_per_determination,
            "annual_minutes":            annual_minutes,
            "annual_hours":              annual_hours,
            "productive_fte_hours":      productive_fte_hours,
            "fte_equivalent":            fte_equiv,
            "loaded_cost_per_fte":       loaded_cost_per_fte,
            "note": (
                "FTE-equiv = (determinations_per_year * minutes_each) "
                "/ 60 / productive_fte_hours. minutes_each defaults "
                "to 12 minutes (an estimate, NOT a measured baseline) "
                "until the agency provides a measured value."
            ),
        },
    }


def compute_growth_runway(
    *,
    headroom_pct: float,
    growth_rate_pct: float,
) -> float:
    """v1.2.0 growth-accommodation runway.

    runway_years = ln(1 + headroom%) / ln(1 + growth%)

    Reframes a +9% capacity gain at a +3% annual demand growth rate as
    'roughly 3 years of demand absorbed on today's fleet.' This is the
    operational-value framing the WTA engagement asked for: leadership
    can plan headcount and capital around runway, not dollar 'savings.'

    headroom_pct and growth_rate_pct are expressed as percentages
    (e.g. 9.0 for +9%, 3.0 for +3%); returns years as a float.
    Both inputs are clamped to nonnegative; returns 0 when growth is 0.
    """
    import math
    headroom = max(0.0, float(headroom_pct or 0)) / 100.0
    growth   = max(0.0, float(growth_rate_pct or 0)) / 100.0
    if growth <= 0:
        return 0.0
    return math.log(1.0 + headroom) / math.log(1.0 + growth)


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

# Default FTE-equivalents recovered by Spare's FR dispatch/supervisor
# automation, per scenario. These are framed as CAPACITY RETURNED to
# operations, NOT headcount reduction -- agencies are short-staffed and a
# layoff framing is wrong and politically toxic.
FR_FTE_EQUIV_RECOVERED = {
    "conservative": 0.5,
    "midpoint":     0.75,
    "optimistic":   1.0,
}

# Default per-deviation minutes saved when route-deviation handling is
# automated (auto-pushed detours, driver-tablet maps, real-time recovery).
FR_DEFAULT_MINUTES_PER_DEVIATION = 7.5

# Default per-scenario route-deviation automation rate. The fraction of
# the monthly deviation volume the platform automates end-to-end without
# dispatcher intervention.
FR_DEVIATION_AUTOMATION_PCT = {
    "conservative": 0.50,
    "midpoint":     0.70,
    "optimistic":   0.85,
}


def _compute_fixed_route(
    *,
    annual_revenue_hours: float = 0,
    cost_per_revenue_hour: float = 0,
    route_deviations_per_month: float = 0,
    loaded_dispatcher_rate: float = 95000,
    fte_equiv_recovered: float = 0,
    deviation_minutes_saved_each: float = FR_DEFAULT_MINUTES_PER_DEVIATION,
    deviation_automation_pct: float = 0,
    call_center_is_systemwide: bool = True,
) -> Dict[str, Any]:
    """Fixed Route pillar (v1.1.1). Two sub-levers, both framed as
    capacity returned to operations (NOT headcount reduction):

      1. Supervisor + dispatch capacity recovery.
         FTE-equivalent freed by automating live vehicle/driver swaps,
         auto-pushed detours, driver-tablet maps. Defaults 0.5 / 0.75 /
         1.0 FTE-equiv at Conservative / Midpoint / Optimistic, valued at
         the loaded dispatcher rate. SE-confirmable at intake.

      2. Route-deviation automation.
         deviations_per_month * 12 * minutes_saved_each * automation_pct
         * (loaded_dispatcher_rate / annual_dispatcher_minutes).

    AI Voice deflection is NOT modeled here. When call_center_is_systemwide
    is True, the DR ai_voice lever already runs on the combined call volume
    in operational.annual_call_volume -- double-counting would inflate the
    figure. When the call center is DR-only, FR call deflection isn't
    available today either way.
    """
    if not annual_revenue_hours:
        return {
            "year1": 0,
            "long_run": 0,
            "applicable": False,
            "breakdown": {"reason": (
                "Fixed Route requires fixed_route.annual_revenue_hours. "
                "Set the field (or set modules.fixed_route=false to skip)."
            )},
        }

    # Lever 1: capacity returned, valued at the loaded dispatcher rate.
    capacity_value_long_run = float(fte_equiv_recovered or 0) * float(loaded_dispatcher_rate)
    # Y1 ramps at 0.8: hiring/onboarding new responsibilities, deploying tooling.
    capacity_value_year1 = capacity_value_long_run * 0.8

    # Lever 2: route-deviation automation.
    # Convert dispatcher hourly value from annual loaded rate (assume 2080 hrs/yr).
    dispatcher_per_minute = (float(loaded_dispatcher_rate) / 2080.0) / 60.0
    annual_deviations = float(route_deviations_per_month or 0) * 12.0
    deviation_minutes_recovered = (annual_deviations
                                   * float(deviation_minutes_saved_each)
                                   * float(deviation_automation_pct or 0))
    deviation_value_long_run = deviation_minutes_recovered * dispatcher_per_minute
    deviation_value_year1    = deviation_value_long_run * 0.8

    year1    = capacity_value_year1    + deviation_value_year1
    long_run = capacity_value_long_run + deviation_value_long_run

    return {
        "year1":      year1,
        "long_run":   long_run,
        "applicable": True,
        "breakdown": {
            "annual_revenue_hours":         annual_revenue_hours,
            "cost_per_revenue_hour":        cost_per_revenue_hour,
            "annual_opex":                  annual_revenue_hours * (cost_per_revenue_hour or 0),
            "loaded_dispatcher_rate":       loaded_dispatcher_rate,
            "fte_equiv_recovered":          fte_equiv_recovered,
            "capacity_value_year1":         capacity_value_year1,
            "capacity_value_long_run":      capacity_value_long_run,
            "route_deviations_per_month":   route_deviations_per_month,
            "deviation_minutes_saved_each": deviation_minutes_saved_each,
            "deviation_automation_pct":     deviation_automation_pct,
            "deviation_minutes_recovered":  deviation_minutes_recovered,
            "deviation_value_year1":        deviation_value_year1,
            "deviation_value_long_run":     deviation_value_long_run,
            "call_center_is_systemwide":    call_center_is_systemwide,
            "note": (
                "Capacity recovered (FTE-equiv x loaded_dispatcher_rate) + "
                "route-deviation automation. Framed as capacity returned to "
                "operations, NOT headcount reduction -- the agency keeps the "
                "people, the platform does the routine dispatch work. "
                "AI Voice deflection is computed once on combined system-wide "
                "call volume in the DR ai_voice lever when "
                "call_center_is_systemwide is True; not double-counted here."
            ),
        },
    }


# -- EAM (Fleet Maintenance) -------------------------------------------------

def _compute_eam(
    *,
    annual_maintenance_spend: float = 0,
    fleet_size: int = 0,
    incumbent_license_cost: float = 0,
    efficiency_pct_y1: float = 0,
    efficiency_pct_long_run: float = 0,
    retire_incumbent_license: bool = True,
) -> Dict[str, Any]:
    """EAM (fleet maintenance) pillar (v1.1.1). Two sub-levers:

      1. Maintenance efficiency: annual_maintenance_spend x efficiency_pct.
         Value comes from uptime / PM-compliance / reactive-repair
         reduction -- NOT labor. The maintenance team is often tiny and
         a labor-savings framing is wrong.
      2. License retirement: incumbent EAM license cost (RTA Fleet 360,
         Maximus, etc.) retired when Spare's EAM module replaces it.
         Folds into the platform-consolidation narrative.

    The efficiency_pct values come from the profile's eam.efficiency_pct
    field (scalar or per-scenario dict). When absent, the field's
    fallback_default (4% / 7% / 10%) is used. The CALLER is responsible
    for picking the right per-scenario percentages and passing them in.
    """
    if not annual_maintenance_spend:
        return {
            "year1": 0,
            "long_run": 0,
            "applicable": False,
            "breakdown": {"reason": (
                "EAM requires eam.annual_maintenance_spend to enable. "
                "Anchor from NTD vehicle maintenance + an estimate for "
                "FR maintenance when both modes are in scope. Or set "
                "modules.eam=false to skip the pillar."
            )},
        }

    eff_y1 = annual_maintenance_spend * (efficiency_pct_y1 or 0)
    eff_lr = annual_maintenance_spend * (efficiency_pct_long_run or 0)

    license_y1 = float(incumbent_license_cost or 0) if retire_incumbent_license else 0
    license_lr = license_y1

    year1    = eff_y1 * RAMP_EAM + license_y1
    long_run = eff_lr + license_lr

    return {
        "year1":      year1,
        "long_run":   long_run,
        "applicable": True,
        "breakdown": {
            "annual_maintenance_spend":  annual_maintenance_spend,
            "fleet_size":                fleet_size,
            "incumbent_license_cost":    incumbent_license_cost,
            "retire_incumbent_license":  retire_incumbent_license,
            "efficiency_pct_y1":         efficiency_pct_y1,
            "efficiency_pct_long_run":   efficiency_pct_long_run,
            "efficiency_y1_savings_full":   eff_y1,
            "efficiency_y1_savings_ramped": eff_y1 * RAMP_EAM,
            "efficiency_long_run_savings":  eff_lr,
            "license_y1_savings":           license_y1,
            "license_long_run_savings":     license_lr,
            "note": (
                f"Year-1 = (annual_maintenance_spend x efficiency_pct x "
                f"{RAMP_EAM} ramp) + license_retirement. Long-run drops "
                "the ramp. Value is uptime / PM-compliance / reactive-"
                "repair reduction, NOT labor reduction."
            ),
        },
    }


# -- Extras (SE-supplied savings outside the lever model) --------------------

# v1.1.4: default Y1 ramp for software-retirement entries. License
# retirements typically land at contract anniversary, which the SE
# either knows or can plan around -- the savings show up as soon as the
# incumbent contract is cancelled, not gradually. Default is now 1.0
# (no ramp). Override per-entry via {ramp_y1_pct: ...} on a
# software_retiring entry, or globally via
# extras.software_retiring_default_ramp_y1_pct.
DEFAULT_SOFTWARE_RETIRING_RAMP_Y1 = 1.0


def _compute_extras(extras: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Roll up the SE-captured extras block. v1.1.3 splits the rollup
    into two sub-buckets so downstream renderers can put them on
    separate Section 7 lines:

      platform_consolidation_*  from extras.software_retiring entries,
                                ramped (default 0.80 Y1). Kept distinct
                                from the EAM incumbent-license retirement
                                so the two are never double-counted.
      other_extras_*            on_prem_server_annual_cost,
                                dispatch_headcount_reduction (50% Y1 ramp),
                                other_savings.

    Recognized keys:
      software_retiring                       list of {name, annual_cost, ramp_y1_pct?}
      software_retiring_default_ramp_y1_pct   override default ramp (0..1)
      on_prem_server_annual_cost              number
      dispatch_headcount_reduction            {fte_count, loaded_cost_per_fte}
      other_savings                           list of {label, year1, long_run}
    """
    extras = extras or {}
    line_items: List[Dict[str, Any]] = []
    year1_total    = 0.0
    long_run_total = 0.0

    # --- Platform Consolidation bucket (software_retiring) ---
    platform_y1 = 0.0
    platform_lr = 0.0
    default_ramp_y1 = float(
        extras.get("software_retiring_default_ramp_y1_pct")
        or DEFAULT_SOFTWARE_RETIRING_RAMP_Y1
    )
    for sw in (extras.get("software_retiring") or []):
        # v1.1.4: accept both key shapes. The intake schema documented
        # in list_extras_prompts uses {label, amount}; older code paths
        # used {name, annual_cost}. Both work.
        cost = float(sw.get("annual_cost")
                     if sw.get("annual_cost") is not None
                     else sw.get("amount") or 0)
        if cost <= 0:
            continue
        ramp_y1 = float(sw.get("ramp_y1_pct")
                        if sw.get("ramp_y1_pct") is not None
                        else default_ramp_y1)
        y1 = cost * ramp_y1
        lr = cost
        # Use the SE-supplied label verbatim if present; otherwise
        # synthesize from name.
        se_label = sw.get("label") or sw.get("name") or "incumbent software"
        line_items.append({
            "label":       (se_label if sw.get("label")
                            else f"Retire {se_label}"),
            "raw_label":   se_label,
            "annual_cost": cost,
            "category":    "platform_consolidation",
            "ramp_y1_pct": ramp_y1,
            "year1":       y1,
            "long_run":    lr,
        })
        platform_y1 += y1
        platform_lr += lr
        year1_total += y1
        long_run_total += lr

    # --- Other-extras bucket ---
    other_y1 = 0.0
    other_lr = 0.0

    # on_prem_server_annual_cost -> single line
    onprem = float(extras.get("on_prem_server_annual_cost") or 0)
    if onprem > 0:
        line_items.append({
            "label":    "Retire on-premises servers",
            "category": "infrastructure",
            "year1":    onprem,
            "long_run": onprem,
        })
        other_y1 += onprem
        other_lr += onprem
        year1_total += onprem
        long_run_total += onprem

    # dispatch_headcount_reduction -> fte_count x loaded_cost_per_fte
    # (50% Y1 ramp, full LR)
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
        other_y1 += full * 0.5
        other_lr += full
        year1_total += full * 0.5
        long_run_total += full

    # other_savings -> verbatim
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
        other_y1 += y1
        other_lr += lr
        year1_total += y1
        long_run_total += lr

    return {
        "year1":      year1_total,
        "long_run":   long_run_total,
        "applicable": bool(line_items),
        "breakdown":  {
            "line_items":             line_items,
            "platform_consolidation": {"year1": platform_y1, "long_run": platform_lr},
            "other_extras":           {"year1": other_y1,    "long_run": other_lr},
            "note": (
                f"Platform Consolidation = sum of software_retiring entries, "
                f"each ramped at default {DEFAULT_SOFTWARE_RETIRING_RAMP_Y1} Y1 "
                "(overridable per entry). Other extras: on-prem servers "
                "verbatim, dispatch headcount at 50% Y1 ramp, other_savings "
                "verbatim. Platform Consolidation is rendered separately from "
                "the EAM pillar's incumbent-license retirement so the two "
                "never double-count."
            ),
        },
    }
