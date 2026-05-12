"""Structured 'anything else to include?' prompts.

After the artifact's main fields are confirmed, the SE is offered a
structured list of common deal-specific adders. Each adder has a typed
value, a ramp shape, and a documented effect on the ROI calculation.

These contributions show up in Section 9 of the PDF as a separate
"Additional Savings Identified" sub-table -- they don't co-mingle with
the five core levers.
"""
from __future__ import annotations

from dataclasses import dataclass, field as _field
from typing import Any, Dict, List, Optional


@dataclass
class ExtraPrompt:
    """One adder the SE can include."""
    key: str
    label: str
    description: str
    type: str                  # "money" | "money_list" | "count" | "money_with_ramp"
    default_ramp_y1_pct: float = 1.0   # 1.0 = full Y1; 0.5 = 50% in Y1
    examples: List[str] = _field(default_factory=list)


EXTRAS: List[ExtraPrompt] = [
    ExtraPrompt(
        key="on_prem_server_annual_cost",
        label="On-prem server hosting (annual)",
        description=(
            "Annual cost of running the incumbent paratransit platform on-prem -- server "
            "hardware refresh amortization, datacenter, internal IT labor. Spare's cloud "
            "deployment retires this line."
        ),
        type="money",
        examples=["$45,000/yr", "$80,000/yr"],
    ),
    ExtraPrompt(
        key="software_retiring",
        label="Software licenses being retired",
        description=(
            "Annual license + maintenance for any software the agency will retire alongside "
            "the incumbent paratransit stack (e.g., separate microtransit platform, IVR "
            "system, no-show texting service, manifest export tooling)."
        ),
        type="money_list",
        examples=[
            "Moovit microtransit platform: $60K/yr",
            "Legacy IVR: $25K/yr",
        ],
    ),
    ExtraPrompt(
        key="dispatch_headcount_reduction",
        label="Dispatch FTE consolidation",
        description=(
            "Number of dispatch FTEs the agency expects to reallocate after the Spare deployment. "
            "Loaded cost per FTE configurable (default $80K)."
        ),
        type="count",
        examples=["0.5 FTE", "1 FTE", "2 FTE"],
    ),
    ExtraPrompt(
        key="fleet_electrification_incentives",
        label="Fleet electrification one-time incentives",
        description=(
            "One-time Year-1 federal/state/utility incentives the agency is positioned to "
            "capture when transitioning the paratransit fleet during Spare deployment."
        ),
        type="money_with_ramp",
        examples=["$120K Year-1 only"],
    ),
    ExtraPrompt(
        key="other_savings",
        label="Other identified savings",
        description=(
            "Free-form bucket for agency-specific savings the SE has identified during "
            "discovery (e.g., reduced overtime, reduced subcontractor escalator clauses)."
        ),
        type="money_list",
        examples=[
            "Reduced contractor overtime in peak hours: $40K/yr",
        ],
    ),
]


def list_extras() -> List[Dict[str, Any]]:
    return [{
        "key": e.key,
        "label": e.label,
        "description": e.description,
        "type": e.type,
        "default_ramp_y1_pct": e.default_ramp_y1_pct,
        "examples": e.examples,
    } for e in EXTRAS]


# ---------------------------------------------------------------------------
# Compute the Year-1 / long-run impact of all entered extras
# ---------------------------------------------------------------------------


_DEFAULT_LOADED_COST_PER_FTE = 80000


def compute_extras_totals(extras_block: Dict[str, Any]) -> Dict[str, Any]:
    """Take a profile['extras'] dict and return {'year1': float, 'long_run': float, 'lines': [...]}

    Lines are the per-adder breakdown for rendering in the PDF's
    Additional Savings Identified table.
    """
    lines: List[Dict[str, Any]] = []

    on_prem = float(extras_block.get("on_prem_server_annual_cost") or 0)
    if on_prem:
        lines.append({
            "label": "On-prem server hosting retired",
            "year1": on_prem,
            "long_run": on_prem,
            "basis": "Annual on-prem hosting cost retired by Spare's cloud deployment.",
        })

    for entry in extras_block.get("software_retiring") or []:
        if not isinstance(entry, dict):
            continue
        annual = float(entry.get("annual_cost") or 0)
        name = entry.get("name") or "Software license retired"
        if annual:
            lines.append({
                "label": f"Retired: {name}",
                "year1": annual,
                "long_run": annual,
                "basis": f"Annual license + maintenance for {name}.",
            })

    fte_count = float(extras_block.get("dispatch_headcount_reduction") or 0)
    if fte_count:
        per_fte = float(extras_block.get("loaded_cost_per_fte") or _DEFAULT_LOADED_COST_PER_FTE)
        # Y1 50% ramp (gradual reallocation during deployment)
        lines.append({
            "label": f"Dispatch headcount consolidation ({fte_count} FTE)",
            "year1": fte_count * per_fte * 0.5,
            "long_run": fte_count * per_fte,
            "basis": (
                f"{fte_count} FTE x ${per_fte:,.0f}/yr loaded cost; Y1 ramps to 50%, "
                f"reaches full reallocation in Year 2."
            ),
        })

    one_time = float(extras_block.get("fleet_electrification_incentives") or 0)
    if one_time:
        lines.append({
            "label": "Fleet electrification incentives (Year-1 only)",
            "year1": one_time,
            "long_run": 0,
            "basis": "One-time Year-1 incentive capture during fleet transition.",
        })

    for entry in extras_block.get("other_savings") or []:
        if not isinstance(entry, dict):
            continue
        annual = float(entry.get("annual_amount") or 0)
        desc = entry.get("description") or "Other identified savings"
        ramp = float(entry.get("year1_ramp_pct") or 1.0)
        if annual:
            lines.append({
                "label": desc,
                "year1": annual * ramp,
                "long_run": annual,
                "basis": entry.get("basis") or desc,
            })

    return {
        "year1": sum(L["year1"] for L in lines),
        "long_run": sum(L["long_run"] for L in lines),
        "lines": lines,
    }
