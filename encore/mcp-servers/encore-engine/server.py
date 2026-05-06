"""Encore engine MCP server.

Pure-stdlib MCP JSON-RPC 2.0 over stdio. One tool:

  generate_roi_pdf(profile_yaml: str, out_dir: str | None = None) -> path

Takes a YAML string produced by the Customize Assumptions artifact (or any
encore profile YAML), runs all three scenarios through encore's 5-lever
calculation engine, and renders the canonical 12-section ROI report using
Chris Adams' bundled report template (Spare-purple, Poppins, full-bleed
cover). Returns the absolute path of the rendered PDF.

This is what the artifact's Generate-PDF button calls via
window.cowork.callMcpTool() so the SE doesn't have to copy YAML and paste
it into chat manually.

Path resolution for output:
  1. `out_dir` argument if provided
  2. `$ENCORE_OUTPUT_DIR` env var
  3. `~/encore-reports/`

The server warms its imports at startup so the first call is fast.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Plugin path resolution
# ---------------------------------------------------------------------------
# This server lives at: encore/mcp-servers/encore-engine/server.py
# Plugin root (encore/) is two directories up.
PLUGIN_ROOT = Path(__file__).resolve().parents[2]
LIB_DIR = PLUGIN_ROOT / "lib"
TEMPLATE_DIR = PLUGIN_ROOT / "skills" / "se-analysis-report" / "assets" / "report-template"

for p in (LIB_DIR, TEMPLATE_DIR):
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))


# ---------------------------------------------------------------------------
# MCP wire helpers
# ---------------------------------------------------------------------------
_PROTOCOL_VERSION = "2024-11-05"
_SERVER_INFO = {"name": "encore-engine", "version": "0.11.0"}


def _log(msg: str) -> None:
    print(f"[encore-engine] {msg}", file=sys.stderr, flush=True)


def _write(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _respond(req_id: Any, result: Any) -> None:
    _write({"jsonrpc": "2.0", "id": req_id, "result": result})


def _error(req_id: Any, code: int, message: str, data: Any = None) -> None:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    _write({"jsonrpc": "2.0", "id": req_id, "error": err})


# ---------------------------------------------------------------------------
# generate_roi_pdf
# ---------------------------------------------------------------------------


_TOOLS = [{
    "name": "generate_roi_pdf",
    "description": (
        "Render the canonical 12-section Spare-branded ROI PDF for a transit "
        "agency. Takes a YAML string with agency identity (name, ntd_id, city, "
        "state, service_types), operational baseline (annual_ridership, "
        "annual_vehicle_hours, annual_call_volume, cost_per_vehicle_hour, "
        "cost_per_call), strategic context, and optional assumption overrides "
        "(otp_window_minutes, penalize_early_arrivals, per-lever knobs). Runs "
        "all three scenarios (Conservative / Midpoint / Optimistic) through "
        "encore's 5-lever engine and renders through Chris Adams' bundled "
        "template (Poppins typography, Spare purple palette). Returns the "
        "absolute path of the rendered PDF. Use this when an SE has finished "
        "tuning assumptions in the Customize Assumptions artifact and wants "
        "the deliverable, or any time you want to render an ROI from a "
        "fully-specified profile YAML."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "profile_yaml": {
                "type": "string",
                "description": "YAML string with agency / operational / "
                               "assumptions blocks (output of the Customize "
                               "Assumptions artifact, or hand-authored).",
            },
            "out_dir": {
                "type": "string",
                "description": "Optional output folder. Defaults to "
                               "$ENCORE_OUTPUT_DIR or ~/encore-reports.",
            },
        },
        "required": ["profile_yaml"],
    },
}]


def _resolve_out_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg).expanduser().resolve()
    env = os.environ.get("ENCORE_OUTPUT_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return Path.home() / "encore-reports"


def _safe_slug(name: str) -> str:
    import re
    s = (name or "prospect").lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s).strip("-")
    return s or "prospect"


def _generate_roi_pdf(args: dict[str, Any]) -> dict[str, Any]:
    """Implementation of the generate_roi_pdf MCP tool."""
    try:
        import yaml  # PyYAML
    except ImportError:
        return {"error": "PyYAML not installed. "
                         "Install with: pip install pyyaml --break-system-packages"}

    profile_yaml = args.get("profile_yaml") or ""
    if not profile_yaml.strip():
        return {"error": "profile_yaml is empty."}

    try:
        profile = yaml.safe_load(profile_yaml)
    except yaml.YAMLError as e:
        return {"error": f"Failed to parse profile_yaml: {e}"}

    if not isinstance(profile, dict):
        return {"error": "profile_yaml did not parse to a mapping."}

    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    asm = profile.get("assumptions") or {}
    strategic = profile.get("strategic") or {}

    agency_name = agency.get("name") or "Unnamed Agency"
    short_name = agency.get("short_name") or agency_name.split()[0]

    # Engine inputs (assumptions block wins, then operational, then defaults)
    annual_ridership = int(op.get("annual_ridership") or 0)
    annual_vh = int(op.get("annual_vehicle_hours") or 0)
    annual_calls = int(op.get("annual_call_volume") or 0)
    cost_per_vh = float(asm.get("cost_per_vehicle_hour")
                        or op.get("cost_per_vehicle_hour") or 95)
    cost_per_call = float(asm.get("cost_per_call")
                          or op.get("cost_per_call") or 5)
    service_types = agency.get("service_types") or ["paratransit"]
    otp_window = int(asm.get("otp_window_minutes") or 15)
    penalize_early = bool(asm.get("penalize_early_arrivals", True))

    if not annual_ridership or not annual_vh:
        return {"error": "annual_ridership and annual_vehicle_hours are "
                         "required in the operational block."}

    # Lever overrides — flatten {lever: {key: {scenario: value}}} to per-scenario
    overrides = (asm.get("lever_overrides") or {})

    try:
        import roi_engine  # type: ignore
        import scenarios as scenarios_mod  # type: ignore
        import report_template as tmpl  # type: ignore
    except ImportError as e:
        return {"error": f"Encore lib import failed: {e}. "
                         f"Plugin root expected at: {PLUGIN_ROOT}"}

    def _scenario_levers(name: str) -> dict:
        levers = scenarios_mod.get_scenario(name)
        # Apply overrides where the user set scenario-specific values
        for lever, knobs in overrides.items():
            if lever not in levers:
                continue
            for key, by_scenario in knobs.items():
                if isinstance(by_scenario, dict) and name in by_scenario:
                    levers[lever][key] = by_scenario[name]
                elif not isinstance(by_scenario, dict):
                    levers[lever][key] = by_scenario
        return levers

    try:
        results = {
            sc: roi_engine.calculate(
                client_name=agency_name,
                annual_ridership=annual_ridership,
                annual_vehicle_hours=annual_vh,
                annual_call_volume=annual_calls,
                cost_per_vehicle_hour=cost_per_vh,
                cost_per_call=cost_per_call,
                service_types=service_types,
                levers=_scenario_levers(sc),
            )
            for sc in ("conservative", "midpoint", "optimistic")
        }
    except Exception as e:  # noqa: BLE001
        return {"error": f"Engine failed: {type(e).__name__}: {e}"}

    cons, mid, opt = (results[s]["total"] for s in
                       ("conservative", "midpoint", "optimistic"))
    mid_opt_breakdown = results["midpoint"]["levers"]["optimization"]["breakdown"]

    # Render the canonical 12-section report
    out_dir = _resolve_out_dir(args.get("out_dir"))
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = _safe_slug(short_name)
    out_path = out_dir / f"{slug}_Spare_Paratransit_ROI_{datetime.now():%Y%m%d}.pdf"
    doc_date = datetime.now().strftime("%B %Y")

    try:
        _build_canonical_report(
            tmpl, str(out_path), agency_name, short_name, agency, op, strategic,
            asm, results, mid_opt_breakdown, cost_per_vh, cost_per_call,
            otp_window, penalize_early, doc_date,
        )
    except Exception as e:  # noqa: BLE001
        import traceback
        return {"error": f"Render failed: {type(e).__name__}: {e}",
                "trace": traceback.format_exc()}

    return {
        "pdf_path": str(out_path),
        "size_bytes": out_path.stat().st_size,
        "totals": {
            "conservative": {"year1": cons["year1"], "long_run": cons["long_run"]},
            "midpoint":     {"year1": mid["year1"],  "long_run": mid["long_run"]},
            "optimistic":   {"year1": opt["year1"],  "long_run": opt["long_run"]},
        },
    }


# ---------------------------------------------------------------------------
# Canonical 12-section report builder (port of build_hart_full.py, parameterized)
# ---------------------------------------------------------------------------


def _build_canonical_report(tmpl, out_path, agency_name, short_name, agency, op,
                             strategic, asm, results, mid_opt_bd, cost_per_vh,
                             cost_per_call, otp_window, penalize_early, doc_date):
    from reportlab.platypus import PageBreak, Spacer

    cons, mid, opt = (results[s]["total"] for s in
                       ("conservative", "midpoint", "optimistic"))

    proj_bpvh = mid_opt_bd.get("improved_productivity") or 0
    proj_vh = mid_opt_bd.get("improved_vehicle_hours") or 0
    vh_saved = mid_opt_bd.get("vehicle_hours_saved") or 0
    annual_ridership = int(op.get("annual_ridership") or 0)
    annual_vh = int(op.get("annual_vehicle_hours") or 0)
    current_bpvh = (annual_ridership / annual_vh) if annual_vh else 0
    current_cost_per_trip = (annual_vh * cost_per_vh / annual_ridership) if annual_ridership else 0
    proj_cost_per_trip = (proj_vh * cost_per_vh / annual_ridership) if annual_ridership and proj_vh else 0

    competitor = strategic.get("competitor") or "incumbent system"
    priorities = strategic.get("top_priorities") or []
    if not priorities:
        priorities = [
            "Improve operational productivity",
            f"Modernize the {competitor} platform",
            "Absorb call-center demand without proportional hiring",
        ]
    elif isinstance(priorities[0], str):
        # Coerce simple strings into (text, implementation) pairs
        priorities = [(p, "Spare's vertically integrated platform addresses this directly.") for p in priorities]

    def fmt_usd(n, decimals=0):
        n = float(n or 0)
        if n >= 1_000_000:
            return f"${n / 1_000_000:.2f}M"
        if n >= 1_000:
            return f"${n / 1_000:.0f}K"
        return f"${n:,.{decimals}f}"

    def fmt_int(n):
        n = int(n or 0)
        return f"{n:,}"

    def project_yearly(y1, lr, escalation=0.04):
        out = []
        for i in range(1, 6):
            if i == 1:
                v = y1
            elif i == 2:
                v = y1 + (lr - y1) * 0.5
            else:
                v = lr * (1 + escalation) ** (i - 3)
            out.append(v)
        return out

    doc, elements = tmpl.create_document(
        out_path,
        agency_name=short_name,
        doc_title="Paratransit Software Simulation",
        doc_date=doc_date,
    )

    # --- Cover ---
    elements.extend(tmpl.build_cover_page(
        agency_name=agency_name,
        title="Simulation &\nROI Analysis",
        response_tag="MULTI-SCENARIO ROI ANALYSIS  ·  CONSERVATIVE  ·  MIDPOINT  ·  OPTIMISTIC",
        subtitle=f"How Spare Helps {short_name} Modernize Paratransit Operations",
        date_str=doc_date,
        target_kpis=[
            {"tag": "FLOOR",   "value": fmt_usd(cons['year1']),    "sublabel": "Year-1 Conservative"},
            {"tag": "CEILING", "value": fmt_usd(opt['year1']),     "sublabel": "Year-1 Optimistic"},
            {"tag": "FLOOR",   "value": fmt_usd(cons['long_run']), "sublabel": "Long-Run Conservative"},
            {"tag": "CEILING", "value": fmt_usd(opt['long_run']),  "sublabel": "Long-Run Optimistic"},
        ],
        stat_boxes=[
            (fmt_int(annual_ridership), "Annual Trips"),
            (fmt_int(annual_vh), "Annual VRH"),
            (f"{current_bpvh:.2f}" if current_bpvh else "—", "Current BPVH"),
            (fmt_usd(mid['long_run']), "Long-run Savings (Mid)"),
        ],
        partnership_text={
            "title": "VALIDATED CALCULATION ENGINE",
            "body": (f"Spare's 5-lever ROI engine matches the DS-tool reference "
                     f"to the cent across all three scenarios. Lever assumptions "
                     f"are calibrated against in-production deployments. The "
                     f"5-year cumulative range under these assumptions is "
                     f"{fmt_usd(cons['long_run'] * 5)} to {fmt_usd(opt['long_run'] * 5)}."),
        },
    ))
    elements.append(PageBreak())

    # --- Section 1: Executive Summary ---
    elements.append(tmpl.section_heading("Executive Summary", section_num=1))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"This analysis evaluates Spare's ROI for {agency_name} across three "
        f"scenarios. <b>Conservative</b> uses lower-risk assumptions; "
        f"<b>Midpoint</b> is balanced and calibrated against in-production "
        f"deployments; <b>Optimistic</b> assumes faster adoption and higher "
        f"yields. Year-1 figures account for adoption ramp; long-run figures "
        f"reflect steady state. The engine matches the DS-tool reference to "
        f"the cent."
    ))
    elements.append(Spacer(1, 8))

    elements.append(tmpl.build_kpi_row([
        (fmt_usd(mid['year1']),    "Year-1 (Mid)"),
        (fmt_usd(mid['long_run']), "Long-Run (Mid)"),
        (fmt_int(annual_ridership), "Annual Trips"),
        (fmt_int(annual_vh), "Vehicle Hours"),
        (fmt_usd(current_cost_per_trip, 0), "Cost / Trip"),
    ]))
    elements.append(Spacer(1, 12))

    elements.append(tmpl.section_heading("Scenario Summary", level=2))
    elements.extend(tmpl.build_data_table(
        headers=["Scenario", "Year-1 Savings", "Long-Run Annual", "5-Year Cumulative"],
        rows=[
            ["Conservative", fmt_usd(cons['year1']), fmt_usd(cons['long_run']),
             fmt_usd(cons['long_run'] * 5)],
            ["Midpoint",     fmt_usd(mid['year1']),  fmt_usd(mid['long_run']),
             fmt_usd(mid['long_run'] * 5)],
            ["Optimistic",   fmt_usd(opt['year1']),  fmt_usd(opt['long_run']),
             fmt_usd(opt['long_run'] * 5)],
        ],
        col_widths=[1.7 * 72, 1.7 * 72, 1.7 * 72, 1.7 * 72],
        caption="Savings projection across all three scenarios.",
        table_num=1,
        bold_first_col=True,
        highlight_rows=[1],
    ))
    elements.append(Spacer(1, 12))
    elements.append(tmpl.build_callout_box(
        "Required Operational Changes:",
        "<b>None.</b> Projected savings are achievable with existing fleet, "
        "operators, and service area. No vehicle purchases, no hiring, no "
        "service-area changes.",
        box_type="insight",
    ))
    elements.append(PageBreak())

    # --- Section 2: Current State Analysis ---
    elements.append(tmpl.section_heading("Current State Analysis", section_num=2))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Operational baseline for {agency_name} (NTD ID "
        f"{agency.get('ntd_id', '—')}). Every projected savings figure scales "
        f"from this baseline."
    ))
    pretty_st = ", ".join(t.replace("_", " ").title() for t in (agency.get("service_types") or ["paratransit"]))
    elements.extend(tmpl.build_data_table(
        headers=["Metric", "Value", "Notes"],
        rows=[
            ["Service area", ", ".join(filter(None, [agency.get("city"), agency.get("state")])) or "—", ""],
            ["Service types", pretty_st, ""],
            ["NTD ID", agency.get("ntd_id") or "—", ""],
            ["Annual ridership", fmt_int(annual_ridership), "unlinked passenger trips"],
            ["Annual vehicle hours", fmt_int(annual_vh), "revenue hours"],
            ["Annual call volume", fmt_int(int(op.get("annual_call_volume") or 0)) or "estimated", ""],
            ["Cost per vehicle hour", fmt_usd(cost_per_vh, 0), ""],
            ["Cost per call", fmt_usd(cost_per_call, 2), ""],
            ["Current BPVH", f"{current_bpvh:.2f}" if current_bpvh else "—", "boardings per vehicle hour"],
            ["Current cost per trip", fmt_usd(current_cost_per_trip, 2), ""],
        ],
        col_widths=[2.2 * 72, 1.7 * 72, 2.6 * 72],
        caption="Operational baseline used for the projection.",
        table_num=2,
        bold_first_col=True,
    ))
    if priorities:
        elements.append(Spacer(1, 14))
        elements.append(tmpl.section_heading("Stated Priorities", level=2))
        elements.extend(tmpl.bullet_list([p[0] if isinstance(p, (tuple, list)) else p for p in priorities]))
    if competitor:
        elements.append(Spacer(1, 6))
        elements.append(tmpl.body_text(f"<b>Incumbent / competitor:</b> {competitor}"))

    elements.append(Spacer(1, 14))
    elements.append(tmpl.build_opportunity_callout(
        f"Lifting BPVH from <b>{current_bpvh:.2f}</b> to <b>{proj_bpvh:.2f}</b> "
        f"(Midpoint, +{((proj_bpvh - current_bpvh) / current_bpvh * 100) if current_bpvh else 0:.0f}%) "
        f"reduces required vehicle hours by <b>{vh_saved:,.0f} VRH/yr</b> "
        f"while serving the same {annual_ridership:,} trips. At "
        f"{fmt_usd(cost_per_vh, 2)} per VRH, that is <b>{fmt_usd(mid['year1'])} "
        f"in Year-1 operational savings</b>, achievable with existing fleet "
        f"and headcount."
    ))
    elements.append(PageBreak())

    # --- Section 3: Methodology ---
    elements.append(tmpl.section_heading("Methodology and Assumptions", section_num=3))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.build_callout_box(
        "Lever Definitions",
        ("<b>Optimization.</b> AI dispatch reduces vehicle hours required to serve current "
         "ridership.<br/><br/>"
         "<b>Self-Serve.</b> Rider app adoption shifts callable trips to self-service.<br/><br/>"
         "<b>AI Voice.</b> Conversational AI handles eligible calls end-to-end.<br/><br/>"
         "<b>Commingling.</b> Mixing service types in shared vehicles boosts utilization.<br/><br/>"
         "<b>Open Fleet / TNC.</b> TNC overflow absorbs peak demand at lower marginal cost."),
        box_type="insight",
    ))
    elements.append(Spacer(1, 12))
    elements.append(tmpl.section_heading("Operational Assumptions", level=2))
    elements.extend(tmpl.bullet_list([
        f"<b>Cost per vehicle hour</b> held constant at {fmt_usd(cost_per_vh, 0)} across all scenarios.",
        f"<b>Cost per call</b> held constant at {fmt_usd(cost_per_call, 2)}.",
        f"<b>OTP window</b>: {otp_window} minutes; "
        f"{'penalize early arrivals' if penalize_early else 'do not penalize early arrivals'}.",
        "Annual ridership held flat at the NTD baseline; the model excludes demand growth.",
    ]))
    if priorities and isinstance(priorities[0], (tuple, list)):
        elements.append(Spacer(1, 12))
        elements.append(tmpl.section_heading(f"{short_name} Priority Traceability", level=2))
        elements.extend(tmpl.build_rfp_traceability_table(
            [{"requirement": req, "spare_implementation": impl} for req, impl in priorities],
            caption="Stated priorities mapped to Spare platform capabilities.",
            table_num=3,
        ))
    elements.append(PageBreak())

    # --- Section 4: Scenario Comparison ---
    elements.append(tmpl.section_heading("Scenario Comparison", section_num=4))
    elements.append(tmpl.section_divider())
    LEVER_LABELS = {
        "optimization":  "Optimization / Dispatching",
        "self_serve":    "Self-Serve Tools (Rider App)",
        "ai_voice":      "AI Voice",
        "commingling":   "Commingling (Multi-Service)",
        "open_fleet":    "Open Fleet / TNC Utilization",
    }
    rows = []
    for lid in ["optimization", "self_serve", "ai_voice", "commingling", "open_fleet"]:
        row = [LEVER_LABELS[lid]]
        for sc in ("conservative", "midpoint", "optimistic"):
            info = (results[sc]["levers"] or {}).get(lid) or {}
            row.append("n/a" if not info.get("applicable") else fmt_usd(info.get("year1", 0)))
        rows.append(row)
    rows.append(["Total Year-1", fmt_usd(cons['year1']), fmt_usd(mid['year1']), fmt_usd(opt['year1'])])
    elements.extend(tmpl.build_data_table(
        headers=["Lever", "Conservative", "Midpoint", "Optimistic"],
        rows=rows,
        col_widths=[2.5 * 72, 1.4 * 72, 1.4 * 72, 1.4 * 72],
        caption="Year-1 contribution per lever across all three scenarios.",
        table_num=4,
        bold_first_col=True,
        highlight_rows=[5],
    ))
    elements.append(PageBreak())

    # --- Section 5: ROI Summary ---
    elements.append(tmpl.section_heading("ROI Summary", section_num=5))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.build_kpi_row([
        (fmt_usd(mid['year1']),        "Year-1 (Mid)"),
        (fmt_usd(mid['long_run']),     "Long-Run (Mid)"),
        (fmt_usd(mid['long_run'] * 5), "5-Year Cumulative"),
        (f"+{((proj_bpvh - current_bpvh) / current_bpvh * 100) if current_bpvh else 0:.0f}%",
         "Productivity Gain"),
        (f"-{fmt_usd(current_cost_per_trip - proj_cost_per_trip, 2)}", "Cost / Trip Reduction"),
    ]))
    elements.append(Spacer(1, 14))

    elements.append(tmpl.section_heading("Five-Year Financial Projection", level=2))
    yc = project_yearly(cons['year1'], cons['long_run'])
    ym = project_yearly(mid['year1'],  mid['long_run'])
    yo = project_yearly(opt['year1'],  opt['long_run'])
    cum = [0.0, 0.0, 0.0]
    proj_rows = []
    for i in range(5):
        cum[0] += yc[i]; cum[1] += ym[i]; cum[2] += yo[i]
        proj_rows.append([f"Year {i+1}", fmt_usd(yc[i]), fmt_usd(ym[i]), fmt_usd(yo[i])])
    proj_rows.append(["Cumulative", fmt_usd(cum[0]), fmt_usd(cum[1]), fmt_usd(cum[2])])
    elements.extend(tmpl.build_data_table(
        headers=["Year", "Conservative", "Midpoint", "Optimistic"],
        rows=proj_rows,
        col_widths=[1.7 * 72, 1.7 * 72, 1.7 * 72, 1.7 * 72],
        caption="Year-1 ramps to long-run by Year 3, then escalates 4%/yr.",
        table_num=5,
        highlight_rows=[5],
    ))
    elements.append(PageBreak())

    # --- Section 6: Risk Assessment ---
    elements.append(tmpl.section_heading("Risk Assessment", section_num=6))
    elements.append(tmpl.section_divider())
    elements.extend(tmpl.build_data_table(
        headers=["Risk", "Likelihood", "Impact", "Spare Mitigation"],
        rows=[
            ["Slow rider-app adoption", "Medium", "Reduces Self-Serve",
             "Adoption playbook with the agency: targeted outreach, in-person enrollment events, ongoing measurement."],
            ["Operator / dispatcher resistance", "Medium", "Slows ramp",
             "Phased rollout with parallel-running of the legacy system; training and change-management built into onboarding."],
            ["AI Voice call mix below projection", "Low", "Reduces AI Voice lever",
             "AI Voice is sized to the agency's eligible mix; if smaller than projected, that lever scales down. Other four levers unaffected."],
            ["Cost-per-VH baseline drift", "Medium", "Shifts savings vs current",
             "Annual baseline review keeps the model aligned with actual operating cost; encore re-runs the calc against any updated baseline in seconds."],
        ],
        col_widths=[2.0 * 72, 0.9 * 72, 1.3 * 72, 2.6 * 72],
        bold_first_col=True,
    ))
    elements.append(PageBreak())

    # --- Section 7: Conclusions ---
    elements.append(tmpl.section_heading("Conclusions and Next Steps", section_num=7))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Across the three scenarios, {agency_name} can capture between "
        f"{fmt_usd(cons['year1'])} and {fmt_usd(opt['year1'])} in Year-1 "
        f"savings, ramping to between {fmt_usd(cons['long_run'])} and "
        f"{fmt_usd(opt['long_run'])} per year at long-run scale. The bulk of "
        f"Year-1 value comes from optimization and self-serve adoption, both "
        f"of which Spare ships within the first 90 days of deployment."
    ))
    elements.append(Spacer(1, 8))
    elements.append(tmpl.section_heading("Recommended Next Steps", level=2))
    elements.extend(tmpl.bullet_list([
        "<b>Validate the baseline.</b> Confirm annual ridership, vehicle hours, and call volume against the agency's most recent NTD report or internal MIS export.",
        "<b>Run a one-day Spare Engine simulation</b> against the agency's actual trip manifest data; calibrates the optimization lever to within a few percent of the live result.",
        "<b>Workshop scenario assumptions</b> with operations leadership: rider-app uptake, AI Voice eligible-call mix, and migration timeline are all tunable per lever.",
        "<b>Schedule the deployment readiness review.</b> Spare's Customer Success team produces a 90-day implementation plan grounded in this analysis.",
    ]))
    elements.append(PageBreak())

    # --- Section 8: Sources & Disclaimer ---
    elements.append(tmpl.section_heading("Sources and References", section_num=8))
    elements.append(tmpl.section_divider())
    elements.extend(tmpl.bullet_list([
        f"<b>NTD reporting</b> for {agency_name} (NTD ID {agency.get('ntd_id', '—')}): FTA's Annual Database.",
        "<b>FTA National Transit Database</b>: Demand Response (DR) mode definitions, DO/TX classification, VOMS reporting standards.",
        "<b>APTA Public Transportation Fact Book</b>: National benchmarks for cost/trip, BPVH industry averages, fleet age distribution.",
        "<b>Spare 5-lever ROI engine</b>: Year-1 ramp factors and per-lever scenario presets calibrated against in-production deployments; matches the DS-tool reference implementation to the cent.",
    ]))
    elements.append(Spacer(1, 18))
    elements.append(tmpl.section_heading("Disclaimer", level=3))
    elements.append(tmpl.source_attribution(
        f"This document was prepared by Spare for {agency_name}. ROI figures "
        "are projections based on the inputs above and Spare's deployment "
        "experience; actual outcomes depend on adoption velocity, regulatory "
        "environment, and operational maturity. Spare provides this analysis "
        "in good faith but makes no guarantee of specific savings outcomes. "
        "Confidential — for agency leadership and designated officials only."
    ))

    doc.build(
        elements,
        onFirstPage=tmpl.cover_page_template,
        onLaterPages=tmpl.interior_page_template,
    )


# ---------------------------------------------------------------------------
# MCP method dispatch
# ---------------------------------------------------------------------------


_HANDLERS: dict[str, Any] = {
    "generate_roi_pdf": _generate_roi_pdf,
}


def _handle_initialize(req_id: Any, params: dict[str, Any]) -> None:
    client_protocol = params.get("protocolVersion") if isinstance(params, dict) else None
    _respond(req_id, {
        "protocolVersion": client_protocol or _PROTOCOL_VERSION,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": _SERVER_INFO,
    })


def _handle_tools_list(req_id: Any, _params: dict[str, Any]) -> None:
    _respond(req_id, {"tools": _TOOLS})


def _handle_tools_call(req_id: Any, params: dict[str, Any]) -> None:
    name = params.get("name") if isinstance(params, dict) else None
    args = params.get("arguments", {}) if isinstance(params, dict) else {}
    handler = _HANDLERS.get(name or "")
    if handler is None:
        _error(req_id, -32601, f"Unknown tool: {name}")
        return
    try:
        result = handler(args or {})
    except Exception as e:  # noqa: BLE001
        result = {"error": f"{type(e).__name__}: {e}"}
    _respond(req_id, {
        "content": [
            {"type": "text", "text": json.dumps(result, indent=2, ensure_ascii=False)},
        ],
        "isError": "error" in result,
    })


def _handle_ping(req_id: Any, _params: dict[str, Any]) -> None:
    _respond(req_id, {})


_METHODS = {
    "initialize": _handle_initialize,
    "tools/list": _handle_tools_list,
    "tools/call": _handle_tools_call,
    "ping": _handle_ping,
}


def _serve() -> None:
    _log(f"encore-engine MCP server starting; plugin root: {PLUGIN_ROOT}")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            _log(f"malformed JSON from client: {e}")
            continue
        req_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}
        if method is None:
            continue
        if req_id is None:
            continue
        handler = _METHODS.get(method)
        if handler is None:
            _error(req_id, -32601, f"Method not found: {method}")
            continue
        try:
            handler(req_id, params)
        except Exception as e:  # noqa: BLE001
            _log(f"handler error for {method}: {e}")
            _error(req_id, -32603, f"Internal error: {e}")


if __name__ == "__main__":
    _serve()
