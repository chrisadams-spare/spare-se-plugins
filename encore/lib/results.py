"""Format DS tool calculation results for chat presentation.

Confirmed response shape from `POST /api/v1/levers/calculate` (Simple Mode):

    {
        "levers": {
            "optimization":  {"year1": <usd>, "long_run": <usd>, "applicable": bool, "breakdown": {...}},
            "self_serve":    {"year1": <usd>, "long_run": <usd>, "applicable": bool, "breakdown": {...}},
            "ai_voice":      {"year1": <usd>, "long_run": <usd>, "applicable": bool, "breakdown": {...}},
            "commingling":   {"year1": <usd>, "long_run": <usd>, "applicable": bool, "breakdown": {...}},
            "open_fleet":    {"year1": <usd>, "long_run": <usd>, "applicable": bool, "breakdown": {...}}
        },
        "total": {"year1": <usd>, "long_run": <usd>}
    }

`applicable: false` levers contribute $0 — typically because the agency's
service mix doesn't include what the lever requires (e.g., commingling needs
both paratransit and microtransit).
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple


# Display names for each lever, in presentation order
LEVER_LABELS = [
    ("optimization", "Optimization / Dispatching"),
    ("self_serve",   "Self-Serve Tools (Rider App)"),
    ("ai_voice",     "AI Voice"),
    ("commingling",  "Commingling (multi-service)"),
    ("open_fleet",   "Open Fleet / TNC Utilization"),
]


def format_usd(amount: float) -> str:
    """Render dollars compactly: $1.7M, $325K, $4.58M, etc."""
    if amount >= 1_000_000:
        return f"${amount / 1_000_000:.2f}M"
    if amount >= 10_000:
        return f"${amount / 1_000:.0f}K"
    if amount >= 1_000:
        return f"${amount / 1_000:.1f}K"
    return f"${amount:,.0f}"


def lever_contributions(
    levers: Dict[str, Any],
    horizon: str = "year1",
    total: float = None,
) -> List[Tuple[str, str, float, float]]:
    """Return [(lever_id, label, dollars, share_of_total)] for an applicable
    lever set, sorted by contribution descending.
    """
    rows = []
    for lever_id, label in LEVER_LABELS:
        info = levers.get(lever_id)
        if not info or not info.get("applicable"):
            continue
        amt = float(info.get(horizon, 0))
        share = (amt / total) if (total and total > 0) else 0
        rows.append((lever_id, label, amt, share))
    rows.sort(key=lambda r: r[2], reverse=True)
    return rows


def format_calculation_summary(
    result: Dict[str, Any],
    *,
    agency_name: str = "(unnamed)",
    scenario: str = "midpoint",
) -> str:
    """Build a chat-ready markdown summary of a calculation result.

    Designed to be readable on a phone — under ~250 words. The full report
    is in the branded PDF; this is the "headline numbers in chat" layer.
    """
    levers = result.get("levers") or {}
    total = result.get("total") or {}
    y1_total = float(total.get("year1", 0))
    lr_total = float(total.get("long_run", 0))

    y1_rows = lever_contributions(levers, "year1", y1_total)
    lr_rows = lever_contributions(levers, "long_run", lr_total)

    # Inapplicable levers (e.g., commingling for paratransit-only agency)
    skipped = [
        (lid, label, (levers[lid].get("breakdown", {}) or {}).get("reason", ""))
        for lid, label in LEVER_LABELS
        if lid in levers and not levers[lid].get("applicable")
    ]

    out = []
    out.append(f"**{agency_name} ROI - {scenario.title()} Scenario**")
    out.append("")
    out.append(f"**Year 1:** {format_usd(y1_total)}")
    out.append(f"**Long-run:** {format_usd(lr_total)}")
    out.append("")
    out.append("**Year-1 contribution breakdown:**")
    for lever_id, label, amt, share in y1_rows:
        pct = f"{share * 100:.0f}%" if share else ""
        out.append(f"- {label}: {format_usd(amt)} ({pct})")
    if skipped:
        out.append("")
        out.append("**Not applicable for this agency:**")
        for lid, label, reason in skipped:
            note = f" - {reason}" if reason else ""
            out.append(f"- {label}{note}")
    out.append("")
    out.append("Want the branded PDF? Ask start-roi to render it.")
    out.append("Want to tune assumptions? Run `tune-assumptions`.")

    return "\n".join(out)


def extract_inputs_from_breakdown(result: Dict[str, Any]) -> Dict[str, Any]:
    """Pull the agency input values back out of the response breakdown.

    Useful for confirming what was actually calculated — the breakdown fields
    echo the inputs (annual_ridership, annual_vehicle_hours, etc.). Useful
    for "what did I just calculate?" verification.
    """
    inputs = {}
    levers = result.get("levers") or {}

    opt = (levers.get("optimization") or {}).get("breakdown") or {}
    if opt:
        inputs["current_vehicle_hours"] = opt.get("current_vehicle_hours")
        inputs["cost_per_vehicle_hour"] = opt.get("cost_per_vehicle_hour")

    ss = (levers.get("self_serve") or {}).get("breakdown") or {}
    if ss:
        inputs["annual_call_volume"] = ss.get("annual_call_volume")
        inputs["cost_per_call"] = ss.get("cost_per_call")

    of = (levers.get("open_fleet") or {}).get("breakdown") or {}
    if of:
        inputs["annual_ridership"] = of.get("annual_ridership")

    cm = (levers.get("commingling") or {}).get("breakdown") or {}
    if cm and "service_types" in cm:
        inputs["service_types"] = cm["service_types"]

    return inputs
