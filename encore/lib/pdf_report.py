"""Branded ROI PDF renderer for encore's `download-report` skill.

Renders through Spare's canonical report template, originally authored by
Chris Adams (chris.adams@spare.com), at:

    encore/skills/se-analysis-report/assets/report-template/report_template.py

Brand palette and typography per
`encore/skills/se-analysis-report/assets/brand-style/spare-brand-guide.md`:
purple-dominant (#4A154B primary), Spare violet (#7C3AED) for emphasis,
light lavender (#F3E8FF) for callouts, Poppins typography.

Section structure mirrors `encore/skills/se-analysis-report/references/
report-structure.md` for the parts of the canonical report that don't
require sim data. Sections that DO require sim data (Detailed Simulation
Report 6a-6d, Fleet & Operational Profile, Answering Key Question) are
covered by the `se-analysis-report` skill instead.

What this report contains, in order:

    1. Cover                                  (full-bleed Spare navy)
    2. Executive Summary                      (multi-scenario KPIs)
    3. Current State Analysis                 (NTD baseline)
    4. Scenario Comparison                    (Conservative / Mid / Optimistic)
    5. Methodology & Assumptions
    6. Lever-by-Lever Breakdown               (current vs projected, per lever)
    7. Risk Assessment
    8. ROI Summary                            (5-card hero + value drivers + 5-yr proj)
    9. Conclusions & Next Steps
   10. Sources & Disclaimer
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Per-lever curated drivers shown in the breakdown table. Anything not
# listed here is filtered out (the engine emits nested dicts for some keys
# that would otherwise render as raw Python repr / curly braces).
LEVER_DRIVERS = {
    "optimization": [
        ("current_productivity",     "Current Productivity",       "trips/VH"),
        ("improved_productivity",    "Projected Productivity",     "trips/VH"),
        ("improvement_percent",      "Productivity Improvement",   "pct"),
        ("vehicle_hours_saved",      "Vehicle Hours Saved / Year", "int"),
        ("cost_per_vehicle_hour",    "Cost per Vehicle Hour",      "usd"),
    ],
    "self_serve": [
        ("annual_call_volume",       "Annual Call Volume",         "int"),
        ("impactable_call_percent",  "Impactable Calls",           "pct"),
        ("call_reduction_rate",      "Self-Serve Reduction Rate",  "pct"),
        ("cost_per_call",            "Cost per Call",              "usd"),
    ],
    "ai_voice": [
        ("ai_eligible_percent",      "AI-Eligible Calls",          "pct"),
        ("ai_forwarded_calls",       "AI-Forwarded Calls / Year",  "int"),
        ("human_cost_per_call",      "Human Cost per Call",        "usd"),
        ("ai_cost_per_call",         "AI Cost per Call",           "usd"),
    ],
    "open_fleet": [
        ("fleet_reduction_percent",  "Fleet Reduction",            "pct"),
        ("vh_saved",                 "Vehicle Hours Saved",        "int"),
        ("trips_to_tnc",             "Trips Routed to TNC",        "int"),
        ("tnc_cost_per_trip",        "TNC Cost per Trip",          "usd"),
    ],
    "commingling": [],
}

LEVER_LABELS = {
    "optimization":  "Optimization / Dispatching",
    "self_serve":    "Self-Serve Tools (Rider App)",
    "ai_voice":      "AI Voice",
    "commingling":   "Commingling (Multi-Service)",
    "open_fleet":    "Open Fleet / TNC Utilization",
}

SCENARIOS = ["conservative", "midpoint", "optimistic"]
SCENARIO_LABELS = {
    "conservative": "Conservative",
    "midpoint":     "Midpoint",
    "optimistic":   "Optimistic",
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
    result: Optional[Dict[str, Any]] = None,
    profile: Dict[str, Any],
    scenario: str = "midpoint",
    out_dir: Optional[Path] = None,
    filename: Optional[str] = None,
) -> Path:
    """Render a multi-scenario ROI PDF.

    `result` is the calculation output for the primary scenario (used for
    backwards compatibility with download-report SKILL). The renderer also
    runs the other two scenarios internally so the report can show all
    three side-by-side - this is what the user sees in the report.
    """
    tmpl = _load_template_module()

    out_dir = Path(out_dir) if out_dir else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)

    agency = profile.get("agency") or {}
    operational = profile.get("operational") or {}
    strategic = profile.get("strategic") or {}
    metadata = profile.get("metadata") or {}

    agency_name = agency.get("name") or "Unnamed Agency"
    if not filename:
        slug = profile.get("_slug") or _safe_slug(agency_name)
        filename = f"{slug}-roi-{datetime.now():%Y%m%d}.pdf"
    out_path = out_dir / filename

    # Run all three scenarios so we can compare them in the report
    all_results = _run_all_scenarios(profile)
    primary = all_results.get(scenario, all_results["midpoint"])

    doc_date = datetime.now().strftime("%B %Y")
    doc, elements = tmpl.create_document(
        str(out_path),
        agency_name=agency_name,
        doc_title="ROI Analysis",
        doc_date=doc_date,
    )

    from reportlab.platypus import PageBreak, Spacer

    # ---------- Cover ----------
    elements.extend(tmpl.build_cover_page(
        agency_name=agency_name,
        title="ROI\nAnalysis",
        subtitle=_cover_subtitle(operational),
        date_str=doc_date,
        stat_boxes=_cover_stats(operational, all_results),
    ))
    elements.append(PageBreak())

    # ---------- Section 1: Executive Summary ----------
    elements.append(tmpl.section_heading("Executive Summary", section_num=1))
    elements.append(tmpl.section_divider())
    mid = all_results["midpoint"]["total"]
    cons = all_results["conservative"]["total"]
    opt = all_results["optimistic"]["total"]

    elements.append(tmpl.body_text(
        f"Spare's analysis projects ROI for {agency_name} across three "
        f"scenarios. <b>Conservative</b> uses lower-risk assumptions for "
        f"every lever; <b>Midpoint</b> uses balanced assumptions calibrated "
        f"against in-production deployments; <b>Optimistic</b> assumes "
        f"faster adoption and higher per-lever yields. Year-1 figures "
        f"account for adoption ramp; long-run figures reflect the steady-state "
        f"assumptions for each lever. The calculation engine matches the "
        f"DS-tool reference implementation to the cent."
    ))
    elements.append(Spacer(1, 6))

    cost_per_trip = _safe_div(
        (operational.get("annual_vehicle_hours") or 0) * (operational.get("cost_per_vehicle_hour") or 0),
        operational.get("annual_ridership") or 0,
    )
    elements.append(tmpl.build_kpi_row([
        (_fmt_usd(mid["year1"]),        "Year-1 (Mid)"),
        (_fmt_usd(mid["long_run"]),     "Long-Run (Mid)"),
        (_fmt_int(operational.get("annual_ridership") or 0), "Annual Trips"),
        (_fmt_int(operational.get("annual_vehicle_hours") or 0), "Vehicle Hours"),
        (f"${cost_per_trip:.0f}" if cost_per_trip else "-", "Cost / Trip"),
    ]))
    elements.append(Spacer(1, 14))

    # Multi-scenario summary table - all three side by side
    elements.append(tmpl.section_heading("Scenario Summary", level=2))
    rows = [
        ["Conservative",
         _fmt_usd(cons["year1"]),
         _fmt_usd(cons["long_run"]),
         _fmt_usd(cons["long_run"] * 5)],
        ["Midpoint",
         _fmt_usd(mid["year1"]),
         _fmt_usd(mid["long_run"]),
         _fmt_usd(mid["long_run"] * 5)],
        ["Optimistic",
         _fmt_usd(opt["year1"]),
         _fmt_usd(opt["long_run"]),
         _fmt_usd(opt["long_run"] * 5)],
    ]
    elements.extend(tmpl.build_data_table(
        headers=["Scenario", "Year-1 Savings", "Long-Run Annual", "5-Year Cumulative"],
        rows=rows,
        col_widths=[1.7 * 72, 1.7 * 72, 1.7 * 72, 1.7 * 72],
        caption="Savings projection across all three scenarios.",
        table_num=1,
        bold_first_col=True,
        highlight_rows=[1],  # highlight midpoint
    ))
    elements.append(PageBreak())

    # ---------- Section 2: Current State Analysis ----------
    elements.append(tmpl.section_heading("Current State Analysis", section_num=2))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Baseline operational figures for {agency_name}, sourced from "
        f"{_ntd_source_label(metadata.get('ntd_source'))}. Every lever's "
        "projected savings scale from this baseline; all figures in "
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

    # ---------- Section 3: Scenario Comparison ----------
    elements.append(tmpl.section_heading("Scenario Comparison", section_num=3))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "Per-lever Year-1 savings in each of the three scenarios. The "
        "Midpoint column is the recommended default; Conservative and "
        "Optimistic bracket realistic deployment outcomes."
    ))
    rows = []
    for lid in ["optimization", "self_serve", "ai_voice", "commingling", "open_fleet"]:
        row = [LEVER_LABELS[lid]]
        for sc in SCENARIOS:
            info = (all_results[sc]["levers"] or {}).get(lid) or {}
            if not info.get("applicable"):
                row.append("n/a")
            else:
                row.append(_fmt_usd(info.get("year1", 0)))
        rows.append(row)
    rows.append([
        "Total Year-1",
        _fmt_usd(cons["year1"]),
        _fmt_usd(mid["year1"]),
        _fmt_usd(opt["year1"]),
    ])
    elements.extend(tmpl.build_data_table(
        headers=["Lever", "Conservative", "Midpoint", "Optimistic"],
        rows=rows,
        col_widths=[2.5 * 72, 1.4 * 72, 1.4 * 72, 1.4 * 72],
        caption="Year-1 contribution per lever across all three scenarios.",
        table_num=3,
        bold_first_col=True,
        highlight_rows=[5],  # the totals row
    ))

    elements.append(Spacer(1, 14))
    rows = []
    for lid in ["optimization", "self_serve", "ai_voice", "commingling", "open_fleet"]:
        row = [LEVER_LABELS[lid]]
        for sc in SCENARIOS:
            info = (all_results[sc]["levers"] or {}).get(lid) or {}
            if not info.get("applicable"):
                row.append("n/a")
            else:
                row.append(_fmt_usd(info.get("long_run", 0)))
        rows.append(row)
    rows.append([
        "Total Long-Run",
        _fmt_usd(cons["long_run"]),
        _fmt_usd(mid["long_run"]),
        _fmt_usd(opt["long_run"]),
    ])
    elements.extend(tmpl.build_data_table(
        headers=["Lever", "Conservative", "Midpoint", "Optimistic"],
        rows=rows,
        col_widths=[2.5 * 72, 1.4 * 72, 1.4 * 72, 1.4 * 72],
        caption="Long-run contribution per lever across all three scenarios.",
        table_num=4,
        bold_first_col=True,
        highlight_rows=[5],
    ))
    elements.append(PageBreak())

    # ---------- Section 4: Methodology & Assumptions ----------
    elements.append(tmpl.section_heading("Methodology and Assumptions", section_num=4))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "This analysis applies Spare's 5-lever ROI model. Each lever isolates "
        "one operational improvement; the model sums their independent "
        "contributions. Every formula in the engine matches DS-tool's "
        "reference response to the cent across Conservative, Midpoint, and "
        "Optimistic scenarios."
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

    # ---------- Section 5: Lever-by-Lever Breakdown (current vs projected) ----------
    elements.append(tmpl.section_heading(
        "Lever-by-Lever Breakdown (Midpoint)", section_num=5))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "Each lever's contribution under the Midpoint scenario, with the "
        "operational drivers that determine its size and a current-vs-projected "
        "comparison. Figures for Conservative and Optimistic appear in "
        "Section 3 (Scenario Comparison)."
    ))

    levers = (primary.get("levers") or {})
    y1_total = float(primary["total"]["year1"])
    for lid in ["optimization", "self_serve", "ai_voice", "commingling", "open_fleet"]:
        info = levers.get(lid) or {}
        elements.append(tmpl.section_heading(LEVER_LABELS[lid], level=2))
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
            f"<b>Year 1:</b> {_fmt_usd(y1v)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Long-run:</b> {_fmt_usd(lrv)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Year-1 share:</b> {_share_pct(y1v, y1_total)}"
        ))
        breakdown = info.get("breakdown") or {}

        cvp = _current_vs_projected(lid, breakdown, operational)
        if cvp:
            elements.extend(tmpl.build_data_table(
                headers=["Metric", "Current", "Projected", "Delta"],
                rows=cvp,
                col_widths=[2.3 * 72, 1.4 * 72, 1.4 * 72, 1.6 * 72],
                bold_first_col=True,
            ))
            elements.append(Spacer(1, 8))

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

    # ---------- Section 6: Risk Assessment ----------
    elements.append(tmpl.section_heading("Risk Assessment", section_num=6))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "ROI estimates depend on adoption velocity, regulatory environment, "
        "and the agency's operational maturity. Items below capture the "
        "most common deviations from projection and how Spare mitigates "
        "them during deployment."
    ))
    elements.extend(tmpl.build_data_table(
        headers=["Risk", "Likelihood", "Impact", "Mitigation"],
        rows=[
            ["Slow rider-app adoption", "Medium", "Reduces self-serve lever",
             "Spare runs adoption playbook with the agency: targeted outreach, in-person enrollment events, ongoing measurement, adoption-rate dashboards."],
            ["Driver / dispatcher resistance", "Medium", "Slows ramp, not totals",
             "Phased rollout with parallel-running of legacy system. Training and change-management built into onboarding."],
            ["Insufficient AI Voice call mix", "Low", "Reduces AI-Voice lever",
             "AI Voice is sized to the agency's eligible mix; if smaller than projected, that lever scales down. Other four are unaffected."],
            ["Cost-per-VH baseline drift", "Medium", "Shifts savings vs. current",
             "Annual baseline review keeps the model aligned with actual operating cost; encore re-runs the calc in seconds."],
            ["Service-type expansion", "Low", "Unlocks new lever (positive)",
             "Adding microtransit unlocks the commingling lever. Spare quantifies expansion ROI separately during deployment readiness review."],
        ],
        col_widths=[2.0 * 72, 0.9 * 72, 1.3 * 72, 2.6 * 72],
        bold_first_col=True,
    ))
    elements.append(PageBreak())

    # ---------- Section 7: ROI Summary (5-card hero + drivers + 5-yr proj) ----------
    elements.append(tmpl.section_heading("ROI Summary", section_num=7))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "Headline ROI figures and the value drivers underneath them. "
        "Figures shown are for the <b>Midpoint</b> scenario. The 5-year "
        "projection assumes Year-1 savings ramp to the long-run figure by "
        "Year 3 as adoption matures and holds flat thereafter; the model "
        "does not project ridership growth into the savings figure, so "
        "figures are conservative against an actually-growing agency."
    ))
    elements.append(Spacer(1, 6))

    contribs = _sorted_contributions(levers)
    elements.append(tmpl.build_kpi_row([
        (_fmt_usd(mid["year1"]),    "Year-1 (Mid)"),
        (_fmt_usd(mid["long_run"]), "Long-Run (Mid)"),
        (str(len(contribs)) + " / 5", "Active Levers"),
        (f"{(mid['year1'] / mid['long_run'] * 100):.0f}%" if mid["long_run"] else "-", "Y1 / LR Ratio"),
        (_fmt_usd(mid["long_run"] * 5), "5-Year Total"),
    ]))
    elements.append(Spacer(1, 14))

    if contribs:
        elements.append(tmpl.section_heading("Value Drivers", level=2))
        rows = []
        for _, label, y1v, lrv in contribs:
            rows.append([label, _fmt_usd(y1v), _fmt_usd(lrv), _share_pct(y1v, mid["year1"])])
        elements.extend(tmpl.build_data_table(
            headers=["Lever", "Year-1", "Long-run", "Share of Y1"],
            rows=rows,
            col_widths=[2.4 * 72, 1.5 * 72, 1.5 * 72, 1.3 * 72],
            table_num=5,
            bold_first_col=True,
        ))

    elements.append(Spacer(1, 14))
    elements.append(tmpl.section_heading("Five-Year Projection", level=2))
    elements.append(tmpl.body_text(
        "Annual and cumulative savings under each scenario."
    ))
    rows = [["Year", "Conservative", "Midpoint", "Optimistic"]]
    yearly_cons = _project_yearly(cons["year1"], cons["long_run"])
    yearly_mid  = _project_yearly(mid["year1"],  mid["long_run"])
    yearly_opt  = _project_yearly(opt["year1"],  opt["long_run"])
    cum = [0.0, 0.0, 0.0]
    proj_rows = []
    for i in range(5):
        cum[0] += yearly_cons[i]
        cum[1] += yearly_mid[i]
        cum[2] += yearly_opt[i]
        proj_rows.append([
            f"Year {i+1}",
            _fmt_usd(yearly_cons[i]),
            _fmt_usd(yearly_mid[i]),
            _fmt_usd(yearly_opt[i]),
        ])
    proj_rows.append([
        "Cumulative",
        _fmt_usd(cum[0]), _fmt_usd(cum[1]), _fmt_usd(cum[2]),
    ])
    elements.extend(tmpl.build_data_table(
        headers=["Year", "Conservative", "Midpoint", "Optimistic"],
        rows=proj_rows,
        col_widths=[1.5 * 72, 1.7 * 72, 1.7 * 72, 1.7 * 72],
        caption="Year-1 figure ramps to long-run figure by Year 3; held flat thereafter.",
        table_num=6,
        highlight_rows=[5],
    ))
    elements.append(PageBreak())

    # ---------- Section 8: Conclusions and Next Steps ----------
    elements.append(tmpl.section_heading("Conclusions and Next Steps", section_num=8))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Across the three scenarios, {agency_name} can capture between "
        f"{_fmt_usd(cons['year1'])} and {_fmt_usd(opt['year1'])} in "
        f"Year-1 savings, ramping to between {_fmt_usd(cons['long_run'])} "
        f"and {_fmt_usd(opt['long_run'])} per year at long-run scale. The "
        f"bulk of Year-1 value comes from optimization and self-serve "
        f"adoption, both of which Spare ships within the first 90 days of "
        f"deployment. AI Voice and Open Fleet / TNC contributions "
        f"materialize over months 6 to 18 as adoption matures."
    ))
    elements.append(Spacer(1, 8))
    elements.append(tmpl.section_heading("Recommended Next Steps", level=2))
    elements.extend(tmpl.bullet_list([
        "<b>Validate the baseline.</b> Confirm annual ridership, vehicle hours, and call volume against the agency's most recent NTD report or internal MIS export. Encore re-runs the calculation in seconds against any corrected baseline.",
        "<b>Run a one-day simulation.</b> Spare can model a single day of operations on the agency's actual trip data; this calibrates the optimization lever to within a few percent of the live result.",
        "<b>Workshop scenario assumptions.</b> If the agency expects faster rider-app uptake or has unusual call-mix economics, the assumptions are tunable per lever.",
        "<b>Schedule a deployment readiness review.</b> Spare's Customer Success team produces a 90-day implementation plan grounded in this analysis.",
    ]))
    elements.append(PageBreak())

    # ---------- Section 9: Sources and Disclaimer ----------
    elements.append(tmpl.section_heading("Sources and Disclaimer", section_num=9))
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
        "factors and lever assumptions documented in Section 4. The engine "
        "matches DS-tool reference responses to the cent across all three "
        "scenarios."
    ))
    elements.append(tmpl.body_text(
        "<b>Comparable deployments.</b> Lever assumptions are calibrated "
        "against in-production Spare deployments at peer agencies. Specific "
        "deployment references available under NDA on request."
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


# -- Engine call ----------------------------------------------------------


def _run_all_scenarios(profile):
    """Run the engine for all three scenarios and return a dict keyed by name."""
    import roi_engine, scenarios as _scenarios
    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    out = {}
    for name in SCENARIOS:
        levers_cfg = _scenarios.get_scenario(name)
        out[name] = roi_engine.calculate(
            client_name=agency.get("name", "(unnamed)"),
            annual_ridership=op.get("annual_ridership") or 0,
            annual_vehicle_hours=op.get("annual_vehicle_hours") or 0,
            annual_call_volume=op.get("annual_call_volume"),
            cost_per_vehicle_hour=op.get("cost_per_vehicle_hour", 95),
            cost_per_call=op.get("cost_per_call", 5),
            service_types=agency.get("service_types") or ["paratransit"],
            levers=levers_cfg,
        )
    return out


# -- Cover helpers ----------------------------------------------------------


def _cover_subtitle(operational):
    bits = []
    if operational.get("annual_ridership"):
        bits.append(f"{_fmt_int(operational['annual_ridership'])} annual trips analyzed")
    if operational.get("annual_vehicle_hours"):
        bits.append(f"{_fmt_int(operational['annual_vehicle_hours'])} vehicle hours / year")
    return "  |  ".join(bits) if bits else "Spare 5-Lever ROI Model"


def _cover_stats(operational, all_results):
    mid = all_results["midpoint"]["total"]
    return [
        (_fmt_usd(mid["year1"]),    "Year-1 (Mid)"),
        (_fmt_usd(mid["long_run"]), "Long-Run (Mid)"),
        (_fmt_int(operational.get("annual_ridership") or 0), "Annual Trips"),
        ("3 Scenarios", "Comparison Inside"),
    ]


# -- Lever-table helpers ----------------------------------------------------


def _curate_breakdown_rows(lid, breakdown):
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


def _current_vs_projected(lid, breakdown, operational):
    """Return rows showing the agency's current state vs projected after Spare."""
    rows = []
    if lid == "optimization":
        cp = breakdown.get("current_productivity")
        ip = breakdown.get("improved_productivity")
        cvh = breakdown.get("current_vehicle_hours") or operational.get("annual_vehicle_hours") or 0
        ivh = breakdown.get("improved_vehicle_hours")
        if cp and ip:
            rows.append([
                "Productivity (trips/VH)",
                f"{cp:.2f}", f"{ip:.2f}",
                f"+{((ip - cp) / cp * 100):.0f}%" if cp else "-",
            ])
        if cvh and ivh:
            rows.append([
                "Annual Vehicle Hours",
                f"{cvh:,.0f}", f"{ivh:,.0f}",
                f"-{((cvh - ivh) / cvh * 100):.0f}%" if cvh else "-",
            ])
    elif lid == "self_serve":
        cv = breakdown.get("annual_call_volume") or 0
        impactable = breakdown.get("impactable_calls") or 0
        if cv:
            rows.append(["Annual Call Volume", f"{cv:,.0f}", f"{cv:,.0f}", "no change"])
            rows.append([
                "Impactable Calls",
                f"{cv:,.0f} (100%)", f"{impactable:,.0f}",
                f"{(impactable / cv * 100):.0f}% of total" if cv else "-",
            ])
    elif lid == "ai_voice":
        rem = breakdown.get("remaining_call_volume") or 0
        ai_fwd = breakdown.get("ai_forwarded_calls") or 0
        if rem:
            rows.append([
                "Calls After Self-Serve",
                f"{rem:,.0f}", f"{rem:,.0f}", "no change",
            ])
            rows.append([
                "AI-Forwarded",
                "0", f"{ai_fwd:,.0f}",
                f"{(ai_fwd / rem * 100):.0f}% of remaining" if rem else "-",
            ])
    elif lid == "open_fleet":
        ar = breakdown.get("annual_ridership") or 0
        tnc = breakdown.get("trips_to_tnc") or 0
        cvh = breakdown.get("annual_vehicle_hours") or 0
        vhs = breakdown.get("vh_saved") or 0
        if ar:
            rows.append([
                "Trips on Dedicated Fleet",
                f"{ar:,.0f}", f"{(ar - tnc):,.0f}",
                f"-{(tnc / ar * 100):.0f}%" if ar else "-",
            ])
        if cvh:
            rows.append([
                "Vehicle Hours",
                f"{cvh:,.0f}", f"{(cvh - vhs):,.0f}",
                f"-{(vhs / cvh * 100):.0f}%" if cvh else "-",
            ])
    return rows


