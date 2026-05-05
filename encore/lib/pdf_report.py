"""Branded ROI PDF renderer.

Produces a HART-style PDF locally with ReportLab, no DS-tool round-trip.
Visual reference: HART_Simulation_Report.pdf (Chris Adams' formatted output).

Sections (in order):
    1. Cover                   — agency, mission line, 4 metric tiles
    2. Executive Summary       — headline ROI numbers + scenario context
    3. Current State Analysis  — NTD baseline table
    4. Methodology             — how we got the numbers
    5. Lever Breakdown         — 5-lever cards w/ year-1, long-run, drivers
    6. 5-Year Projection       — cumulative savings table
    7. Risk Assessment         — caveats and dependencies
    8. Conclusions & Next Steps
    9. Sources & References
   10. Disclaimer

Use:

    from pdf_report import render_report
    out_path = render_report(
        result=calc_result,                 # roi_engine.calculate() output
        profile=load_profile(slug),         # full profile dict
        scenario="midpoint",
        out_dir=Path("./outputs"),
    )

Returns the absolute path to the written PDF.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

# ReportLab is optional at import time so the module can be inspected without it.
try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        BaseDocTemplate,
        Frame,
        PageBreak,
        PageTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        KeepTogether,
    )
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


# -- Brand palette -------------------------------------------------------------
# Approximate the HART report's colors. Spare's brand uses a deep navy +
# white + a single accent. Adjustable via env vars later if needed.

NAVY = "#0F1B2D"      # cover background, headers
INK = "#1F2937"       # body text
SUBTLE = "#6B7280"    # secondary text
ACCENT = "#3B82F6"    # KPI tile accent, callouts
HAIRLINE = "#E5E7EB"  # dividers, table grid
TILE_BG = "#F3F4F6"   # KPI tile background
SUCCESS = "#059669"   # positive deltas


# -- Public API ----------------------------------------------------------------


def render_report(
    *,
    result: Dict[str, Any],
    profile: Dict[str, Any],
    scenario: str = "midpoint",
    out_dir: Optional[Path] = None,
    filename: Optional[str] = None,
) -> Path:
    """Render the full ROI PDF and return its path.

    Raises RuntimeError if ReportLab isn't installed.
    """
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError(
            "ReportLab is required to render PDFs. Install with: "
            "pip install reportlab --break-system-packages"
        )

    out_dir = Path(out_dir) if out_dir else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)

    agency = (profile.get("agency") or {})
    agency_name = agency.get("name") or "Unnamed Agency"
    if not filename:
        slug = profile.get("_slug") or _safe_slug(agency_name)
        ts = datetime.now().strftime("%Y%m%d")
        filename = f"{slug}-roi-{scenario}-{ts}.pdf"
    out_path = out_dir / filename

    doc = BaseDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=f"{agency_name} — ROI Analysis",
        author="Spare Labs Inc.",
    )

    # Cover uses the full page (no header/footer). Inner pages have the
    # standard chrome.
    cover_frame = Frame(0, 0, letter[0], letter[1], id="cover", showBoundary=0,
                        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    body_frame = Frame(
        doc.leftMargin, doc.bottomMargin,
        doc.width, doc.height,
        id="body",
    )

    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[cover_frame], onPage=_draw_cover_chrome),
        PageTemplate(id="body", frames=[body_frame],
                     onPage=lambda c, d: _draw_body_chrome(c, d, agency_name)),
    ])

    story = []
    story.extend(_cover_section(profile, result, scenario))
    story.append(PageBreak())
    story.extend(_executive_summary(profile, result, scenario))
    story.append(PageBreak())
    story.extend(_current_state(profile))
    story.append(PageBreak())
    story.extend(_methodology(profile, scenario))
    story.append(PageBreak())
    story.extend(_lever_breakdown(result))
    story.append(PageBreak())
    story.extend(_five_year_projection(result))
    story.append(PageBreak())
    story.extend(_risk_assessment(profile))
    story.append(PageBreak())
    story.extend(_conclusions_and_next_steps(profile, result, scenario))
    story.append(PageBreak())
    story.extend(_sources_and_disclaimer(profile))

    doc.build(story)
    return out_path


# -- Cover page ---------------------------------------------------------------


def _cover_section(profile: Dict[str, Any], result: Dict[str, Any], scenario: str) -> List[Any]:
    """Cover: spare wordmark, agency name, mission tagline, 4 KPI tiles."""
    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    total = result.get("total") or {}

    name = agency.get("name") or "Unnamed Agency"
    location = ", ".join(filter(None, [agency.get("city"), agency.get("state")]))

    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))
    ridership = op.get("annual_ridership") or 0
    vh = op.get("annual_vehicle_hours") or 0

    styles = _styles()

    title_style = ParagraphStyle(
        "CoverTitle", parent=styles["Title"],
        textColor=colors.white, fontSize=32, leading=38, alignment=1,
        fontName="Helvetica-Bold", spaceAfter=12,
    )
    sub_style = ParagraphStyle(
        "CoverSub", parent=styles["Normal"],
        textColor=colors.HexColor("#CBD5E1"), fontSize=14, leading=18, alignment=1,
        fontName="Helvetica",
    )
    mission_style = ParagraphStyle(
        "CoverMission", parent=styles["Normal"],
        textColor=colors.white, fontSize=16, leading=22, alignment=1,
        fontName="Helvetica-Oblique", spaceBefore=20, spaceAfter=30,
    )

    flow: List[Any] = []
    flow.append(Spacer(1, 1.6 * inch))
    flow.append(Paragraph(name, title_style))
    if location:
        flow.append(Paragraph(location, sub_style))
    flow.append(Paragraph(
        f"How Spare can support {_short_name(name)} in unlocking ROI",
        mission_style,
    ))

    # 4 KPI tiles in a single row
    tiles_data = [[
        _tile("YEAR 1 SAVINGS", _fmt_usd(y1)),
        _tile("LONG-RUN SAVINGS", _fmt_usd(lr)),
        _tile("ANNUAL TRIPS", _fmt_int(ridership)),
        _tile("VEHICLE HOURS", _fmt_int(vh)),
    ]]
    tiles = Table(tiles_data, colWidths=[1.6 * inch] * 4, hAlign="CENTER")
    tiles.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    flow.append(tiles)

    flow.append(Spacer(1, 1.2 * inch))
    scenario_label = scenario.title()
    flow.append(Paragraph(
        f"Scenario: {scenario_label} &nbsp;&nbsp;|&nbsp;&nbsp; Generated {datetime.now().strftime('%B %d, %Y')}",
        ParagraphStyle("CoverFooter", parent=styles["Normal"],
                       textColor=colors.HexColor("#94A3B8"),
                       fontSize=10, alignment=1),
    ))
    return flow


def _tile(label: str, value: str) -> Table:
    """A single KPI tile for the cover row."""
    styles = _styles()
    cell = Table(
        [
            [Paragraph(label, ParagraphStyle("TileLabel", parent=styles["Normal"],
                       textColor=colors.HexColor("#94A3B8"),
                       fontSize=8, alignment=1, fontName="Helvetica-Bold"))],
            [Paragraph(value, ParagraphStyle("TileValue", parent=styles["Normal"],
                       textColor=colors.white, fontSize=18, leading=22, alignment=1,
                       fontName="Helvetica-Bold"))],
        ],
        colWidths=[1.5 * inch], rowHeights=[0.25 * inch, 0.5 * inch],
    )
    cell.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1E293B")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#334155")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return cell


# -- Body sections ------------------------------------------------------------


def _executive_summary(profile: Dict[str, Any], result: Dict[str, Any], scenario: str) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("1. Executive Summary"))

    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    total = result.get("total") or {}
    levers = result.get("levers") or {}

    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))
    cost_per_trip = _safe_div(
        (op.get("annual_vehicle_hours") or 0) * (op.get("cost_per_vehicle_hour") or 0),
        op.get("annual_ridership"),
    )

    flow.append(_p(
        f"Spare's analysis projects <b>{_fmt_usd(y1)} in Year-1 savings</b> "
        f"and <b>{_fmt_usd(lr)} at long-run scale</b> for {agency.get('name', 'this agency')} "
        f"under the {scenario.title()} scenario. The savings come from five operational "
        f"levers: AI-assisted optimization, self-serve rider tools, AI voice intake, "
        f"service commingling, and open-fleet/TNC overflow."
    ))

    # Hero stats row (5 tiles, HART-style)
    stats = [
        ("Year-1 Savings", _fmt_usd(y1)),
        ("Long-Run Savings", _fmt_usd(lr)),
        ("Annual Trips", _fmt_int(op.get("annual_ridership") or 0)),
        ("Cost Per Trip", f"${cost_per_trip:.2f}" if cost_per_trip else "n/a"),
        ("Scenario", scenario.title()),
    ]
    flow.append(Spacer(1, 6))
    flow.append(_kpi_strip(stats))
    flow.append(Spacer(1, 16))

    # Top-3 lever contributions
    contribs = []
    for lid, info in levers.items():
        if not info or not info.get("applicable"):
            continue
        contribs.append((lid, float(info.get("year1", 0)), float(info.get("long_run", 0))))
    contribs.sort(key=lambda x: x[1], reverse=True)

    if contribs:
        flow.append(_h3("Top Year-1 Contributors"))
        rows = [["Lever", "Year-1", "Long-run"]]
        for lid, y1v, lrv in contribs[:3]:
            rows.append([_lever_label(lid), _fmt_usd(y1v), _fmt_usd(lrv)])
        flow.append(_data_table(rows))

    flow.append(Spacer(1, 12))
    flow.append(_p(
        "Year-1 figures account for adoption ramp; long-run figures reflect "
        "the steady-state assumptions for each lever. See the Methodology "
        "section for the underlying assumptions and the Lever Breakdown for "
        "per-lever detail."
    ))
    return flow


def _current_state(profile: Dict[str, Any]) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("2. Current State Analysis"))

    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    meta = profile.get("metadata") or {}

    flow.append(_p(
        f"Baseline operational figures for {agency.get('name', 'this agency')}, "
        f"sourced from {_ntd_source_label(meta.get('ntd_source'))}. The ROI calculation "
        "uses these figures as the starting point — every lever's projected "
        "savings scale from this baseline."
    ))

    rows = [
        ["Metric", "Value", "Notes"],
        ["Service area", ", ".join(filter(None, [agency.get("city"), agency.get("state")])) or "—", ""],
        ["Service types", ", ".join(agency.get("service_types") or []) or "paratransit", ""],
        ["NTD ID", agency.get("ntd_id") or "(not in NTD)", ""],
        ["Annual ridership", _fmt_int(op.get("annual_ridership") or 0), "unlinked passenger trips"],
        ["Annual vehicle hours", _fmt_int(op.get("annual_vehicle_hours") or 0), "revenue hours"],
        ["Annual call volume", _fmt_int(op.get("annual_call_volume") or 0) if op.get("annual_call_volume") else "estimated", ""],
        ["Cost per vehicle hour", f"${op.get('cost_per_vehicle_hour') or 95}", ""],
        ["Cost per call", f"${op.get('cost_per_call') or 5}", ""],
    ]
    flow.append(_data_table(rows, col_widths=[2.0 * inch, 2.0 * inch, 2.5 * inch]))

    strategic = profile.get("strategic") or {}
    priorities = strategic.get("top_priorities") or []
    if priorities:
        flow.append(Spacer(1, 14))
        flow.append(_h3("Stated Priorities"))
        for pri in priorities:
            flow.append(_p(f"&bull; {pri}"))
    if strategic.get("competitor"):
        flow.append(Spacer(1, 6))
        flow.append(_p(f"<b>Incumbent / competitor:</b> {strategic['competitor']}"))

    return flow


def _methodology(profile: Dict[str, Any], scenario: str) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("3. Methodology & Assumptions"))

    flow.append(_p(
        f"This analysis applies the Spare 5-lever ROI model under the "
        f"<b>{scenario.title()}</b> scenario. Each lever isolates one operational "
        "improvement, and the model sums their independent contributions. "
        "Year-1 figures account for adoption ramp; long-run figures reflect "
        "steady state."
    ))

    flow.append(_h3("Scenario Assumptions"))
    rows = _scenario_assumptions_table(scenario)
    flow.append(_data_table(rows, col_widths=[2.5 * inch, 1.5 * inch, 2.5 * inch]))

    flow.append(Spacer(1, 14))
    flow.append(_h3("Calculation Approach"))
    flow.append(_p(
        "<b>1. Optimization &mdash;</b> AI dispatch reduces the vehicle hours required "
        "to serve current ridership. Savings = vehicle-hours saved &times; cost per "
        "vehicle hour. Year-1 captures 80% of the long-run gain (ramp factor)."
    ))
    flow.append(_p(
        "<b>2. Self-Serve &mdash;</b> Rider app adoption shifts callable trips to "
        "self-service. Savings = calls displaced &times; cost per call."
    ))
    flow.append(_p(
        "<b>3. AI Voice &mdash;</b> Conversational AI handles eligible calls end-to-end. "
        "Savings = (resolved-call cost delta) net of AI infrastructure cost."
    ))
    flow.append(_p(
        "<b>4. Commingling &mdash;</b> Mixing service types in shared vehicles boosts "
        "utilization. Applies only when the agency runs multiple service types."
    ))
    flow.append(_p(
        "<b>5. Open Fleet / TNC &mdash;</b> TNC overflow absorbs peak demand at lower "
        "marginal cost than expanding the dedicated fleet. Year-1 ramp 50%."
    ))
    return flow


def _lever_breakdown(result: Dict[str, Any]) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("4. Lever-by-Lever Breakdown"))

    levers = result.get("levers") or {}
    label_map = {
        "optimization":  "Optimization / Dispatching",
        "self_serve":    "Self-Serve Tools (Rider App)",
        "ai_voice":      "AI Voice",
        "commingling":   "Commingling (Multi-Service)",
        "open_fleet":    "Open Fleet / TNC Utilization",
    }

    for lid in ["optimization", "self_serve", "ai_voice", "commingling", "open_fleet"]:
        info = levers.get(lid) or {}
        applicable = bool(info.get("applicable"))
        flow.append(_h3(f"{label_map[lid]}"))
        if not applicable:
            flow.append(_p(
                f"<i>Not applicable for this agency profile.</i> "
                f"{_inapplicability_reason(lid)}"
            ))
            flow.append(Spacer(1, 8))
            continue

        y1v = float(info.get("year1", 0))
        lrv = float(info.get("long_run", 0))
        flow.append(_p(
            f"<b>Year 1:</b> {_fmt_usd(y1v)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Long-run:</b> {_fmt_usd(lrv)}"
        ))

        breakdown = info.get("breakdown") or {}
        if breakdown:
            rows = [["Driver", "Value"]]
            for k, v in breakdown.items():
                rows.append([_humanize_key(k), _format_breakdown_value(v)])
            flow.append(_data_table(rows, col_widths=[3.5 * inch, 3.0 * inch]))

        flow.append(Spacer(1, 12))

    return flow


def _five_year_projection(result: Dict[str, Any]) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("5. Five-Year Projection"))

    total = result.get("total") or {}
    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))

    # Linear ramp Y1 -> long-run by year 3, then flat. (Same shape DS uses.)
    yearly = []
    for i in range(1, 6):
        if i == 1:
            v = y1
        elif i == 2:
            v = y1 + (lr - y1) * 0.5
        else:
            v = lr
        yearly.append(v)
    cumulative = []
    running = 0.0
    for v in yearly:
        running += v
        cumulative.append(running)

    rows = [["Year", "Annual Savings", "Cumulative Savings"]]
    for i, (annual, cum) in enumerate(zip(yearly, cumulative), start=1):
        rows.append([f"Year {i}", _fmt_usd(annual), _fmt_usd(cum)])
    flow.append(_data_table(rows, col_widths=[1.5 * inch, 2.5 * inch, 2.5 * inch]))

    flow.append(Spacer(1, 12))
    flow.append(_p(
        "Projection assumes Year-1 savings ramp to the long-run figure by Year 3 "
        "as adoption matures. Held flat thereafter; the model does not project "
        "ridership growth into the savings figure."
    ))
    return flow


def _risk_assessment(profile: Dict[str, Any]) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("6. Risk Assessment"))

    flow.append(_p(
        "ROI estimates depend on adoption velocity, regulatory environment, "
        "and the agency's operational maturity. Items below capture the most "
        "common deviations from projection."
    ))

    rows = [["Risk", "Mitigation"]]
    rows.append([
        "Slow rider-app adoption",
        "Spare runs adoption playbook with the agency &mdash; targeted outreach, "
        "in-person enrollment events, ongoing measurement.",
    ])
    rows.append([
        "Driver / dispatcher change resistance",
        "Phased rollout with parallel-running of legacy system; training and "
        "change-management built into onboarding.",
    ])
    rows.append([
        "Insufficient AI Voice call volume",
        "AI Voice is sized to the agency's eligible call mix; if mix is "
        "smaller than projected, that lever's contribution scales down.",
    ])
    rows.append([
        "Cost-per-vehicle-hour drift",
        "Annual baseline review keeps the model aligned with actual operating cost.",
    ])
    rows.append([
        "Service-type expansion",
        "Adding microtransit unlocks the commingling lever; quantified separately.",
    ])
    flow.append(_data_table(rows, col_widths=[2.5 * inch, 4.0 * inch]))
    return flow


def _conclusions_and_next_steps(profile: Dict[str, Any], result: Dict[str, Any], scenario: str) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("7. Conclusions & Next Steps"))

    agency = profile.get("agency") or {}
    total = result.get("total") or {}
    y1 = float(total.get("year1", 0))
    lr = float(total.get("long_run", 0))

    flow.append(_p(
        f"Under the {scenario.title()} scenario, {agency.get('name', 'this agency')} "
        f"can capture {_fmt_usd(y1)} in Year-1 savings and {_fmt_usd(lr)} at "
        f"long-run scale. The bulk of Year-1 value comes from optimization and "
        f"self-serve adoption &mdash; both of which Spare ships within "
        f"the first 90 days of deployment."
    ))

    flow.append(_h3("Recommended Next Steps"))
    flow.append(_p(
        "<b>1. Validate the baseline.</b> Confirm annual ridership, vehicle "
        "hours, and call volume against the agency's most recent NTD report "
        "or internal MIS export."
    ))
    flow.append(_p(
        "<b>2. Run a one-day simulation.</b> Spare can model a single day of "
        "operations on the agency's actual trip data &mdash; this calibrates the "
        "optimization lever to within a few percent of the live result."
    ))
    flow.append(_p(
        "<b>3. Workshop scenario assumptions.</b> If the agency expects faster "
        "rider-app uptake or has unusual call-mix economics, the assumptions "
        "are tunable per-lever."
    ))
    flow.append(_p(
        "<b>4. Schedule a deployment readiness review.</b> Spare's Customer "
        "Success team produces a 90-day implementation plan from this analysis."
    ))
    return flow


def _sources_and_disclaimer(profile: Dict[str, Any]) -> List[Any]:
    flow: List[Any] = []
    flow.extend(_section_header("8. Sources & References"))

    meta = profile.get("metadata") or {}
    src = meta.get("ntd_source") or "manual"

    flow.append(_p(
        "<b>Operational baseline.</b> Sourced from "
        f"{_ntd_source_label(src)}. Where the FTA's National Transit Database "
        "is referenced, fields are <i>annual unlinked passenger trips</i> "
        "(ridership) and <i>annual vehicle revenue hours</i>."
    ))
    flow.append(_p(
        "<b>Calculation engine.</b> Spare's 5-lever ROI model, version 1.0. "
        "Year-1 ramp factors and lever assumptions documented in the "
        "Methodology section."
    ))
    flow.append(_p(
        "<b>Comparable deployments.</b> Lever assumptions are calibrated "
        "against in-production Spare deployments at peer agencies. Specific "
        "deployment references are available under NDA on request."
    ))

    flow.append(Spacer(1, 18))
    flow.extend(_section_header("Disclaimer", small=True))
    flow.append(_p(
        "<i>This analysis is a projection based on the inputs provided and "
        "Spare's deployment experience. Actual results depend on adoption "
        "velocity, regulatory environment, operational maturity, and other "
        "factors not all captured in this model. Spare provides this analysis "
        "in good faith but makes no guarantee of specific savings outcomes. "
        "Figures should be reviewed by the agency's finance and operations "
        "leadership before any procurement decision.</i>"
    ))
    flow.append(Spacer(1, 12))
    flow.append(_p(
        "<i>Spare Labs Inc. Confidential property. Generated "
        f"{datetime.now().strftime('%B %d, %Y')}.</i>"
    ))
    return flow


# -- Layout helpers -----------------------------------------------------------


def _styles():
    return getSampleStyleSheet()


def _section_header(text: str, *, small: bool = False) -> List[Any]:
    styles = _styles()
    sz = 14 if small else 18
    style = ParagraphStyle(
        f"H1_{sz}", parent=styles["Heading1"],
        fontName="Helvetica-Bold", fontSize=sz, leading=sz + 4,
        textColor=colors.HexColor(NAVY),
        spaceBefore=2, spaceAfter=10,
    )
    return [Paragraph(text, style)]


def _h3(text: str) -> Paragraph:
    styles = _styles()
    style = ParagraphStyle(
        "H3", parent=styles["Heading3"],
        fontName="Helvetica-Bold", fontSize=12, leading=15,
        textColor=colors.HexColor(NAVY),
        spaceBefore=10, spaceAfter=6,
    )
    return Paragraph(text, style)


def _p(text: str) -> Paragraph:
    styles = _styles()
    style = ParagraphStyle(
        "Body", parent=styles["BodyText"],
        fontName="Helvetica", fontSize=10, leading=14,
        textColor=colors.HexColor(INK),
        spaceAfter=6,
    )
    return Paragraph(text, style)


def _data_table(rows: List[List[Any]], col_widths: Optional[List[float]] = None) -> Table:
    """A grid table with HART-style borders: navy header, hairline body grid."""
    n_cols = len(rows[0]) if rows else 0
    if col_widths is None:
        col_widths = [6.5 * inch / n_cols] * n_cols

    # Wrap any plain strings in Paragraphs so they wrap properly
    styled_rows = []
    body_style = ParagraphStyle(
        "TableBody", fontName="Helvetica", fontSize=9, leading=12,
        textColor=colors.HexColor(INK),
    )
    head_style = ParagraphStyle(
        "TableHead", fontName="Helvetica-Bold", fontSize=9, leading=12,
        textColor=colors.white,
    )
    for i, row in enumerate(rows):
        new_row = []
        for cell in row:
            if isinstance(cell, str):
                new_row.append(Paragraph(cell, head_style if i == 0 else body_style))
            else:
                new_row.append(cell)
        styled_rows.append(new_row)

    t = Table(styled_rows, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(HAIRLINE)),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor(HAIRLINE)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
            [colors.white, colors.HexColor("#F9FAFB")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def _kpi_strip(stats: List[Tuple[str, str]]) -> Table:
    """Horizontal strip of small KPI cells used inside body sections."""
    styles = _styles()
    cells = []
    for label, value in stats:
        inner = Table(
            [
                [Paragraph(value, ParagraphStyle("KpiV", fontName="Helvetica-Bold",
                          fontSize=14, leading=16,
                          textColor=colors.HexColor(NAVY), alignment=1))],
                [Paragraph(label.upper(), ParagraphStyle("KpiL", fontName="Helvetica",
                          fontSize=7, leading=9,
                          textColor=colors.HexColor(SUBTLE), alignment=1))],
            ],
            colWidths=[1.25 * inch], rowHeights=[0.4 * inch, 0.2 * inch],
        )
        inner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(TILE_BG)),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(HAIRLINE)),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ]))
        cells.append(inner)
    strip = Table([cells], colWidths=[1.3 * inch] * len(cells), hAlign="LEFT")
    strip.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    return strip


# -- Page chrome (header / footer) --------------------------------------------


def _draw_cover_chrome(canvas, doc):
    """Cover page: full-bleed navy background + spare wordmark."""
    canvas.saveState()
    canvas.setFillColor(colors.HexColor(NAVY))
    canvas.rect(0, 0, doc.pagesize[0], doc.pagesize[1], stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 14)
    canvas.drawString(0.75 * inch, doc.pagesize[1] - 0.6 * inch, "spare")
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor("#94A3B8"))
    canvas.drawRightString(
        doc.pagesize[0] - 0.75 * inch,
        doc.pagesize[1] - 0.6 * inch,
        "ROI Analysis",
    )
    canvas.drawCentredString(
        doc.pagesize[0] / 2,
        0.4 * inch,
        "SPARE LABS INC. | CONFIDENTIAL PROPERTY",
    )
    canvas.restoreState()


def _draw_body_chrome(canvas, doc, agency_name: str):
    """Body pages: top wordmark + agency name, footer page #."""
    canvas.saveState()
    # Top
    canvas.setFillColor(colors.HexColor(NAVY))
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(0.75 * inch, doc.pagesize[1] - 0.5 * inch, "spare")
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor(SUBTLE))
    canvas.drawRightString(
        doc.pagesize[0] - 0.75 * inch,
        doc.pagesize[1] - 0.5 * inch,
        f"{agency_name} | ROI Analysis",
    )
    # Hairline under the header
    canvas.setStrokeColor(colors.HexColor(HAIRLINE))
    canvas.setLineWidth(0.5)
    canvas.line(0.75 * inch, doc.pagesize[1] - 0.6 * inch,
                doc.pagesize[0] - 0.75 * inch, doc.pagesize[1] - 0.6 * inch)
    # Footer
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor(SUBTLE))
    canvas.drawString(0.75 * inch, 0.5 * inch, "SPARE LABS INC. | CONFIDENTIAL PROPERTY")
    canvas.drawRightString(
        doc.pagesize[0] - 0.75 * inch,
        0.5 * inch,
        f"Page {doc.page}",
    )
    canvas.restoreState()


