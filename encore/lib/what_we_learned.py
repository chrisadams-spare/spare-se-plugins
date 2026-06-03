"""Agency-agnostic 'What We Learned' PDF renderer.

Produces the qualitative companion document for an onsite discovery. Pairs
with the financial ROI PDF (lib/pdf_report.py and the report builder in
mcp-servers/encore-engine/server.py).

The renderer is driven by a discovery profile dict (loaded from YAML by the
MCP tool wrapper) with this shape:

    agency:
      name: <full legal name>
      short_name: <STAR / agency shorthand, optional>

    discovery:
      onsite_date: "May 2026"
      cover:
        quote: "<verbatim quote that becomes the cover hero>"
        attribution: "<name dot title dot service>"
      synthesis: |
        <single paragraph framing what the team observed>
      leadership_themes:
        - title: "<short label>"
          body: "<one or two sentences>"
        - ...
      workflows:
        - name: "<workflow short name>"
          hero: "<data point or pull quote that leads the page>"
          attribution: "<person dot role>"
          attribution_supplement: "<optional: supported by X, Y>"
          observation_paragraphs:
            - "<first paragraph>"
            - "<optional second paragraph>"
        - ...
      whats_working:
        - title: "<short label>"
          body: "<one or two sentences>"
        - ...
      how_the_day_changes:
        - title: "<workflow label>"
          body: "<what changes>"
        - ...
      financial_handoff: |
        <optional: closing paragraph; default is generic>

Designed to render via Chris Adams' canonical report template, with a
distinct cover-page treatment (pull-quote in white on the brand-purple
background) and a tighter interior layout than the ROI doc.

Authored by Spare's SE team; renderer credit Oskar Dunklee and Chris Adams
(canonical template). No agency-specific defaults; CDTA-shaped example
profile lives in encore/lib/data/discovery_profile_example.yaml.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Template imports rely on the MCP server having put the template dir on
# sys.path. The same pattern as roi_engine.py.
import report_template as tmpl                              # type: ignore
from reportlab.lib.units import inch                        # type: ignore
from reportlab.platypus import Paragraph, Spacer, PageBreak # type: ignore
from reportlab.lib.styles import ParagraphStyle             # type: ignore
from reportlab.lib.enums import TA_LEFT                     # type: ignore
from reportlab.lib.colors import HexColor, white            # type: ignore


# ---------------------------------------------------------------------------
# Style tokens (interior-page palette; cover uses white-on-purple)
# ---------------------------------------------------------------------------

INK_NEAR_BLACK = HexColor("#0F172A")
INK_MUTED      = HexColor("#475569")


def _styles():
    """Build the local styles. Done inside the render call so each invocation
    gets a fresh style state; ReportLab's stylesheet is mutable global."""
    return {
        "pull_quote": ParagraphStyle(
            name="WWLPullQuote",
            parent=tmpl.STYLES["H1"],
            fontName=tmpl.FONT_BOLD,
            fontSize=40,
            leading=48,
            textColor=white,
            alignment=TA_LEFT,
            spaceBefore=0,
            spaceAfter=18,
        ),
        "cover_attrib": ParagraphStyle(
            name="WWLCoverAttribution",
            parent=tmpl.STYLES["BodyText"],
            fontName=tmpl.FONT_REGULAR,
            fontSize=12,
            leading=16,
            textColor=white,
        ),
        "cover_sub": ParagraphStyle(
            name="WWLCoverSub",
            parent=tmpl.STYLES["BodyText"],
            fontName=tmpl.FONT_REGULAR,
            fontSize=10,
            leading=14,
            textColor=white,
            spaceBefore=6,
            spaceAfter=2,
        ),
        "cover_title": ParagraphStyle(
            name="WWLCoverTitle",
            parent=tmpl.STYLES["H2"],
            fontName=tmpl.FONT_BOLD,
            fontSize=16,
            leading=22,
            textColor=white,
        ),
        "interior_attrib": ParagraphStyle(
            name="WWLInteriorAttribution",
            parent=tmpl.STYLES["BodyText"],
            fontName=tmpl.FONT_REGULAR,
            fontSize=12,
            leading=16,
            textColor=INK_MUTED,
            spaceAfter=10,
        ),
        "workflow_hero": ParagraphStyle(
            name="WWLWorkflowHero",
            parent=tmpl.STYLES["H2"],
            fontName=tmpl.FONT_BOLD,
            fontSize=20,
            leading=26,
            textColor=INK_NEAR_BLACK,
            alignment=TA_LEFT,
            spaceBefore=4,
            spaceAfter=10,
        ),
    }