# -- Formatting -----------------------------------------------------------


def _format_typed(v, fmt):
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "Yes" if v else "No"
    try:
        n = float(v)
    except (TypeError, ValueError):
        return str(v)
    if fmt == "pct":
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
    if fmt == "trips/VH":
        return f"{n:.2f}"
    return f"{n:,.2f}"


def _sorted_contributions(levers):
    out = []
    for lid, info in levers.items():
        if not info or not info.get("applicable"):
            continue
        out.append((
            lid, _short_lever_label(lid),
            float(info.get("year1", 0)),
            float(info.get("long_run", 0)),
        ))
    out.sort(key=lambda r: r[2], reverse=True)
    return out


def _short_lever_label(lid):
    return {
        "optimization":  "Optimization",
        "self_serve":    "Self-Serve",
        "ai_voice":      "AI Voice",
        "commingling":   "Commingling",
        "open_fleet":    "Open Fleet / TNC",
    }.get(lid, lid)


def _baseline_rows(agency, operational):
    return [
        ["Service area",
         ", ".join(filter(None, [agency.get("city"), agency.get("state")])) or "-",
         ""],
        ["Service types", _format_service_types(agency.get("service_types")), ""],
        ["NTD ID", agency.get("ntd_id") or "(not in NTD)", ""],
        ["Annual ridership",
         _fmt_int(operational.get("annual_ridership") or 0),
         "unlinked passenger trips"],
        ["Annual vehicle hours",
         _fmt_int(operational.get("annual_vehicle_hours") or 0),
         "revenue hours"],
        ["Annual call volume",
         _fmt_int(operational.get("annual_call_volume") or 0)
         if operational.get("annual_call_volume") else "estimated",
         ""],
        ["Cost per vehicle hour",
         f"${operational.get('cost_per_vehicle_hour') or 95}", ""],
        ["Cost per call",
         f"${operational.get('cost_per_call') or 5}", ""],
    ]


def _format_service_types(types):
    if not types:
        return "Paratransit"
    pretty = {
        "paratransit":  "Paratransit",
        "fixed_route":  "Fixed Route",
        "microtransit": "Microtransit",
    }
    return ", ".join(pretty.get(t, t.replace("_", " ").title()) for t in types)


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
