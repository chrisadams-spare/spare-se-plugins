"""Branded ROI PDF renderer for encore's `download-report` skill.

Renders through Spare's canonical report template at:

    encore/skills/se-analysis-report/assets/report-template/report_template.py

Originally authored by Chris Adams (chris.adams@spare.com); palette and
typography per Spare's brand guide
(`encore/skills/se-analysis-report/assets/brand-style/spare-brand-guide.md`).

The template is the single source of visual truth - this wrapper composes
its building blocks (`build_cover_page`, `section_heading`, `body_text`,
`build_data_table`, `build_callout_box`, `build_kpi_row`, etc.) against the
agency's YAML profile data. The wrapper does NOT define its own colors,
fonts, page templates, or table styles.

For high-stakes deliverables (formal RFP, board presentation, city council),
use the `se-analysis-report` skill directly - it gathers richer
agency-specific narrative and produces deeper Section 5 / Section 6 content
that requires sim data this wrapper doesn't have.
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Per-lever curated drivers shown in the breakdown table. Anything not
# listed here is filtered out (this is what was producing curly-brace dict
# dumps before). Each entry maps an engine key to a human-readable label
# and a value formatter type ('pct' / 'usd' / 'int' / 'float').
LEVER_DRIVERS = {
    "optimization": [
        ("current_productivity",     "Current Productivity (trips/VH)", "float"),
        ("improved_productivity",    "Improved Productivity (trips/VH)", "float"),
        ("improvement_percent",      "Productivity Improvement",         "pct"),
        ("vehicle_hours_saved",      "Vehicle Hours Saved / Year",       "int"),
        ("cost_per_vehicle_hour",    "Cost per Vehicle Hour",            "usd"),
    ],
    "self_serve": [
        ("annual_call_volume",       "Annual Call Volume",               "int"),
        ("impactable_call_percent",  "Impactable Calls",                 "pct"),
        ("call_reduction_rate",      "Self-Serve Reduction Rate",        "pct"),
        ("cost_per_call",            "Cost per Call",                    "usd"),
    ],
    "ai_voice": [
        ("ai_eligible_percent",      "AI-Eligible Calls",                "pct"),
        ("ai_forwarded_calls",       "AI-Forwarded Calls / Year",        "int"),
        ("human_cost_per_call",      "Human Cost per Call",              "usd"),
        ("ai_cost_per_call",         "AI Cost per Call",                 "usd"),
    ],
    "open_fleet": [
        ("fleet_reduction_percent",  "Fleet Reduction",                  "pct"),
        ("vh_saved",                 "Vehicle Hours Saved",              "int"),
        ("trips_to_tnc",             "Trips Routed to TNC",              "int"),
        ("tnc_cost_per_trip",        "TNC Cost per Trip",                "usd"),
    ],
    "commingling": [],
}


# -- Template loader ----------------------------------------------------------


def _load_template_module():
    here = Path(__file__).resolve().parent
    template_dir = here.parent / "skills" / "se-analysis-report" / "assets" / "report-template"
    template_file = template_dir / "report_template.py"
    if not template_file.exists():
        raise RuntimeError(
            f"Canonical Spare report template not found at {template_file}. "
            "Restore encore/skills/se-analysis-report/."
        )
    spec = importlib.util.spec_from_file_location(
        "_spare_report_template", str(template_file),
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_spare_report_template"] = mod
    spec.loader.exec_module(mod)
    return mod


# -- Public API ---------------------------------------------------------------


def render_report(
    *,
    result: Dict[str, Any],
    profile: Dict[str, Any],
    scenario: str = "midpoint",
    out_dir: Optional[Path] = None,
    filename: Optional[str] = None,
) -> Path:
    tmpl = _load_template_module()

    out_dir = Path(out_dir) if out_dir else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)

    agency = profile.get("agency") or {}
    operational = profile.get("operational") or {}
    strategic = profile.get("strategic") or {}
    metadata = profile.get("metadata") or {}
    levers = result.get("levers") or {}
    total = result.get("total") or {}

    agency_name = agency.get("name") or "Unnamed Agency"
    if not filename:
        slug = profile.get("_slug") or _safe_slug(agency_name)
        filename = f"{slug}-roi-{scenario}-{datetime.now():%Y%m%d}.pdf"
    out_path = out_dir / filename

    doc_date = datetime.now().strftime("%B %Y")
    doc, elements = tmpl.create_document(
        str(out_path),
        agency_name=agency_name,
        doc_title=f"ROI Analysis | {scenario.title()} Scenario",
        doc_date=doc_date,
    )

    from reportlab.platypus import PageBreak, Spacer

    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))

    # -- Cover (using Chris's canonical build_cover_page) ------------------
    elements.extend(tmpl.build_cover_page(
        agency_name=agency_name,
        title="ROI\nAnalysis",
        subtitle=_cover_subtitle(strategic, operational),
        date_str=doc_date,
        # No target_kpis (those expect TARGET/ACHIEVED comparison, which
        # only makes sense for sim-driven HART-style reports).
        stat_boxes=_cover_stat_boxes(operational, total, scenario),
        # No partnership_text - that's deal-specific per the HART original;
        # the standard download-report shouldn't fabricate one.
    ))
    elements.append(PageBreak())

    # -- Section 1: Executive Summary --------------------------------------
    elements.append(tmpl.section_heading("Executive Summary", section_num=1))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Spare's analysis projects <b>{_fmt_usd(y1)} in Year-1 savings</b> and "
        f"<b>{_fmt_usd(lr)} at long-run scale</b> for {agency_name} under the "
        f"{scenario.title()} scenario. The savings come from five operational "
        f"levers: AI-assisted optimization, self-serve rider tools, AI voice "
        f"intake, service commingling, and open-fleet / TNC overflow. Year-1 "
        f"figures account for adoption ramp; long-run figures reflect the "
        f"steady-state assumptions for each lever. Spare's calculation engine "
        f"matches the DS-tool reference implementation to the cent."
    ))
    elements.append(Spacer(1, 6))

    # Hero 5-card KPI row, mirroring HART V8's Executive Summary
    cost_per_trip = _safe_div(
        (operational.get("annual_vehicle_hours") or 0) * (operational.get("cost_per_vehicle_hour") or 0),
        operational.get("annual_ridership") or 0,
    )
    elements.append(tmpl.build_kpi_row([
        (_fmt_usd(y1),               "Year-1 Savings"),
        (_fmt_usd(lr),               "Long-Run"),
        (_fmt_int(operational.get("annual_ridership") or 0), "Annual Trips"),
        (_fmt_int(operational.get("annual_vehicle_hours") or 0), "Vehicle Hours"),
        (f"${cost_per_trip:.0f}" if cost_per_trip else "-", "Cost / Trip"),
    ]))
    elements.append(Spacer(1, 14))

    contribs = _sorted_contributions(levers)
    if contribs:
        elements.append(tmpl.section_heading("Top Year-1 Contributors", level=2))
        rows = [[label, _fmt_usd(y1v), _fmt_usd(lrv), _share_pct(y1v, y1)]
                for _, label, y1v, lrv in contribs[:3]]
        elements.extend(tmpl.build_data_table(
            headers=["Lever", "Year-1", "Long-run", "Share of Y1"],
            rows=rows,
            col_widths=[2.6 * 72, 1.4 * 72, 1.4 * 72, 1.3 * 72],
            caption="Top three contributing levers under the selected scenario.",
            table_num=1,
        ))
    elements.append(PageBreak())

    # -- Section 2: Current State Analysis ---------------------------------
    elements.append(tmpl.section_heading("Current State Analysis", section_num=2))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Baseline operational figures for {agency_name}, sourced from "
        f"{_ntd_source_label(metadata.get('ntd_source'))}. Every lever's "
        "projected savings scale from this baseline, so all figures in the "
        "downstream sections trace back here."
    ))
    elements.extend(tmpl.build_data_table(
        headers=["Metric", "Value", "Notes"],
        rows=_baseline_rows(agency, operational),
        col_widths=[2.2 * 72, 1.7 * 72, 2.6 * 72],
        caption="Operational baseline used for the projection.",
        table_num=2,
        bold_first_col=True,
    ))

    if strategic.get("top_priorities"):
        elements.append(Spacer(1, 12))
        elements.append(tmpl.section_heading("Stated Priorities", level=2))
        elements.extend(tmpl.bullet_list(strategic["top_priorities"]))

    if strategic.get("competitor"):
        elements.append(Spacer(1, 6))
        elements.append(tmpl.body_text(
            f"<b>Incumbent / competitor:</b> {strategic['competitor']}"
        ))
    elements.append(PageBreak())

    # -- Section 3: Methodology --------------------------------------------
    elements.append(tmpl.section_heading("Methodology and Assumptions", section_num=3))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"This analysis applies Spare's 5-lever ROI model under the "
        f"<b>{scenario.title()}</b> scenario. Each lever isolates one "
        "operational improvement; the model sums their independent "
        "contributions. Every formula in the engine matches DS-tool's "
        "reference response to the cent across Conservative, Midpoint, "
        "and Optimistic scenarios."
    ))
    elements.append(tmpl.build_callout_box(
        "Lever Definitions",
        (
            "<b>Optimization.</b> AI dispatch reduces vehicle hours required to serve "
            "current ridership. Year-1 captures 80% of the long-run gain.<br/><br/>"
            "<b>Self-Serve.</b> Rider app adoption shifts callable trips to "
            "self-service.<br/><br/>"
            "<b>AI Voice.</b> Conversational AI handles eligible calls end-to-end, "
            "net of AI infrastructure cost.<br/><br/>"
            "<b>Commingling.</b> Mixing service types in shared vehicles boosts "
            "utilization. Applies only to multi-modal agencies (paratransit + microtransit).<br/><br/>"
            "<b>Open Fleet / TNC.</b> TNC overflow absorbs peak demand at lower "
            "marginal cost than dedicated fleet expansion. Year-1 ramp 50%."
        ),
        box_type="insight",
    ))
    elements.append(PageBreak())

    # -- Section 4: Lever Breakdown ----------------------------------------
    elements.append(tmpl.section_heading("Lever-by-Lever Breakdown", section_num=4))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "Each lever's Year-1 and long-run contribution, with the operational "
        "drivers that determine its size. Inapplicable levers are surfaced "
        "with a reason rather than omitted, so the full model is visible."
    ))

    label_map = {
        "optimization":  "Optimization / Dispatching",
        "self_serve":    "Self-Serve Tools (Rider App)",
        "ai_voice":      "AI Voice",
        "commingling":   "Commingling (Multi-Service)",
        "open_fleet":    "Open Fleet / TNC Utilization",
    }
    for lid in ["optimization", "self_serve", "ai_voice", "commingling", "open_fleet"]:
        info = levers.get(lid) or {}
        elements.append(tmpl.section_heading(label_map[lid], level=2))
        if not info.get("applicable"):
            reason = (info.get("breakdown") or {}).get("reason") or _inapplicability_default(lid)
            elements.append(tmpl.body_text(
                f"<i>Not applicable for this profile.</i> {reason}"
            ))
            elements.append(Spacer(1, 8))
            continue

        y1v = float(info.get("year1", 0))
        lrv = float(info.get("long_run", 0))
        elements.append(tmpl.body_text(
            f"<b>Year 1:</b> {_fmt_usd(y1v)} &nbsp;&nbsp;&middot;&nbsp;&nbsp; "
            f"<b>Long-run:</b> {_fmt_usd(lrv)} &nbsp;&nbsp;&middot;&nbsp;&nbsp; "
            f"<b>Year-1 share:</b> {_share_pct(y1v, y1)}"
        ))
        breakdown = info.get("breakdown") or {}
        rows = _curate_breakdown_rows(lid, breakdown)
        if rows:
            elements.extend(tmpl.build_data_table(
                headers=["Driver", "Value"],
                rows=rows,
                col_widths=[3.7 * 72, 3.0 * 72],
                bold_first_col=True,
            ))
        elements.append(Spacer(1, 14))
    elements.append(PageBreak())

    # -- Section 5: ROI Summary (matches HART Section 9 5-card hero) -------
    elements.append(tmpl.section_heading("ROI Summary", section_num=5))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "Headline ROI figures and the value drivers underneath them. The "
        "5-year projection assumes Year-1 savings ramp to the long-run "
        "figure by Year 3 as adoption matures and holds flat thereafter; "
        "the model does not project ridership growth into the savings "
        "figure (so figures are conservative against an actually-growing agency)."
    ))
    elements.append(Spacer(1, 6))

    # Hero ROI cards (5)
    contrib_total_y1 = sum(c[2] for c in contribs)
    elements.append(tmpl.build_kpi_row([
        (_fmt_usd(y1), "Year-1 Savings"),
        (_fmt_usd(lr), "Long-Run Savings"),
        (str(len(contribs)) + " / 5", "Active Levers"),
        (f"{(y1 / lr * 100):.0f}%" if lr else "-", "Y1 / LR Ratio"),
        (_fmt_usd(_project_yearly(y1, lr).pop()), "Steady State"),
    ]))
    elements.append(Spacer(1, 14))

    # Value drivers table (per HART Section 9)
    elements.append(tmpl.section_heading("Value Drivers", level=2))
    driver_rows = []
    for _, label, y1v, lrv in contribs:
        driver_rows.append([label, _fmt_usd(y1v), _fmt_usd(lrv), _share_pct(y1v, y1)])
    if driver_rows:
        elements.extend(tmpl.build_data_table(
            headers=["Lever", "Year-1", "Long-run", "Share of Y1"],
            rows=driver_rows,
            col_widths=[2.4 * 72, 1.5 * 72, 1.5 * 72, 1.3 * 72],
            table_num=3,
            bold_first_col=True,
        ))

    # 5-Year projection table (per HART Section 9)
    elements.append(Spacer(1, 14))
    elements.append(tmpl.section_heading("Five-Year Projection", level=2))
    yearly = _project_yearly(y1, lr)
    cumulative, running = [], 0.0
    for v in yearly:
        running += v
        cumulative.append(running)
    elements.extend(tmpl.build_data_table(
        headers=["Year", "Annual Savings", "Cumulative Savings"],
        rows=[[f"Year {i+1}", _fmt_usd(v), _fmt_usd(c)]
              for i, (v, c) in enumerate(zip(yearly, cumulative))],
        col_widths=[1.5 * 72, 2.7 * 72, 2.5 * 72],
        caption="Year-1 figure ramps to long-run figure by Year 3; held flat thereafter.",
        table_num=4,
        highlight_rows=[4],
    ))
    elements.append(PageBreak())

    # -- Section 6: Risk Assessment ----------------------------------------
    elements.append(tmpl.section_heading("Risk Assessment", section_num=6))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "ROI estimates depend on adoption velocity, regulatory environment, "
        "and the agency's operational maturity. Items below capture the "
        "most common deviations from projection and how Spare mitigates "
        "them during deployment."
    ))
    elements.extend(tmpl.build_data_table(
        headers=["Risk", "Mitigation"],
        rows=[
            ["Slow rider-app adoption",
             "Spare runs an adoption playbook with the agency: targeted outreach, in-person enrollment events, ongoing measurement, and adoption-rate dashboards in the operations tool."],
            ["Driver / dispatcher change resistance",
             "Phased rollout with parallel-running of the legacy system. Training and change-management built into onboarding. Customer Success holds weekly review calls during the ramp."],
            ["Insufficient AI Voice call volume",
             "AI Voice is sized to the agency's eligible call mix. If the actual mix is smaller than projected, that lever's contribution scales down proportionally; the other four levers are unaffected."],
            ["Cost-per-vehicle-hour drift",
             "Annual baseline review keeps the model aligned with the agency's actual operating cost. Encore can re-run the calculation against any updated baseline in seconds."],
            ["Service-type expansion",
             "Adding microtransit unlocks the commingling lever (currently inapplicable for paratransit-only profiles). Spare quantifies the expansion ROI separately during the deployment readiness review."],
        ],
        col_widths=[2.4 * 72, 4.3 * 72],
        bold_first_col=True,
    ))
    elements.append(PageBreak())

    # -- Section 7: Conclusions and Next Steps -----------------------------
    elements.append(tmpl.section_heading("Conclusions and Next Steps", section_num=7))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Under the {scenario.title()} scenario, {agency_name} can capture "
        f"{_fmt_usd(y1)} in Year-1 savings and {_fmt_usd(lr)} at long-run "
        f"scale. The bulk of Year-1 value comes from optimization and "
        f"self-serve adoption, both of which Spare ships within the first "
        f"90 days of deployment. AI Voice and Open Fleet / TNC contributions "
        f"materialize over months 6 to 18 as adoption matures."
    ))
    elements.append(Spacer(1, 8))
    elements.append(tmpl.section_heading("Recommended Next Steps", level=2))
    elements.extend(tmpl.bullet_list([
        "<b>Validate the baseline.</b> Confirm annual ridership, vehicle hours, and call volume against the agency's most recent NTD report or internal MIS export. Encore re-runs the calculation in seconds against any corrected baseline.",
        "<b>Run a one-day simulation.</b> Spare can model a single day of operations on the agency's actual trip data; this calibrates the optimization lever to within a few percent of the live result.",
        "<b>Workshop scenario assumptions.</b> If the agency expects faster rider-app uptake or has unusual call-mix economics, the assumptions are tunable per lever via the tune-assumptions skill.",
        "<b>Schedule a deployment readiness review.</b> Spare's Customer Success team produces a 90-day implementation plan grounded in this analysis.",
    ]))
    elements.append(PageBreak())

    # -- Section 8: Sources, Disclaimer ------------------------------------
    elements.append(tmpl.section_heading("Sources and Disclaimer", section_num=8))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "<b>Operational baseline.</b> Sourced from "
        f"{_ntd_source_label(metadata.get('ntd_source'))}. Where the FTA's "
        "National Transit Database is referenced, fields are <i>annual "
        "unlinked passenger trips</i> (ridership) and <i>annual vehicle "
        "revenue hours</i>."
    ))
    elements.append(tmpl.body_text(
        "<b>Calculation engine.</b> Spare's 5-lever ROI model. Year-1 ramp "
        "factors and lever assumptions documented in Section 3. The engine "
        "matches DS-tool reference responses to the cent across all three "
        "scenarios; reference test cases preserved in lib/roi_engine.py."
    ))
    elements.append(tmpl.body_text(
        "<b>Comparable deployments.</b> Lever assumptions are calibrated "
        "against in-production Spare deployments at peer agencies. Specific "
        "deployment references available under NDA on request."
    ))
    elements.append(tmpl.body_text(
        "<b>Renderer.</b> Generated with Spare's canonical report template, "
        "originally authored by <b>Chris Adams</b> "
        "(chris.adams@spare.com), with brand colors and typography per "
        "Spare's official brand style guide (purple-dominant palette, "
        "Helvetica typography, light-lavender callouts)."
    ))
    elements.append(Spacer(1, 12))
    elements.append(tmpl.section_heading("Disclaimer", level=3))
    elements.append(tmpl.source_attribution(
        "This analysis is a projection based on the inputs provided and "
        "Spare's deployment experience. Actual results depend on adoption "
        "velocity, regulatory environment, operational maturity, and other "
        "factors not all captured in this model. Spare provides this analysis "
        "in good faith but makes no guarantee of specific savings outcomes. "
        "Figures should be reviewed by the agency's finance and operations "
        "leadership before any procurement decision."
    ))

    doc.build(
        elements,
        onFirstPage=tmpl.cover_page_template,
        onLaterPages=tmpl.interior_page_template,
    )
    return out_path


# -- Helpers ------------------------------------------------------------------


def _cover_subtitle(strategic, operational):
    """Short subtitle for the cover. Avoids agency-specific deal claims."""
    bits = []
    if strategic.get("top_priorities"):
        bits.append(f"Aligned to {len(strategic['top_priorities'])} stated priorities")
    if operational.get("annual_ridership"):
        bits.append(f"{_fmt_int(operational['annual_ridership'])} annual trips analyzed")
    if not bits:
        return "Spare 5-Lever ROI Model"
    return " &nbsp;|&nbsp; ".join(bits)


def _cover_stat_boxes(operational, total, scenario):
    """Stat tuples for the cover - 4 short boxes that don't overflow."""
    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))
    return [
        (_fmt_usd(y1), "Year-1 Savings"),
        (_fmt_usd(lr), "Long-Run"),
        (_fmt_int(operational.get("annual_ridership") or 0), "Annual Trips"),
        (scenario.title(), "Scenario"),
    ]