# -- Formatting --------------------------------------------------------------


def _fmt_usd(n: float) -> str:
    if n >= 1_000_000:
        return f"${n / 1_000_000:.2f}M"
    if n >= 10_000:
        return f"${n / 1_000:.0f}K"
    if n >= 1_000:
        return f"${n / 1_000:.1f}K"
    if n <= 0:
        return "$0"
    return f"${n:,.0f}"


def _fmt_int(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return f"{n:,}"


def _safe_div(a, b):
    try:
        a, b = float(a), float(b)
        return a / b if b else None
    except (TypeError, ValueError):
        return None


def _short_name(full_name: str) -> str:
    """'Whitehorse Transit' -> 'Whitehorse Transit'; 'City of Foo Paratransit' -> 'City of Foo'."""
    return full_name.split(" Transit")[0].strip() or full_name


def _safe_slug(name: str) -> str:
    import re
    s = name.lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s).strip("-")
    return s or "prospect"


def _ntd_source_label(src: Optional[str]) -> str:
    return {
        "fta_live": "the FTA's most recent National Transit Database annual report",
        "bundled": "Spare's bundled NTD historical snapshot",
        "manual": "manual entry by the analyst",
    }.get(src or "manual", "manual entry by the analyst")


def _lever_label(lid: str) -> str:
    return {
        "optimization":  "Optimization",
        "self_serve":    "Self-Serve",
        "ai_voice":      "AI Voice",
        "commingling":   "Commingling",
        "open_fleet":    "Open Fleet / TNC",
    }.get(lid, lid)