# ---------------------------------------------------------------------------
# Style guards (run before render so customer-facing strings stay clean)
# ---------------------------------------------------------------------------

# v0.15.3: commitment-language and em-dash scanners moved to
# lib/voice_guards.py so the ROI renderer uses the same code. Back-compat
# kept here as an alias for any external caller that imported the constant.
try:
    from voice_guards import FORBIDDEN_PHRASES as _FORBIDDEN_PHRASES   # type: ignore
except ImportError:                                                    # pragma: no cover
    _FORBIDDEN_PHRASES = [
        "spare commits to",
        "spare guarantees",
        "spare promises",
        "guaranteed savings",
    ]

# v0.15.1: the canonical acronym glossary moved to lib/acronyms.py so both
# this renderer and the ROI renderer consume the same dictionary. The local
# reference is kept for back-compat with anything that imported it from here.
try:
    from acronyms import GLOSSARY as _ACRONYMS_GLOSSARY        # type: ignore
except ImportError:                                            # pragma: no cover
    _ACRONYMS_GLOSSARY = {
        "NTD":  "National Transit Database",
        "BPVH": "Boardings Per Vehicle Hour",
        "VRH":  "Vehicle Revenue Hours",
        "DO":   "Directly Operated",
        "PT":   "Purchased Transportation",
        "DR":   "Demand Response",
        "OTP":  "On-Time Performance",
        "ADA":  "Americans with Disabilities Act",
        "TNC":  "Transportation Network Company",
        "CSP":  "Customer Success Partner",
        "SOP":  "Standard Operating Procedure",
        "RFP":  "Request for Proposal",
        "FTA":  "Federal Transit Administration",
        "TDP":  "Transit Development Plan",
        "FY":   "Fiscal Year",
    }


# v0.15.3: scanners moved to lib/voice_guards.py. The thin local wrappers
# below preserve the v0.14.x function signatures so any external caller
# that imported `_scan_for_*` keeps working.
try:
    import voice_guards as _voice_guards                        # type: ignore
    def _scan_for_forbidden(profile: Dict[str, Any]) -> List[str]:
        return _voice_guards.scan_for_forbidden(profile)
    def _scan_for_em_dashes(profile: Dict[str, Any]) -> List[str]:
        return _voice_guards.scan_for_em_dashes(profile)
except ImportError:                                             # pragma: no cover
    import re as _re
    def _scan_for_forbidden(profile: Dict[str, Any]) -> List[str]:
        hits: List[str] = []
        def walk(node, path=""):
            if isinstance(node, str):
                low = node.lower()
                for phrase in _FORBIDDEN_PHRASES:
                    if phrase in low:
                        hits.append(f"  at {path}: '{phrase}' in '{node[:120]}...'")
            elif isinstance(node, dict):
                for k, v in node.items():
                    walk(v, f"{path}.{k}" if path else k)
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, f"{path}[{i}]")
        walk(profile)
        return hits

    def _scan_for_em_dashes(profile: Dict[str, Any]) -> List[str]:
        hits: List[str] = []
        def walk(node, path=""):
            if isinstance(node, str):
                if _re.search(r"\w\s+--\s+\w", node):
                    hits.append(f"  at {path}: '{node[:120]}...'")
            elif isinstance(node, dict):
                for k, v in node.items():
                    walk(v, f"{path}.{k}" if path else k)
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, f"{path}[{i}]")
        walk(profile)
        return hits


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------