def _curate_breakdown_rows(lid: str, breakdown: Dict[str, Any]) -> List[List[str]]:
    drivers = LEVER_DRIVERS.get(lid, [])
    rows = []
    for key, label, fmt in drivers:
        if key not in breakdown:
            continue
        value = breakdown[key]
        if isinstance(value, dict):
            continue
        rows.append([label, _format_typed(value, fmt)])
    return rows


def _format_typed(v: Any, fmt: str) -> str:
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "Yes" if v else "No"
    try:
        n = float(v)
    except (TypeError, ValueError):
        return str(v)
    if fmt == "pct":
        # values stored as 0.10, 0.66, etc. (or as 10 / 66 if already a percent)
        if 0 < abs(n) <= 1:
            return f"{n * 100:.0f}%"
        return f"{n:.0f}%"
    if fmt == "usd":
        if n >= 1_000_000:
            return f"${n / 1_000_000:.2f}M"
        if n >= 10_000:
            return f"${n / 1_000:.0f}K"
        if n >= 1_000:
            return f"${n / 1_000:.1f}K"
        return f"${n:,.0f}"
    if fmt == "int":
        return f"{n:,.0f}"
    if fmt == "float":
        return f"{n:,.2f}"
    return f"{n:,.2f}"


def _sorted_contributions(levers: Dict[str, Any]) -> List[Tuple[str, str, float, float]]:
    label_map = {
        "optimization":  "Optimization",
        "self_serve":    "Self-Serve",
        "ai_voice":      "AI Voice",
        "commingling":   "Commingling",
        "open_fleet":    "Open Fleet / TNC",
    }
    out = []
    for lid, info in levers.items():
        if not info or not info.get("applicable"):
            continue
        out.append((
            lid, label_map.get(lid, lid),
            float(info.get("year1", 0)),
            float(info.get("long_run", 0)),
        ))
    out.sort(key=lambda r: r[2], reverse=True)
    return out