def _inapplicability_reason(lid: str) -> str:
    return {
        "commingling": "Commingling requires multiple service types (e.g., paratransit + microtransit). This profile lists a single service type.",
        "open_fleet":  "Open Fleet / TNC overflow assumes a TNC partner; not configured for this profile.",
        "ai_voice":    "AI Voice requires a baseline call volume; not provided in this profile.",
    }.get(lid, "Lever's prerequisites are not met in this profile.")


def _humanize_key(k: str) -> str:
    return k.replace("_", " ").replace("percent", "%").title().replace("Usd", "USD")


def _format_breakdown_value(v: Any) -> str:
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, (int, float)):
        if abs(v) >= 1000:
            return f"{v:,.0f}"
        if 0 < abs(v) < 1:
            return f"{v * 100:.1f}%"
        return f"{v:,.2f}"
    return str(v)


def _scenario_assumptions_table(scenario: str) -> List[List[str]]:
    """Pull canonical assumptions from scenarios.py for the given scenario."""
    try:
        # Local import — module path is resolvable when called from a skill
        # that has already added the lib dir to sys.path.
        import scenarios as scenarios_mod  # type: ignore
        levers = scenarios_mod.get_scenario(scenario)
    except Exception:
        return [["Lever", "Field", "Value"], ["(scenario data unavailable)", "", ""]]

    rows = [["Lever", "Field", "Value"]]
    for lever, fields in levers.items():
        for k, v in fields.items():
            rows.append([_lever_label(lever), _humanize_key(k), _format_breakdown_value(v)])
    return rows