def render(profile: Dict[str, Any], out_path: str) -> Dict[str, Any]:
    """Render the What We Learned PDF from a discovery profile dict.

    Returns: {"pdf_path", "size_bytes", "warnings"}.
    Returns: {"error": <message>} if the onsite-completion gate blocks render.
    """
    agency = profile.get("agency") or {}
    discovery = profile.get("discovery") or {}
    metadata = profile.get("metadata") or {}

    agency_name = agency.get("name", "the agency")
    short_name = agency.get("short_name") or agency_name.split()[0]
    onsite_date_raw = discovery.get("onsite_date")

    # -----------------------------------------------------------------
    # Onsite-completion gate (v0.15.0). The What We Learned doc is a
    # diagnosis of what Spare observed on the floor; rendering it without
    # an actual onsite would produce a fabricated diagnosis. Block render
    # if the profile shows no evidence of a completed onsite.
    #
    # Accepted as evidence (any one):
    #   1. metadata.onsite_completed == True
    #   2. discovery.onsite_completed == True
    #   3. discovery.onsite_date is populated (legacy profiles)
    # -----------------------------------------------------------------
    onsite_completed = (
        bool(metadata.get("onsite_completed"))
        or bool(discovery.get("onsite_completed"))
        or bool(onsite_date_raw)
    )
    if not onsite_completed:
        return {
            "error": (
                "Onsite-completion gate blocked render. The What We Learned "
                "doc is a diagnosis of what Spare observed on the floor at "
                "the agency, so it must not be generated before an onsite "
                "happens. Resolutions: (1) if the onsite has happened, set "
                "metadata.onsite_completed: true (and metadata.onsite_date) "
                "in the profile and re-run; (2) if the onsite has not "
                "happened, run the onsite first, then this skill. The ROI "
                "PDF (generate_roi_pdf) is allowed to render pre-onsite "
                "from data and a simulation alone."
            ),
            "gate": "onsite_completed",
        }

    onsite_date = onsite_date_raw or datetime.now().strftime("%B %Y")

    warnings: List[str] = []

    # v0.15.1: acronym auto-expansion. First occurrence of "BPVH" becomes
    # "Boardings Per Vehicle Hour (BPVH)"; subsequent occurrences stay
    # bare. Wraps tmpl.body_text and tmpl.bullet_list for the duration of
    # the render, restored in the try/finally around doc.build below.
    try:
        from acronyms import expander as _make_expander         # type: ignore
        _acro = _make_expander()
    except ImportError:                                         # pragma: no cover
        _acro = lambda s: s

    _orig_body_text   = tmpl.body_text
    _orig_bullet_list = tmpl.bullet_list

    def _body_text_with_acro(text, *args, **kwargs):
        return _orig_body_text(_acro(text) if isinstance(text, str) else text,
                               *args, **kwargs)

    def _bullet_list_with_acro(items, *args, **kwargs):
        new_items = [_acro(it) if isinstance(it, str) else it for it in items]
        return _orig_bullet_list(new_items, *args, **kwargs)

    tmpl.body_text   = _body_text_with_acro
    tmpl.bullet_list = _bullet_list_with_acro

    # Pre-flight checks (warnings only -- don't block render).
    forbidden = _scan_for_forbidden(profile)
    if forbidden:
        warnings.append("Commitment-language phrases detected:")
        warnings.extend(forbidden)
    em_dashes = _scan_for_em_dashes(profile)
    if em_dashes:
        warnings.append("Em-dash relics ('--') detected -- rewrite as commas, periods, or parens:")
        warnings.extend(em_dashes)

    S = _styles()

    doc, elements = tmpl.create_document(
        out_path,
        agency_name=short_name,
        doc_title="What We Learned",
        doc_date=onsite_date,
    )

    # ===================== PAGE 1: COVER =====================
    cover_quote = (discovery.get("cover") or {}).get("quote", "")
    cover_attrib = (discovery.get("cover") or {}).get("attribution", "")

    elements.append(Spacer(1, 1.8 * inch))
    if cover_quote:
        elements.append(Paragraph(f"&ldquo;{cover_quote}&rdquo;", S["pull_quote"]))
    if cover_attrib:
        elements.append(Paragraph(cover_attrib, S["cover_attrib"]))
    elements.append(Spacer(1, 1.6 * inch))
    elements.append(Paragraph(f"<b>What We Learned at {short_name}</b>", S["cover_title"]))
    elements.append(Paragraph(
        f"Spare team onsite, {onsite_date} &middot; Confidential &middot; For {agency_name} leadership",
        S["cover_sub"],
    ))
    elements.append(PageBreak())

    # ===================== PAGE 2: SYNTHESIS + THEMES =====================
    elements.append(tmpl.section_heading(f"What We Heard at {short_name}", level=1))
    elements.append(tmpl.section_divider())

    synthesis = discovery.get("synthesis", "").strip()
    if synthesis:
        elements.append(tmpl.body_text(synthesis))
        elements.append(Spacer(1, 14))

    themes = discovery.get("leadership_themes") or []
    if themes:
        elements.append(tmpl.section_heading("Themes from leadership", level=2))
        elements.extend(tmpl.bullet_list([
            f"<b>{t.get('title', '')}.</b> {t.get('body', '')}"
            for t in themes
        ]))
    elements.append(PageBreak())

    # ===================== WORKFLOW PAGES =====================
    workflows = discovery.get("workflows") or []
    for idx, wf in enumerate(workflows, start=1):
        name = wf.get("name", f"Workflow {idx}")
        elements.append(tmpl.section_heading(f"{idx}. {name}", level=1))
        elements.append(tmpl.section_divider())

        hero = wf.get("hero", "")
        if hero:
            elements.append(Paragraph(hero, S["workflow_hero"]))

        attrib = wf.get("attribution", "")
        attrib_supp = wf.get("attribution_supplement", "")
        if attrib:
            attrib_text = f"<i>{attrib}</i>"
            if attrib_supp:
                attrib_text += f", <i>{attrib_supp}</i>"
            elements.append(Paragraph(attrib_text, S["interior_attrib"]))

        for para in wf.get("observation_paragraphs", []):
            elements.append(tmpl.body_text(para))
            elements.append(Spacer(1, 8))

        # One workflow per page if the content fits; else flow naturally.
        # Use PageBreak between workflows so each gets its own page (matches
        # the CDTA reference look).
        if idx < len(workflows):
            elements.append(PageBreak())

    # ===================== CLOSING PAGE: WHAT'S WORKING + HOW DAY CHANGES =====================
    elements.append(PageBreak())
    elements.append(tmpl.section_heading(f"What is working today at {short_name}", level=1))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "A diagnosis is only credible if it names the strengths. Three things "
        "stood out during the day:"
    ))
    whats_working = discovery.get("whats_working") or []
    if whats_working:
        elements.extend(tmpl.bullet_list([
            f"<b>{w.get('title', '')}.</b> {w.get('body', '')}"
            for w in whats_working
        ]))
    elements.append(Spacer(1, 16))

    changes = discovery.get("how_the_day_changes") or []
    if changes:
        elements.append(tmpl.section_heading("How the day changes with Spare", level=2))
        elements.extend(tmpl.bullet_list([
            f"<b>{c.get('title', '')}.</b> {c.get('body', '')}"
            for c in changes
        ]))
        elements.append(Spacer(1, 14))

    handoff = discovery.get("financial_handoff", "").strip() or (
        "<b>What this means financially.</b> The companion "
        "<b>Paratransit Software Simulation</b> document carries the financial "
        "projection that follows from these workflow changes: scenario ranges, "
        "five-year outlook, and the per-lever breakdown. The two documents are "
        "intended to be read together. This one names what changes operationally; "
        "the other names what that produces over time."
    )
    elements.append(tmpl.body_text(handoff))

    try:
        doc.build(
            elements,
            onFirstPage=tmpl.cover_page_template,
            onLaterPages=tmpl.interior_page_template,
        )
    finally:
        # v0.15.1: restore the original template builders we monkey-
        # patched for acronym auto-expansion.
        tmpl.body_text   = _orig_body_text
        tmpl.bullet_list = _orig_bullet_list

    pdf_path = Path(out_path)
    return {
        "pdf_path": str(pdf_path),
        "size_bytes": pdf_path.stat().st_size,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Acronym glossary export (consumed by other parts of the plugin if needed)
# ---------------------------------------------------------------------------

def acronyms_glossary() -> Dict[str, str]:
    """Public read-only copy of the acronym dictionary."""
    return dict(_ACRONYMS_GLOSSARY)
