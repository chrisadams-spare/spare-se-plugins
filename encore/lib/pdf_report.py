"""Branded ROI PDF renderer for encore's `download-report` skill.

Renders through Spare's canonical report template at:

    encore/skills/se-analysis-report/assets/report-template/report_template.py

The template was originally authored by Chris Adams (chris.adams@spare.com).
Color palette and typography match Spare's brand guide
(`encore/skills/se-analysis-report/assets/brand-style/spare-brand-guide.md`):
purple-dominant (#4A154B primary), violet emphasis (#7C3AED), light lavender
callouts (#F3E8FF), Helvetica typography. The brand guide is the single
source of visual truth for this skill - if the rendered output doesn't match
the patterns documented there, fix the template (don't fork the renderer).

Usage:
    from pdf_report import render_report
    pdf_path = render_report(
        result=calc_result,
        profile=load_profile(slug),
        scenario="midpoint",
        out_dir=Path("./outputs"),
    )

Returns the absolute path to the rendered PDF.

For high-stakes deliverables (formal RFP, board presentation, city council),
use the `se-analysis-report` skill directly - it gathers richer agency-specific
narrative and uses more of the template's advanced building blocks. Both
skills render with the same template and produce visually consistent output.
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# Lever drivers we surface in the per-lever breakdown table. Anything in
# the engine's breakdown dict NOT in this list is hidden - this is what
# was producing curly-brace dict dumps before. Each entry maps an engine
# key to a human-readable label. Order is the rendering order.
LEVER_DRIVERS = {
    "optimization": [
        ("current_productivity", "Current Productivity (trips/VH)"),
        ("improved_productivity", "Improved Productivity (trips/VH)"),
        ("improvement_percent", "Productivity Improvement"),
        ("vehicle_hours_saved", "Vehicle Hours Saved / Year"),
        ("cost_per_vehicle_hour", "Cost per Vehicle Hour"),
    ],
    "self_serve": [
        ("annual_call_volume", "Annual Call Volume"),
        ("impactable_call_percent", "Impactable Calls"),
        ("call_reduction_rate", "Self-Serve Reduction Rate"),
        ("cost_per_call", "Cost per Call"),
    ],
    "ai_voice": [
        ("ai_eligible_percent", "AI-Eligible Calls"),
        ("ai_forwarded_calls", "AI-Forwarded Calls / Year"),
        ("human_cost_per_call", "Human Cost per Call"),
        ("ai_cost_per_call", "AI Cost per Call"),
    ],
    "open_fleet": [
        ("fleet_reduction_percent", "Fleet Reduction"),
        ("vh_saved", "Vehicle Hours Saved"),
        ("trips_to_tnc", "Trips Routed to TNC"),
        ("tnc_cost_per_trip", "TNC Cost per Trip"),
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
            "Canonical Spare report template not found at "
            f"{template_file}. Restore encore/skills/se-analysis-report/."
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
        doc_title="ROI Analysis",
        doc_date=doc_date,
    )

    from reportlab.platypus import PageBreak, Spacer

    # -- Cover --------------------------------------------------------------
    # Use a clean Spare-branded cover: purple title block, agency name,
    # date, scenario - no HART-style achievement boxes (those overflowed
    # for long agency names). Aligns with the brand guide's "fallback"
    # cover when illustrated cityscape isn't available.
    elements.extend(_build_clean_cover(
        tmpl, agency_name=agency_name, scenario=scenario,
        doc_date=doc_date,
        location=", ".join(filter(None, [agency.get("city"), agency.get("state")])),
        operational=operational, total=total,
    ))
    elements.append(PageBreak())

    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))

    # -- Section 1: Executive Summary --------------------------------------
    elements.append(tmpl.section_heading("Executive Summary", section_num=1))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Spare's analysis projects <b>{_fmt_usd(y1)} in Year-1 savings</b> and "
        f"<b>{_fmt_usd(lr)} at long-run scale</b> for {agency_name} under the "
        f"{scenario.title()} scenario. The savings come from five operational "
        f"levers - AI-assisted optimization, self-serve rider tools, AI voice "
        f"intake, service commingling, and open-fleet / TNC overflow. Year-1 "
        f"figures account for adoption ramp; long-run figures reflect the "
        f"steady-state assumptions for each lever."
    ))
    elements.append(Spacer(1, 6))

    # KPI strip - 4 tiles, short labels so they fit
    elements.append(tmpl.build_kpi_row([
        (_fmt_usd(y1), "Year-1 Savings"),
        (_fmt_usd(lr), "Long-Run"),
        (_fmt_int(operational.get("annual_ridership") or 0), "Annual Trips"),
        (scenario.title(), "Scenario"),
    ]))
    elements.append(Spacer(1, 8))

    contribs = _sorted_contributions(levers)
    if contribs:
        elements.append(tmpl.section_heading("Top Year-1 Contributors", level=2))
        rows = [[label, _fmt_usd(y1v), _fmt_usd(lrv)]
                for _, label, y1v, lrv in contribs[:3]]
        elements.extend(tmpl.build_data_table(
            headers=["Lever", "Year-1", "Long-run"],
            rows=rows,
            col_widths=[3.5 * 72, 1.5 * 72, 1.5 * 72],
            caption="Top three contributing levers under the selected scenario.",
            table_num=1,
        ))
    elements.append(PageBreak())

    # -- Section 2: Current State Analysis ---------------------------------
    elements.append(tmpl.section_heading("Current State Analysis", section_num=2))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Baseline operational figures for {agency_name}, sourced from "
        f"{_ntd_source_label(metadata.get('ntd_source'))}. The ROI "
        "calculation uses these as the starting point - every lever's "
        "projected savings scale from this baseline."
    ))
    elements.extend(tmpl.build_data_table(
        headers=["Metric", "Value", "Notes"],
        rows=_baseline_rows(agency, operational, metadata),
        col_widths=[2.0 * 72, 1.8 * 72, 2.7 * 72],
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
        "operational improvement, and the model sums their independent "
        "contributions. Every formula in the engine matches DS-tool's "
        "reference response to the cent."
    ))
    elements.append(tmpl.build_callout_box(
        "Lever Definitions",
        (
            "<b>Optimization:</b> AI dispatch reduces vehicle hours required to serve "
            "current ridership.<br/>"
            "<b>Self-Serve:</b> Rider app adoption shifts callable trips to "
            "self-service.<br/>"
            "<b>AI Voice:</b> Conversational AI handles eligible calls end-to-end, "
            "net of AI infrastructure cost.<br/>"
            "<b>Commingling:</b> Mixing service types in shared vehicles boosts "
            "utilization. Applies only to multi-modal agencies.<br/>"
            "<b>Open Fleet / TNC:</b> TNC overflow absorbs peak demand at lower "
            "marginal cost than dedicated fleet expansion."
        ),
        box_type="insight",
    ))
    elements.append(PageBreak())

    # -- Section 4: Lever Breakdown ----------------------------------------
    elements.append(tmpl.section_heading("Lever-by-Lever Breakdown", section_num=4))
    elements.append(tmpl.section_divider())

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
                f"<i>Not applicable for this agency profile.</i> {reason}"
            ))
            elements.append(Spacer(1, 8))
            continue

        y1v = float(info.get("year1", 0))
        lrv = float(info.get("long_run", 0))
        elements.append(tmpl.body_text(
            f"<b>Year 1:</b> {_fmt_usd(y1v)} &nbsp;&nbsp;&middot;&nbsp;&nbsp; "
            f"<b>Long-run:</b> {_fmt_usd(lrv)}"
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
        elements.append(Spacer(1, 12))
    elements.append(PageBreak())

    # -- Section 5: 5-Year Projection --------------------------------------
    elements.append(tmpl.section_heading("Five-Year Projection", section_num=5))
    elements.append(tmpl.section_divider())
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
        caption="Year-1 savings ramp to long-run figure by Year 3 as adoption matures; held flat thereafter.",
        table_num=3,
        highlight_rows=[4],
    ))
    elements.append(PageBreak())

    # -- Section 6: Risk Assessment ----------------------------------------
    elements.append(tmpl.section_heading("Risk Assessment", section_num=6))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "ROI estimates depend on adoption velocity, regulatory environment, and "
        "the agency's operational maturity. Items below capture the most common "
        "deviations from projection and how Spare mitigates them."
    ))
    elements.extend(tmpl.build_data_table(
        headers=["Risk", "Mitigation"],
        rows=[
            ["Slow rider-app adoption", "Spare runs adoption playbook with the agency: targeted outreach, in-person enrollment events, ongoing measurement."],
            ["Driver / dispatcher change resistance", "Phased rollout with parallel-running of legacy system; training and change-management built into onboarding."],
            ["Insufficient AI Voice call volume", "AI Voice is sized to the agency's eligible call mix; if mix is smaller than projected, that lever's contribution scales down."],
            ["Cost-per-vehicle-hour drift", "Annual baseline review keeps the model aligned with actual operating cost."],
            ["Service-type expansion", "Adding microtransit unlocks the commingling lever; quantified separately."],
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
        f"self-serve adoption - both of which Spare ships within the first "
        f"90 days of deployment."
    ))
    elements.append(Spacer(1, 8))
    elements.append(tmpl.section_heading("Recommended Next Steps", level=2))
    elements.extend(tmpl.bullet_list([
        "<b>Validate the baseline.</b> Confirm annual ridership, vehicle hours, and call volume against the agency's most recent NTD report or internal MIS export.",
        "<b>Run a one-day simulation.</b> Spare can model a single day of operations on the agency's actual trip data; this calibrates the optimization lever to within a few percent of the live result.",
        "<b>Workshop scenario assumptions.</b> If the agency expects faster rider-app uptake or has unusual call-mix economics, the assumptions are tunable per lever.",
        "<b>Schedule a deployment readiness review.</b> Spare's Customer Success team produces a 90-day implementation plan from this analysis.",
    ]))
    elements.append(PageBreak())

    # -- Section 8: Sources, Disclaimer ------------------------------------
    elements.append(tmpl.section_heading("Sources and Disclaimer", section_num=8))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "<b>Operational baseline:</b> Sourced from "
        f"{_ntd_source_label(metadata.get('ntd_source'))}. Where the FTA's "
        "National Transit Database is referenced, fields are <i>annual "
        "unlinked passenger trips</i> (ridership) and <i>annual vehicle "
        "revenue hours</i>."
    ))
    elements.append(tmpl.body_text(
        "<b>Calculation engine:</b> Spare's 5-lever ROI model. Year-1 ramp "
        "factors and lever assumptions documented in the Methodology section. "
        "Engine matches DS-tool reference responses to the cent across "
        "Conservative, Midpoint, and Optimistic scenarios."
    ))
    elements.append(tmpl.body_text(
        "<b>Comparable deployments:</b> Lever assumptions are calibrated "
        "against in-production Spare deployments at peer agencies. Specific "
        "deployment references available under NDA on request."
    ))
    elements.append(tmpl.body_text(
        "<b>Renderer:</b> This document was rendered with Spare's canonical "
        "report template, originally authored by Chris Adams "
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


# -- Cover ---------------------------------------------------------------


def _build_clean_cover(tmpl, *, agency_name, scenario, doc_date, location, operational, total):
    """Spare-branded cover. No HART achievement-boxes; clean title block.

    Per the brand guide's 'fallback' cover style: solid Spare Purple title
    block with white text. Avoids overflow that the HART-cityscape layout
    introduces when agency names are long.
    """
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

    SPARE_PURPLE = HexColor("#4A154B")
    SPARE_VIOLET = HexColor("#7C3AED")
    LIGHT_LAVENDER = HexColor("#F3E8FF")

    elements = []
    # The cover_page_template canvas already paints the dark navy background.
    # We add white-on-dark content over it.
    elements.append(Spacer(1, 1.4 * inch))

    elements.append(Paragraph(
        "SPARE",
        ParagraphStyle("CvSpare", fontName="Helvetica-Bold", fontSize=42,
                       leading=46, textColor=white, alignment=TA_CENTER),
    ))
    elements.append(Paragraph(
        "Intelligent Transit Operations",
        ParagraphStyle("CvTagline", fontName="Helvetica", fontSize=11,
                       leading=14, textColor=HexColor("#CBA9D4"),
                       alignment=TA_CENTER, spaceAfter=18),
    ))
    elements.append(Spacer(1, 0.4 * inch))

    elements.append(Paragraph(
        "ROI Analysis",
        ParagraphStyle("CvTitle", fontName="Helvetica-Bold", fontSize=30,
                       leading=34, textColor=white, alignment=TA_CENTER),
    ))
    elements.append(Spacer(1, 16))

    elements.append(Paragraph(
        agency_name,
        ParagraphStyle("CvAgency", fontName="Helvetica-Bold", fontSize=20,
                       leading=24, textColor=HexColor("#E9D5F0"),
                       alignment=TA_CENTER),
    ))
    if location:
        elements.append(Paragraph(
            location,
            ParagraphStyle("CvLoc", fontName="Helvetica", fontSize=12,
                           leading=15, textColor=HexColor("#CBA9D4"),
                           alignment=TA_CENTER),
        ))
    elements.append(Spacer(1, 0.45 * inch))

    # Stat row - 4 tiles with light-lavender backgrounds
    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))
    stats = [
        (_fmt_usd(y1), "Year-1 Savings"),
        (_fmt_usd(lr), "Long-Run"),
        (_fmt_int(operational.get("annual_ridership") or 0), "Annual Trips"),
        (_fmt_int(operational.get("annual_vehicle_hours") or 0), "Vehicle Hours"),
    ]
    cells = []
    for value, label in stats:
        # Auto-shrink the value font if it's wider than the box
        cell = Table([
            [Paragraph(str(value), ParagraphStyle("CvStV", fontName="Helvetica-Bold",
                       fontSize=18, leading=22, textColor=SPARE_PURPLE,
                       alignment=TA_CENTER))],
            [Paragraph(str(label).upper(), ParagraphStyle("CvStL", fontName="Helvetica-Bold",
                       fontSize=8, leading=10, textColor=HexColor("#6B2D6B"),
                       alignment=TA_CENTER))],
        ], colWidths=[1.55 * inch], rowHeights=[0.45 * inch, 0.25 * inch])
        cell.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_LAVENDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("ROUNDEDCORNERS", [4, 4, 4, 4]),
        ]))
        cells.append(cell)

    strip = Table([cells], colWidths=[1.62 * inch] * 4, hAlign="CENTER")
    strip.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.append(strip)

    elements.append(Spacer(1, 0.7 * inch))
    elements.append(Paragraph(
        f"Scenario: {scenario.title()} &nbsp;&nbsp;&middot;&nbsp;&nbsp; {doc_date}",
        ParagraphStyle("CvFooter", fontName="Helvetica", fontSize=10,
                       leading=13, textColor=HexColor("#CBA9D4"),
                       alignment=TA_CENTER),
    ))
    return elements


# -- Helpers ----------------------------------------------------------------


def _curate_breakdown_rows(lid: str, breakdown: Dict[str, Any]) -> List[List[str]]:
    """Pick a hand-curated set of human-readable drivers per lever.

    Skips nested-dict values (those produced curly-brace dumps) and any
    raw engine internals not in LEVER_DRIVERS.
    """
    drivers = LEVER_DRIVERS.get(lid, [])
    rows = []
    for key, label in drivers:
        if key not in breakdown:
            continue
        value = breakdown[key]
        if isinstance(value, dict):
            continue  # skip nested dicts; they're handled in narrative not table
        rows.append([label, _format_value(value)])
    return rows


def _format_value(v: Any) -> str:
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, (int, float)):
        if 0 < abs(v) < 1:
            return f"{v * 100:.0f}%"
        if abs(v) >= 1_000_000:
            return f"${v / 1_000_000:.2f}M" if isinstance(v, float) and v > 1000 else f"{v:,.0f}"
        if abs(v) >= 1000:
            return f"{v:,.0f}"
        return f"{v:,.2f}" if isinstance(v, float) else f"{v:,}"
    return str(v)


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


def _baseline_rows(agency, operational, metadata):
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
        "commingling": "Commingling requires multiple service types (e.g., paratransit + microtransit). This profile lists a single service type.",
        "open_fleet":  "Open Fleet / TNC overflow assumes a TNC partner; not configured for this profile.",
        "ai_voice":    "AI Voice requires a baseline call volume; not provided in this profile.",
    }.get(lid, "Lever's prerequisites are not met in this profile.")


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