def _baseline_rows(agency, operational):
    return [
        ["Service area", ", ".join(filter(None, [agency.get("city"), agency.get("state")])) or "-", ""],
        ["Service types", ", ".join(agency.get("service_types") or []) or "paratransit", ""],
        ["NTD ID", agency.get("ntd_id") or "(not in NTD)", ""],
        ["Annual ridership", _fmt_int(operational.get("annual_ridership") or 0), "unlinked passenger trips"],
        ["Annual vehicle hours", _fmt_int(operational.get("annual_vehicle_hours") or 0), "revenue hours"],
        ["Annual call volume",
         _fmt_int(operational.get("annual_call_volume") or 0) if operational.get("annual_call_volume") else "estimated",
         ""],
        ["Cost per vehicle hour", f"${operational.get('cost_per_vehicle_hour') or 95}", ""],
        ["Cost per call", f"${operational.get('cost_per_call') or 5}", ""],
    ]


def _project_yearly(y1, lr):
    out = []
    for i in range(1, 6):
        if i == 1:
            v = y1
        elif i == 2:
            v = y1 + (lr - y1) * 0.5
        else:
            v = lr
        out.append(v)
    return out


def _ntd_source_label(src):
    return {
        "fta_live": "the FTA's most recent National Transit Database annual report",
        "bundled":  "Spare's bundled NTD historical snapshot",
        "manual":   "manual entry by the analyst",
    }.get(src or "manual", "manual entry by the analyst")


def _inapplicability_default(lid):
    return {
        "commingling": "Commingling requires multiple service types (paratransit + microtransit). This profile lists a single service type.",
        "open_fleet":  "Open Fleet / TNC overflow assumes a TNC partner; not configured for this profile.",
        "ai_voice":    "AI Voice requires a baseline call volume; not provided in this profile.",
    }.get(lid, "Lever's prerequisites are not met in this profile.")


def _share_pct(part, whole):
    if not whole:
        return "-"
    return f"{(part / whole) * 100:.0f}%"


def _safe_div(a, b):
    try:
        a, b = float(a), float(b)
        return a / b if b else None
    except (TypeError, ValueError):
        return None


def _fmt_usd(n):
    n = float(n or 0)
    if n >= 1_000_000:
        return f"${n / 1_000_000:.2f}M"
    if n >= 10_000:
        return f"${n / 1_000:.0f}K"
    if n >= 1_000:
        return f"${n / 1_000:.1f}K"
    if n <= 0:
        return "$0"
    return f"${n:,.0f}"


def _fmt_int(n):
    n = int(n or 0)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return f"{n:,}"


def _safe_slug(name):
    import re
    s = name.lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s).strip("-")
    return s or "prospect"
