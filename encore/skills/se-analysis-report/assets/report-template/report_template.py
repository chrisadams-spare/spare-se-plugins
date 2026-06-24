"""
Spare Simulation Report — ReportLab PDF Template
=================================================
Visual benchmark: HART Simulation Report V8.pdf

This template precisely encodes the visual style of the HART report, which serves as
the gold-standard design reference for all Spare simulation analysis & ROI reports.

Key design elements:
  - Cover page: dark blue background, SPARE wordmark + agency name in gold, KPI achievement
    boxes (TARGET gray / ACHIEVED green), stat boxes, exclusive partnership callout
  - Interior header bar: 3-part layout (SPARE x AGENCY | doc title | Confidential | Date)
  - Section headings: "Section N — Title" in dark steel blue, thin rule below
  - Sub-headings: teal-blue, smaller bold
  - Tables: steel blue header row, white data rows, thin gray borders, italic caption
  - Callout boxes: light blue-gray bg (#F3E8FF) with left steel blue border
  - Math walkthrough: light green bg (#EDE9FE) with left green border
  - KPI stat rows: bordered boxes, large steel blue numbers, gray labels, green/italic sub-text
  - Footer: thin rule, "spare.com | Intelligent Transit Operations" left, "Page N of N" right
  - Body text: dark gray #333, Helvetica, justified appearance, professional spacing
  - Positive deltas: green text (#7C3AED)

Usage:
    from report_template import *

    doc, elements = create_document("Agency_Report.pdf", "Agency Name",
                                     doc_title="Paratransit Software Simulation",
                                     doc_date="March 2026")

    elements.extend(build_cover_page("Agency Name", ...))
    elements.append(PageBreak())
    elements.append(section_heading("Executive Summary", section_num=1))
    elements.append(section_divider())
    elements.append(body_text("Opening paragraph..."))
    elements.append(build_data_table(headers, rows, col_widths))
    elements.append(build_callout_box("Key Insight", "The simulation shows..."))
    elements.append(build_kpi_row(kpi_items))

    doc.build(elements, onFirstPage=cover_page_template,
              onLaterPages=interior_page_template)
"""

from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, white, black
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, BaseDocTemplate, PageTemplate, Frame,
    Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether,
    HRFlowable, Image
)
from reportlab.platypus.flowables import Flowable
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# =============================================================================
# FONT REGISTRATION - Poppins (Spare brand standard, per spare-brand-guide.md)
# =============================================================================
# Bundled TTFs at assets/fonts/. Falls back to Helvetica if registration fails.
def _register_brand_fonts():
    """Register Poppins TTFs and return the font family names to use.

    Returns a dict {regular, medium, semibold, bold} mapping logical roles
    to actual ReportLab-registered font names. Falls back to Helvetica family
    if any TTF fails to register.
    """
    fonts_dir = Path(__file__).resolve().parent.parent / "fonts"
    families = {
        "regular":  ("Poppins", "Poppins-Regular.ttf"),
        "medium":   ("Poppins-Medium", "Poppins-Medium.ttf"),
        "semibold": ("Poppins-SemiBold", "Poppins-SemiBold.ttf"),
        "bold":     ("Poppins-Bold", "Poppins-Bold.ttf"),
        "italic":   ("Poppins-Italic", "Poppins-Italic.ttf"),
    }
    out = {}
    try:
        for role, (font_name, filename) in families.items():
            ttf_path = fonts_dir / filename
            if not ttf_path.exists() or ttf_path.stat().st_size < 50_000:
                raise FileNotFoundError(f"Missing or truncated: {ttf_path}")
            pdfmetrics.registerFont(TTFont(font_name, str(ttf_path)))
            out[role] = font_name
        # Register the family so bold/italic resolution works
        from reportlab.pdfbase.pdfmetrics import registerFontFamily
        registerFontFamily(
            "Poppins",
            normal="Poppins",
            bold="Poppins-Bold",
            italic="Poppins",
            boldItalic="Poppins-Bold",
        )
        return out
    except Exception as e:  # pragma: no cover - graceful fallback
        import logging
        logging.getLogger(__name__).warning("Poppins registration failed: %s", e)
        return {
            "regular":  FONT_REGULAR,
            "medium":   FONT_REGULAR,
            "semibold": FONT_BOLD,
            "bold":     FONT_BOLD,
        }


from pathlib import Path as _Path  # noqa - keep import close to use
_BRAND_FONTS = _register_brand_fonts()
FONT_REGULAR  = _BRAND_FONTS["regular"]
FONT_MEDIUM   = _BRAND_FONTS["medium"]
FONT_SEMIBOLD = _BRAND_FONTS["semibold"]
FONT_BOLD     = _BRAND_FONTS["bold"]
FONT_ITALIC   = _BRAND_FONTS["italic"]


# =============================================================================
# BRAND COLORS - Spare brand (purple-dominant, per spare-brand-guide.md)
# Variable names retain the SPARE_BLUE_* prefix for backwards compat with
# existing skill code, but the actual values are Spare's purple palette.
# See spare-brand-guide.md for the canonical color usage table.
# =============================================================================

# Primary palette (steel blue / navy family — the dominant HART color)
SPARE_BLUE_DARK = HexColor('#4A154B')        # Header bar bg, table headers, section headings
SPARE_BLUE_MEDIUM = HexColor('#6B2D6B')       # Sub-headings, accent elements
SPARE_NAVY = HexColor('#1A1A2E')              # Cover page background, deepest navy
SPARE_TEAL = HexColor('#7C3AED')              # Sub-section headings (5a., 5b., etc.)

# Cover page accents
COVER_GOLD = HexColor('#7C3AED')              # Agency name on cover
COVER_DARK_BAR = HexColor('#4A154B')          # "RESPONSE TO..." bar on cover
COVER_GREEN = HexColor('#7C3AED')             # "ACHIEVED" label background
COVER_TARGET_GRAY = HexColor('#6B2D6B')       # "TARGET" label background
COVER_STAT_NAVY = HexColor('#3F1B45')         # Stat boxes below KPI row

# Callout / highlight backgrounds
CALLOUT_BG = HexColor('#F3E8FF')              # Light blue-gray callout boxes
MATH_CALLOUT_BG = HexColor('#EDE9FE')         # Light green math walkthrough boxes
STAT_BG = HexColor('#F3E8FF')                 # KPI stat box backgrounds (light gray-blue)
QUOTE_BG = HexColor('#FFF8E1')                # Quote/testimonial backgrounds (warm)

# Text colors
BODY_TEXT_COLOR = HexColor('#333333')          # Body paragraphs
SECONDARY_TEXT = HexColor('#666666')           # Captions, dates, footers
CAPTION_TEXT = HexColor('#757575')             # Table captions (italic)

# Table colors
TABLE_HEADER_BG = SPARE_BLUE_DARK             # Table header row background
TABLE_BORDER = HexColor('#D0D5DD')            # Table cell borders (light gray)
TABLE_ROW_WHITE = white                        # Data rows — clean white, no alternating

# Delta / assessment colors
POSITIVE_GREEN = HexColor('#7C3AED')           # Positive deltas, improvements, achieved
NEGATIVE_RED = HexColor('#DC2626')             # Negative deltas, concerns
NEUTRAL_AMBER = HexColor('#D97706')            # Neutral/caution indicators

# Footer
FOOTER_RULE = HexColor('#B0BEC5')             # Thin footer horizontal rule
FOOTER_TEXT = HexColor('#78909C')              # Footer text color


# =============================================================================
# PAGE DIMENSIONS
# =============================================================================

PAGE_WIDTH, PAGE_HEIGHT = letter  # 8.5" x 11"
LEFT_MARGIN = 0.65 * inch
RIGHT_MARGIN = 0.65 * inch
TOP_MARGIN = 0.75 * inch
BOTTOM_MARGIN = 0.6 * inch
CONTENT_WIDTH = PAGE_WIDTH - LEFT_MARGIN - RIGHT_MARGIN
HEADER_BAR_HEIGHT = 0.38 * inch


# =============================================================================
# PARAGRAPH STYLES — Typography matched to HART document
# =============================================================================

def get_styles():
    """Return the full set of branded paragraph styles matching HART visual benchmark."""
    styles = getSampleStyleSheet()

    # --- Cover page styles ---
    styles.add(ParagraphStyle(
        name='CoverWordmark',
        fontName=FONT_BOLD,
        fontSize=24,
        leading=28,
        textColor=white,
    ))

    styles.add(ParagraphStyle(
        name='CoverAgencyName',
        fontName=FONT_BOLD,
        fontSize=22,
        leading=26,
        textColor=COVER_GOLD,
    ))

    styles.add(ParagraphStyle(
        name='CoverTagline',
        fontName=FONT_REGULAR,
        fontSize=10,
        leading=13,
        textColor=HexColor('#B0BEC5'),
    ))

    styles.add(ParagraphStyle(
        name='CoverResponseTag',
        fontName=FONT_BOLD,
        fontSize=9,
        leading=12,
        textColor=white,
    ))

    styles.add(ParagraphStyle(
        name='CoverTitle',
        fontName=FONT_BOLD,
        fontSize=34,
        leading=40,
        textColor=white,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name='CoverSubtitle',
        fontName=FONT_REGULAR,
        fontSize=13,
        leading=17,
        textColor=white,
        spaceAfter=4,
    ))

    styles.add(ParagraphStyle(
        name='CoverFooterText',
        fontName=FONT_ITALIC,
        fontSize=9,
        leading=12,
        textColor=HexColor('#90A4AE'),
    ))

    # --- Interior section headings (HART "Section N — Title" style) ---
    styles.add(ParagraphStyle(
        name='H1',
        fontName=FONT_BOLD,
        fontSize=22,
        leading=28,
        textColor=SPARE_BLUE_DARK,
        spaceBefore=14,
        spaceAfter=6,
    ))

    styles.add(ParagraphStyle(
        name='H2',
        fontName=FONT_BOLD,
        fontSize=15,
        leading=19,
        textColor=SPARE_TEAL,
        spaceBefore=14,
        spaceAfter=6,
    ))

    styles.add(ParagraphStyle(
        name='H3',
        fontName=FONT_BOLD,
        fontSize=12,
        leading=16,
        textColor=SPARE_BLUE_MEDIUM,
        spaceBefore=10,
        spaceAfter=4,
    ))

    # --- Body text (override default BodyText from sample stylesheet) ---
    styles['BodyText'].fontName = FONT_REGULAR
    styles['BodyText'].fontSize = 10
    styles['BodyText'].leading = 14.5
    styles['BodyText'].textColor = BODY_TEXT_COLOR
    styles['BodyText'].spaceAfter = 8
    styles['BodyText'].alignment = TA_JUSTIFY

    styles.add(ParagraphStyle(
        name='BodyTextEmphasis',
        fontName=FONT_BOLD,
        fontSize=10,
        leading=14.5,
        textColor=BODY_TEXT_COLOR,
        spaceAfter=8,
        alignment=TA_JUSTIFY,
    ))

    # --- Captions (italic gray, centered — HART table caption style) ---
    styles.add(ParagraphStyle(
        name='Caption',
        fontName=FONT_ITALIC,
        fontSize=8,
        leading=10,
        textColor=CAPTION_TEXT,
        alignment=TA_CENTER,
        spaceAfter=12,
        spaceBefore=4,
    ))

    # --- Table cell styles ---
    styles.add(ParagraphStyle(
        name='TableCell',
        fontName=FONT_REGULAR,
        fontSize=9,
        leading=12,
        textColor=BODY_TEXT_COLOR,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='TableCellLeft',
        fontName=FONT_REGULAR,
        fontSize=9,
        leading=12,
        textColor=BODY_TEXT_COLOR,
        alignment=TA_LEFT,
    ))

    styles.add(ParagraphStyle(
        name='TableCellBold',
        fontName=FONT_BOLD,
        fontSize=9,
        leading=12,
        textColor=BODY_TEXT_COLOR,
        alignment=TA_LEFT,
    ))

    styles.add(ParagraphStyle(
        name='TableHeader',
        fontName=FONT_BOLD,
        fontSize=9,
        leading=12,
        textColor=white,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='TableCellGreen',
        fontName=FONT_BOLD,
        fontSize=9,
        leading=12,
        textColor=POSITIVE_GREEN,
        alignment=TA_CENTER,
    ))

    # --- Callout box styles ---
    styles.add(ParagraphStyle(
        name='CalloutText',
        fontName=FONT_REGULAR,
        fontSize=10,
        leading=14,
        textColor=BODY_TEXT_COLOR,
        spaceAfter=2,
    ))

    styles.add(ParagraphStyle(
        name='CalloutTitle',
        fontName=FONT_BOLD,
        fontSize=10,
        leading=14,
        textColor=BODY_TEXT_COLOR,
        spaceAfter=2,
    ))

    # --- KPI stat styles (HART executive summary / ROI summary style) ---
    styles.add(ParagraphStyle(
        name='KPINumber',
        fontName=FONT_BOLD,
        fontSize=26,
        leading=30,
        textColor=SPARE_BLUE_DARK,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='KPILabel',
        fontName=FONT_REGULAR,
        fontSize=8.5,
        leading=11,
        textColor=SECONDARY_TEXT,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='KPISublabel',
        fontName=FONT_ITALIC,
        fontSize=7.5,
        leading=10,
        textColor=POSITIVE_GREEN,
        alignment=TA_CENTER,
    ))

    # --- Cover KPI box styles ---
    styles.add(ParagraphStyle(
        name='CoverKPITag',
        fontName=FONT_BOLD,
        fontSize=8,
        leading=10,
        textColor=white,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='CoverKPIValue',
        fontName=FONT_BOLD,
        fontSize=22,
        leading=26,
        textColor=white,
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='CoverKPISublabel',
        fontName=FONT_REGULAR,
        fontSize=7.5,
        leading=10,
        textColor=HexColor('#B0BEC5'),
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='CoverStatValue',
        fontName=FONT_BOLD,
        fontSize=20,
        leading=24,
        textColor=HexColor('#5C9CE6'),
        alignment=TA_CENTER,
    ))

    styles.add(ParagraphStyle(
        name='CoverStatLabel',
        fontName=FONT_REGULAR,
        fontSize=8,
        leading=10,
        textColor=HexColor('#B0BEC5'),
        alignment=TA_CENTER,
    ))

    # --- Footer styles ---
    styles.add(ParagraphStyle(
        name='FooterLeft',
        fontName=FONT_REGULAR,
        fontSize=8,
        leading=10,
        textColor=FOOTER_TEXT,
    ))

    styles.add(ParagraphStyle(
        name='FooterRight',
        fontName=FONT_REGULAR,
        fontSize=8,
        leading=10,
        textColor=FOOTER_TEXT,
        alignment=TA_RIGHT,
    ))

    # --- Source attribution ---
    styles.add(ParagraphStyle(
        name='SourceAttribution',
        fontName=FONT_ITALIC,
        fontSize=8,
        leading=10,
        textColor=SECONDARY_TEXT,
        spaceAfter=12,
    ))

    # --- Bullet items ---
    styles.add(ParagraphStyle(
        name='BulletItem',
        fontName=FONT_REGULAR,
        fontSize=10,
        leading=14.5,
        textColor=BODY_TEXT_COLOR,
        leftIndent=20,
        bulletIndent=8,
        spaceAfter=4,
    ))

    # --- Partnership callout on cover ---
    styles.add(ParagraphStyle(
        name='PartnershipTitle',
        fontName=FONT_BOLD,
        fontSize=9,
        leading=12,
        textColor=COVER_GOLD,
    ))

    styles.add(ParagraphStyle(
        name='PartnershipBody',
        fontName=FONT_REGULAR,
        fontSize=8.5,
        leading=11,
        textColor=HexColor('#CFD8DC'),
    ))

    return styles


STYLES = get_styles()


# =============================================================================
# PAGE TEMPLATES — HART-style header bar + footer
# =============================================================================

def _draw_header_bar(canvas_obj, doc):
    """
    Draw the HART-style 3-part header bar on interior pages.

    Layout: SPARE x [AGENCY] (left) | Doc Title (center) | Confidential | Date (right)
    """
    canvas_obj.saveState()

    # Full-width dark blue bar
    canvas_obj.setFillColor(SPARE_BLUE_DARK)
    canvas_obj.rect(0, PAGE_HEIGHT - HEADER_BAR_HEIGHT, PAGE_WIDTH, HEADER_BAR_HEIGHT,
                    fill=1, stroke=0)

    # Thin darker accent line at bottom of bar
    canvas_obj.setStrokeColor(HexColor('#1A3656'))
    canvas_obj.setLineWidth(1.5)
    canvas_obj.line(0, PAGE_HEIGHT - HEADER_BAR_HEIGHT,
                    PAGE_WIDTH, PAGE_HEIGHT - HEADER_BAR_HEIGHT)

    y_text = PAGE_HEIGHT - HEADER_BAR_HEIGHT + 11

    # Left: "SPARE x [AGENCY]"
    canvas_obj.setFillColor(white)
    canvas_obj.setFont(FONT_BOLD, 8)
    agency_name = getattr(doc, '_agency_name', '')
    left_text = f"SPARE x {agency_name.upper()}" if agency_name else "SPARE"
    # Truncate left text if it would collide with center text (~1/3 of page width)
    max_left_width = PAGE_WIDTH * 0.35 - LEFT_MARGIN
    while canvas_obj.stringWidth(left_text, FONT_BOLD, 8) > max_left_width and len(left_text) > 10:
        # Try common abbreviations first, then truncate
        left_text = left_text.replace(" TRANSPORTATION ", " TRANS. ").replace(" AUTHORITY", "")
        if canvas_obj.stringWidth(left_text, FONT_BOLD, 8) > max_left_width:
            left_text = left_text[:int(len(left_text) * 0.85)] + "…"
    canvas_obj.drawString(LEFT_MARGIN, y_text, left_text)

    # Center: Document title
    doc_title = getattr(doc, '_doc_title', 'Paratransit Software Simulation')
    canvas_obj.setFont(FONT_REGULAR, 7.5)
    canvas_obj.drawCentredString(PAGE_WIDTH / 2, y_text, doc_title)

    # Right: "Confidential | Date"
    doc_date = getattr(doc, '_doc_date', '')
    right_text = f"Confidential  |  {doc_date}" if doc_date else "Confidential"
    canvas_obj.setFont(FONT_REGULAR, 7.5)
    canvas_obj.drawRightString(PAGE_WIDTH - RIGHT_MARGIN, y_text, right_text)

    canvas_obj.restoreState()


def _draw_footer(canvas_obj, doc):
    """
    Draw the HART-style footer on interior pages.

    Layout: thin rule, "spare.com | Intelligent Transit Operations" left, "Page N of N" right
    """
    canvas_obj.saveState()

    footer_y = BOTTOM_MARGIN - 14

    # Thin horizontal rule
    canvas_obj.setStrokeColor(FOOTER_RULE)
    canvas_obj.setLineWidth(0.75)
    canvas_obj.line(LEFT_MARGIN, footer_y + 12, PAGE_WIDTH - RIGHT_MARGIN, footer_y + 12)

    # Left: spare.com | Intelligent Transit Operations
    canvas_obj.setFillColor(FOOTER_TEXT)
    canvas_obj.setFont(FONT_REGULAR, 7.5)
    canvas_obj.drawString(LEFT_MARGIN, footer_y, "spare.com  |  Intelligent Transit Operations")

    # Right: Page N of N
    page_text = f"Page {doc.page}"
    # Total pages will be added at the end if using NumberedCanvas
    canvas_obj.drawRightString(PAGE_WIDTH - RIGHT_MARGIN, footer_y, page_text)

    canvas_obj.restoreState()


def cover_page_template(canvas_obj, doc):
    """Full-bleed dark Spare navy background for the cover page."""
    canvas_obj.saveState()
    canvas_obj.setFillColor(SPARE_NAVY)
    canvas_obj.rect(0, 0, doc.pagesize[0], doc.pagesize[1], stroke=0, fill=1)
    canvas_obj.restoreState()




def interior_page_template(canvas_obj, doc):
    """Template for all interior pages — HART-style header bar + footer."""
    _draw_header_bar(canvas_obj, doc)
    _draw_footer(canvas_obj, doc)


# =============================================================================
# DOCUMENT CREATION
# =============================================================================

def create_document(filename, agency_name, doc_title="Paratransit Software Simulation",
                    doc_subtitle="", doc_date="", **kwargs):
    """
    Create a branded document matching HART visual style.

    Args:
        filename: Output PDF path
        agency_name: Used in header bar ("SPARE x [AGENCY]") and footer
        doc_title: Center header text (e.g., "Paratransit Software Simulation — Response to RFP")
        doc_subtitle: Optional subtitle for cover
        doc_date: Date string for header right side (e.g., "March 2026")
        **kwargs: Additional SimpleDocTemplate arguments

    Returns:
        (doc, elements) tuple — append flowables to elements, then call doc.build(elements)
    """
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN + HEADER_BAR_HEIGHT,
        bottomMargin=BOTTOM_MARGIN,
        **kwargs
    )
    doc._agency_name = agency_name
    doc._doc_title = doc_title
    doc._doc_subtitle = doc_subtitle
    doc._doc_date = doc_date
    elements = []
    return doc, elements


# =============================================================================
# COVER PAGE — Matched to HART Simulation Report V8 cover
# =============================================================================

def build_cover_page(agency_name, title="Simulation &\nROI Analysis",
                     response_tag="", subtitle="", date_str="",
                     target_kpis=None, stat_boxes=None,
                     partnership_text=None):
    """
    Build HART-style cover page flowables.

    The cover has a dark blue background with:
    1. SPARE wordmark + vertical divider + Agency name (gold) at top
    2. "RESPONSE TO..." tag bar
    3. Large white title
    4. Subtitle with key targets
    5. Blue horizontal rule
    6. TARGET / ACHIEVED KPI comparison boxes (alternating gray/green)
    7. Stat summary boxes (trips analyzed, days, vehicles, operators)
    8. Exclusive partnership callout
    9. Footer with preparation info

    Args:
        agency_name: Full agency name
        title: Main title (default: "Simulation &\\nROI Analysis")
        response_tag: Tag line (e.g., "RESPONSE TO PARATRANSIT SOFTWARE SIMULATION REQUEST")
        subtitle: Subtitle text (e.g., "How Spare Helps HART Exceed Its Targets:")
        date_str: Date string (e.g., "March 2026")
        target_kpis: List of dicts with keys: label, target, achieved, target_sublabel, achieved_sublabel
            Example: [{"label": "OTP", "target": "93%", "achieved": "96%+",
                       "target_sublabel": "HART's Goal", "achieved_sublabel": "Spare Result"}]
        stat_boxes: List of (value, label) tuples for stat summary row
            Example: [("6,635", "Total Trips Analyzed"), ("3 Days", "Weekday + Sat + Sun")]
        partnership_text: Dict with keys: title, body (for exclusive partnership callout)
            Example: {"title": "EXCLUSIVE PARTNERSHIP: Spare Live Traffic...",
                       "body": "Only Spare offers real-time Google traffic..."}

    Returns:
        List of flowables for the cover page
    """
    elements = []

    # Build the entire cover as a single full-page table with dark background
    cover_content = []

    # --- Row 1: SPARE wordmark + divider + Agency name ---
    # Auto-scale agency name font for long names
    agency_upper = agency_name.upper() if agency_name else ""
    agency_col_width = CONTENT_WIDTH - 1.2 * inch - 14  # minus left padding
    agency_font_size = _auto_font_size(agency_upper, agency_col_width / 72,
                                        base_size=22, min_size=12)
    agency_style = ParagraphStyle(
        name='_CoverAgencyDynamic',
        fontName=FONT_BOLD,
        fontSize=agency_font_size,
        leading=agency_font_size + 4,
        textColor=COVER_GOLD,
    )
    wordmark_row = Table(
        [[
            Paragraph("SPARE", STYLES['CoverWordmark']),
            Paragraph(agency_upper, agency_style),
        ]],
        colWidths=[1.2 * inch, CONTENT_WIDTH - 1.2 * inch],
    )
    wordmark_row.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (0, 0), 0),
        ('LEFTPADDING', (1, 0), (1, 0), 14),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        # Vertical divider between SPARE and agency name
        ('LINEAFTER', (0, 0), (0, 0), 1.5, HexColor('#8B5CF6')),
    ]))
    cover_content.append([wordmark_row])

    # Tagline below wordmark
    cover_content.append([Paragraph("Intelligent Transit Operations", STYLES['CoverTagline'])])

    # Spacer
    cover_content.append([Spacer(1, 0.25 * inch)])

    # --- Row 2: Response tag ---
    if response_tag:
        tag_table = Table(
            [[Paragraph(response_tag.upper(), STYLES['CoverResponseTag'])]],
            colWidths=[CONTENT_WIDTH * 0.65],
            rowHeights=[0.3 * inch],
        )
        tag_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), HexColor('#B8860B')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('ROUNDEDCORNERS', [3, 3, 3, 3]),
        ]))
        cover_content.append([tag_table])
        cover_content.append([Spacer(1, 0.2 * inch)])

    # --- Row 3: Main title ---
    cover_content.append([Paragraph(title, STYLES['CoverTitle'])])

    # --- Row 4: Subtitle ---
    if subtitle:
        cover_content.append([Spacer(1, 0.08 * inch)])
        cover_content.append([Paragraph(subtitle, STYLES['CoverSubtitle'])])

    # --- Blue horizontal rule ---
    cover_content.append([Spacer(1, 0.15 * inch)])
    cover_content.append([HRFlowable(width="60%", thickness=3, color=HexColor('#2196F3'),
                                      spaceBefore=0, spaceAfter=0)])
    cover_content.append([Spacer(1, 0.2 * inch)])

    # --- Row 5: TARGET / ACHIEVED KPI comparison boxes ---
    if target_kpis:
        kpi_cells = []
        for kpi in target_kpis:
            is_achieved = kpi.get('is_achieved', 'target' not in kpi.get('tag', 'target').lower())
            tag_text = kpi.get('tag', 'ACHIEVED' if is_achieved else 'TARGET')
            bg_color = COVER_GREEN if 'achieved' in tag_text.lower() else COVER_TARGET_GRAY

            kpi_box_width = CONTENT_WIDTH / len(target_kpis) - 8
            kpi_val_text = str(kpi.get('value', ''))
            kpi_val_font = _auto_font_size(kpi_val_text, (kpi_box_width - 12) / 72,
                                            base_size=22, min_size=13)
            kpi_val_style = ParagraphStyle(
                name='_CoverKPIDynamic',
                fontName=FONT_BOLD,
                fontSize=kpi_val_font,
                leading=kpi_val_font + 4,
                textColor=white,
                alignment=TA_CENTER,
            )
            box = Table(
                [
                    [Paragraph(tag_text.upper(), STYLES['CoverKPITag'])],
                    [Paragraph(kpi_val_text, kpi_val_style)],
                    [Paragraph(str(kpi.get('sublabel', '')), STYLES['CoverKPISublabel'])],
                ],
                colWidths=[kpi_box_width],
            )
            box.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), bg_color),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('TOPPADDING', (0, 0), (-1, 0), 4),
                ('BOTTOMPADDING', (0, -1), (-1, -1), 4),
                ('ROUNDEDCORNERS', [4, 4, 4, 4]),
            ]))
            kpi_cells.append(box)

        kpi_row = Table([kpi_cells],
                        colWidths=[(CONTENT_WIDTH / len(target_kpis))] * len(target_kpis))
        kpi_row.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
            ('TOPPADDING', (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ]))
        cover_content.append([kpi_row])
        cover_content.append([Spacer(1, 0.15 * inch)])

    # --- Row 6: Stat summary boxes ---
    if stat_boxes:
        stat_cells = []
        stat_box_width = CONTENT_WIDTH / len(stat_boxes) - 8
        for value, label in stat_boxes:
            stat_val_text = str(value)
            stat_val_font = _auto_font_size(stat_val_text, (stat_box_width - 12) / 72,
                                             base_size=20, min_size=12)
            stat_val_style = ParagraphStyle(
                name='_CoverStatDynamic',
                fontName=FONT_BOLD,
                fontSize=stat_val_font,
                leading=stat_val_font + 4,
                textColor=HexColor('#5C9CE6'),
                alignment=TA_CENTER,
            )
            box = Table(
                [
                    [Paragraph(stat_val_text, stat_val_style)],
                    [Paragraph(str(label), STYLES['CoverStatLabel'])],
                ],
                colWidths=[stat_box_width],
            )
            box.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), COVER_STAT_NAVY),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('TOPPADDING', (0, 0), (-1, 0), 6),
                ('BOTTOMPADDING', (0, -1), (-1, -1), 6),
                ('ROUNDEDCORNERS', [4, 4, 4, 4]),
            ]))
            stat_cells.append(box)

        stat_row = Table([stat_cells],
                         colWidths=[(CONTENT_WIDTH / len(stat_boxes))] * len(stat_boxes))
        stat_row.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 2),
            ('RIGHTPADDING', (0, 0), (-1, -1), 2),
        ]))
        cover_content.append([stat_row])
        cover_content.append([Spacer(1, 0.25 * inch)])

    # --- Row 7: Exclusive partnership callout ---
    if partnership_text:
        p_title = partnership_text.get('title', '')
        p_body = partnership_text.get('body', '')
        partnership_box = Table(
            [
                [Paragraph(f"<b>{p_title}</b>", STYLES['PartnershipTitle'])],
                [Paragraph(p_body, STYLES['PartnershipBody'])],
            ],
            colWidths=[CONTENT_WIDTH * 0.75],
        )
        partnership_box.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), HexColor('#3F1B45')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 14),
            ('RIGHTPADDING', (0, 0), (-1, -1), 14),
            ('TOPPADDING', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, -1), (-1, -1), 10),
            ('LINEBEFORE', (0, 0), (0, -1), 3, COVER_GREEN),
            ('ROUNDEDCORNERS', [4, 4, 4, 4]),
        ]))
        cover_content.append([partnership_box])

    # --- Row 8: Bottom spacer + footer info ---
    cover_content.append([Spacer(1, 0.5 * inch)])
    if date_str:
        cover_content.append([Paragraph(
            f"Prepared by Spare  |  {date_str}", STYLES['CoverFooterText'])])
    cover_content.append([Paragraph(
        f"Submitted to: {agency_name}", STYLES['CoverFooterText'])])
    cover_content.append([Paragraph(
        "Classification: Confidential", STYLES['CoverFooterText'])])

    # Wrap everything in a full-page dark background table
    rows = [[item] for sublist in cover_content for item in ([sublist[0]],)]
    full_cover = Table(
        [[item[0]] for item in cover_content],
        colWidths=[CONTENT_WIDTH],
    )
    full_cover.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), SPARE_NAVY),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))

    # Use a wrapper to set the dark background across the full page
    elements.append(full_cover)

    return elements


# =============================================================================
# SECTION HEADINGS — HART "Section N — Title" format
# =============================================================================

def section_heading(text, level=1, section_num=None):
    """
    Create a HART-style section heading.

    Args:
        text: Heading text
        level: 1=H1 (section), 2=H2 (sub-section like "5a. Trip Analysis"), 3=H3
        section_num: Optional section number to prepend as "Section N — "

    Returns:
        Paragraph flowable
    """
    style_map = {1: 'H1', 2: 'H2', 3: 'H3'}
    style_name = style_map.get(level, 'H1')

    if section_num is not None and level == 1:
        formatted_text = f"Section {section_num} — {text}"
    else:
        formatted_text = text

    return Paragraph(formatted_text, STYLES[style_name])


def section_divider():
    """Thin steel blue horizontal rule below section headings (HART style)."""
    return HRFlowable(
        width="100%", thickness=1.5, color=SPARE_BLUE_DARK,
        spaceBefore=2, spaceAfter=12
    )


# =============================================================================
# BODY TEXT HELPERS
# =============================================================================

def body_text(text):
    """Standard body paragraph (justified, Helvetica, dark gray)."""
    return Paragraph(text, STYLES['BodyText'])


def emphasis_text(text):
    """Bold body text for key claims."""
    return Paragraph(text, STYLES['BodyTextEmphasis'])


def source_attribution(text):
    """Italic source attribution line."""
    return Paragraph(text, STYLES['SourceAttribution'])


def bullet_list(items):
    """
    Create a bullet list from a list of strings.
    HART style: bullet items with bold lead-in followed by regular text.
    Use HTML: "<b>Lead-in:</b> Rest of text" for each item.
    """
    elements = []
    for item in items:
        elements.append(Paragraph(f"\u2022 {item}", STYLES['BulletItem']))
    return elements


# =============================================================================
# DATA TABLES — HART-style: steel blue header, clean white rows, gray borders
# =============================================================================

def build_data_table(headers, rows, col_widths=None, caption=None,
                     highlight_rows=None, bold_first_col=True,
                     green_last_col=False, table_num=None):
    """
    Build a HART-style data table.

    Visual specs (from HART report):
    - Steel blue header row with white bold text, center-aligned
    - Clean white data rows (no alternating shading)
    - Thin gray borders (#D0D5DD)
    - First column: left-aligned, bold labels
    - Data columns: center-aligned
    - Optional green text in last column (for Delta/Assessment)
    - Italic centered caption below: "Table N. Description"

    Args:
        headers: List of header strings
        rows: List of lists (row data). Items can be strings or Paragraph objects.
        col_widths: Optional list of column widths. If None, auto-distributed.
        caption: Optional caption text below the table (italic, centered)
        highlight_rows: Optional list of row indices (0-based, data rows) to give light bg
        bold_first_col: Whether to bold the first column (default True)
        green_last_col: Whether to color the last column green (for assessment/delta columns)
        table_num: Optional table number to prepend to caption as "Table N. "

    Returns:
        List of flowables (table + optional caption)
    """
    if col_widths is None:
        col_widths = [CONTENT_WIDTH / len(headers)] * len(headers)

    # Build cell data with Paragraph objects
    table_data = []

    # Header row
    header_cells = [Paragraph(str(h), STYLES['TableHeader']) for h in headers]
    table_data.append(header_cells)

    # Data rows
    for row in rows:
        cells = []
        for i, cell in enumerate(row):
            if isinstance(cell, Paragraph):
                cells.append(cell)
            elif i == 0 and bold_first_col:
                cells.append(Paragraph(str(cell), STYLES['TableCellBold']))
            elif i == len(row) - 1 and green_last_col:
                cells.append(Paragraph(str(cell), STYLES['TableCellGreen']))
            else:
                cells.append(Paragraph(str(cell), STYLES['TableCell']))
        table_data.append(cells)

    table = Table(table_data, colWidths=col_widths, repeatRows=1)

    # HART table style
    style_commands = [
        # Header row
        ('BACKGROUND', (0, 0), (-1, 0), TABLE_HEADER_BG),
        ('TEXTCOLOR', (0, 0), (-1, 0), white),
        ('FONTNAME', (0, 0), (-1, 0), FONT_BOLD),
        ('FONTSIZE', (0, 0), (-1, 0), 9),
        # All cells
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        # Thin gray grid (HART uses thin borders throughout)
        ('GRID', (0, 0), (-1, -1), 0.5, TABLE_BORDER),
        # Slightly thicker line below header
        ('LINEBELOW', (0, 0), (-1, 0), 1, SPARE_BLUE_DARK),
    ]

    # HART uses clean white rows — no alternating shading by default

    # Highlight specific rows (for summary/total rows)
    if highlight_rows:
        for row_idx in highlight_rows:
            actual_idx = row_idx + 1  # Account for header row
            if actual_idx < len(table_data):
                style_commands.append(('BACKGROUND', (0, actual_idx), (-1, actual_idx),
                                       HexColor('#F0F4F8')))
                style_commands.append(('FONTNAME', (0, actual_idx), (-1, actual_idx),
                                       FONT_BOLD))

    table.setStyle(TableStyle(style_commands))

    result = [table]
    if caption:
        caption_text = f"Table {table_num}. {caption}" if table_num else caption
        result.append(Spacer(1, 3))
        result.append(Paragraph(caption_text, STYLES['Caption']))

    return result


def build_comparison_table(metrics, caption=None, table_num=None, headers=None):
    """
    Build the HART-style "Current vs. Simulated" comparison table.
    Last column (Delta/Assessment) renders in green.

    Args:
        metrics: List of dicts with keys: metric, current, simulated, delta, assessment
        caption: Optional source attribution
        table_num: Optional table number
        headers: Optional 4-element list overriding the default column headers.
            Default is ["Performance Metric", "Agency Current (NTD)",
            "Spare Simulation", "Delta"]. Callers that don't want
            "Simulation" framing should pass an override.

    Returns:
        List of flowables
    """
    if headers is None:
        headers = ["Performance Metric", "Agency Current (NTD)", "Spare Simulation", "Delta"]
    rows = []
    for m in metrics:
        rows.append([
            m.get('metric', ''),
            m.get('current', ''),
            m.get('simulated', ''),
            m.get('delta', ''),
        ])

    col_widths = [
        CONTENT_WIDTH * 0.28,
        CONTENT_WIDTH * 0.24,
        CONTENT_WIDTH * 0.24,
        CONTENT_WIDTH * 0.24,
    ]

    return build_data_table(headers, rows, col_widths, caption=caption,
                            green_last_col=True, table_num=table_num)


def build_do_tx_table(do_data, tx_data, combined_data, caption=None, table_num=None):
    """
    Build the HART-style DO/TX/Combined operating performance table.
    "Dedicated Fleet" / "Purchased Transportation" / "Combined" columns.

    Args:
        do_data: Dict with metric names as keys, DO values as values
        tx_data: Dict with same keys, TX values
        combined_data: Dict with same keys, combined values
        caption: Optional source attribution
        table_num: Optional table number

    Returns:
        List of flowables
    """
    headers = ["Metric", "Dedicated Fleet", "Purchased Transportation", "Combined"]
    rows = []
    for metric in do_data.keys():
        rows.append([
            metric,
            str(do_data.get(metric, '—')),
            str(tx_data.get(metric, '—')),
            str(combined_data.get(metric, '—')),
        ])

    col_widths = [
        CONTENT_WIDTH * 0.28,
        CONTENT_WIDTH * 0.24,
        CONTENT_WIDTH * 0.24,
        CONTENT_WIDTH * 0.24,
    ]

    return build_data_table(headers, rows, col_widths, caption=caption, table_num=table_num)


def build_day_type_table(day_type_data, caption=None, table_num=None):
    """
    Build the HART-style simulation results by day type table.

    Args:
        day_type_data: List of dicts with keys matching column headers
        caption: Optional caption
        table_num: Optional table number

    Returns:
        List of flowables
    """
    headers = ["Day Type", "Trips", "BPVH Results (per run)", "BPVH Range",
               "OTP Range", "vs. Target"]
    rows = []
    for d in day_type_data:
        rows.append([
            d.get('day_type', ''),
            str(d.get('trips', '')),
            str(d.get('bpvh_per_run', '')),
            str(d.get('bpvh_range', '')),
            str(d.get('otp_range', '')),
            str(d.get('vs_target', '')),
        ])

    col_widths = [
        CONTENT_WIDTH * 0.14,
        CONTENT_WIDTH * 0.10,
        CONTENT_WIDTH * 0.22,
        CONTENT_WIDTH * 0.16,
        CONTENT_WIDTH * 0.14,
        CONTENT_WIDTH * 0.24,
    ]

    return build_data_table(headers, rows, col_widths, caption=caption,
                            green_last_col=True, table_num=table_num)


# =============================================================================
# CALLOUT BOXES — HART-style
# =============================================================================

def build_callout_box(title, body_content, box_type="insight"):
    """
    Build a HART-style callout/insight box.

    HART uses two callout styles:
    - "insight" (default): Light blue-gray bg (#F3E8FF) with steel blue left border
      Used for: "Required Operational Changes:", "The Opportunity:", "The result:",
      "Demand Pattern Context:"
    - "math": Light green bg (#EDE9FE) with green left border
      Used for: "How the Math Works:" walkthrough boxes

    Args:
        title: Bold lead-in text (e.g., "Required Operational Changes:")
        body_content: Body text (can include basic HTML tags)
        box_type: "insight" (blue) or "math" (green)

    Returns:
        A KeepTogether flowable
    """
    if box_type == "math":
        bg_color = MATH_CALLOUT_BG
        border_color = POSITIVE_GREEN
    else:
        bg_color = CALLOUT_BG
        border_color = SPARE_BLUE_DARK

    # Combine title and body. The title sits on its own visual line above the
    # body so a callout titled "The Five Levers" doesn't read as
    # "The Five Levers Smarter scheduling and dispatching."
    combined_text = f"<b>{title}</b><br/><br/>{body_content}"

    inner_table = Table(
        [[Paragraph(combined_text, STYLES['CalloutText'])]],
        colWidths=[CONTENT_WIDTH - 28],
    )
    inner_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), bg_color),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('LEFTPADDING', (0, 0), (-1, -1), 16),
        ('RIGHTPADDING', (0, 0), (-1, -1), 14),
        # Left accent border
        ('LINEBEFORE', (0, 0), (0, -1), 3, border_color),
    ]))

    return KeepTogether([Spacer(1, 6), inner_table, Spacer(1, 6)])


def build_math_callout(title, steps):
    """
    Build the HART "How the Math Works" callout box (green background).

    In the HART report, this is a narrative-style calculation walkthrough with
    bold dollar figures and step-by-step reasoning — NOT numbered steps.

    Args:
        title: Box title (e.g., "How the Math Works:")
        steps: Either a single string (preferred, narrative style) or a list of strings
               that will be joined as a flowing paragraph

    Returns:
        A KeepTogether flowable
    """
    if isinstance(steps, list):
        body = " ".join(steps)
    else:
        body = steps

    return build_callout_box(title, body, box_type="math")


def build_opportunity_callout(body_content):
    """
    Build a "The Opportunity:" callout box (HART style, blue background).

    Args:
        body_content: The opportunity narrative text

    Returns:
        A KeepTogether flowable
    """
    return build_callout_box("The Opportunity:", body_content, box_type="insight")


def build_result_callout(body_content):
    """
    Build a "The result:" callout box (HART style, green background).

    Args:
        body_content: The result narrative text

    Returns:
        A KeepTogether flowable
    """
    return build_callout_box("The result:", body_content, box_type="math")


# =============================================================================
# KPI / STAT BOXES — HART Executive Summary & ROI Summary style
# =============================================================================

def build_kpi_row(kpi_items, box_width=None):
    """
    Build a row of KPI stat boxes (HART Executive Summary / ROI Summary style).

    HART style: bordered boxes with large steel blue numbers, gray labels below,
    and optional green/italic sub-text for context (e.g., "+25-65% above current 1.39").

    Args:
        kpi_items: List of tuples. Each can be:
            - (value, label) — simple KPI box
            - (value, label, sublabel) — KPI box with green sub-text
        box_width: Optional width per box. Auto-calculated if None.

    Returns:
        A KeepTogether flowable containing the KPI row
    """
    n = len(kpi_items)
    if box_width is None:
        box_width = (CONTENT_WIDTH - (n - 1) * 6) / n

    cells = []
    for item in kpi_items:
        value = item[0]
        label = item[1]
        sublabel = item[2] if len(item) > 2 else None

        # Auto-scale KPI number to fit box width
        kpi_val_text = str(value)
        kpi_num_font = _auto_font_size(kpi_val_text, (box_width - 12) / 72,
                                        base_size=26, min_size=14)
        kpi_num_style = ParagraphStyle(
            name='_KPINumDynamic',
            fontName=FONT_BOLD,
            fontSize=kpi_num_font,
            leading=kpi_num_font + 4,
            textColor=SPARE_BLUE_DARK,
            alignment=TA_CENTER,
        )

        rows = [
            [Paragraph(kpi_val_text, kpi_num_style)],
            [Paragraph(str(label), STYLES['KPILabel'])],
        ]
        row_heights = [max(34, kpi_num_font + 10), 18]

        if sublabel:
            rows.append([Paragraph(str(sublabel), STYLES['KPISublabel'])])
            row_heights.append(14)

        cell_content = Table(rows, colWidths=[box_width], rowHeights=row_heights)
        cell_content.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), STAT_BG),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('TOPPADDING', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, -1), (-1, -1), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('BOX', (0, 0), (-1, -1), 0.5, TABLE_BORDER),
            ('ROUNDEDCORNERS', [4, 4, 4, 4]),
        ]))
        cells.append(cell_content)

    row_table = Table([cells], colWidths=[box_width + 3] * n)
    row_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 1),
        ('RIGHTPADDING', (0, 0), (-1, -1), 1),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
    ]))

    return KeepTogether([Spacer(1, 6), row_table, Spacer(1, 10)])


def build_kpi_comparison_row(items):
    """
    Build HART cover-page-style KPI boxes showing target vs. achieved.
    For use on interior pages (not cover).

    Args:
        items: List of dicts with keys: label, target, achieved, sublabel (optional)

    Returns:
        A KeepTogether flowable
    """
    n = len(items)
    box_width = (CONTENT_WIDTH - (n - 1) * 6) / n

    cells = []
    for item in items:
        rows_data = [
            [Paragraph(str(item['label']), ParagraphStyle(
                name='_KPICompLabel', fontName=FONT_BOLD, fontSize=8,
                textColor=SECONDARY_TEXT, alignment=TA_CENTER))],
            [Paragraph(f"Target: {item['target']}", ParagraphStyle(
                name='_KPICompTarget', fontName=FONT_REGULAR, fontSize=8,
                textColor=SECONDARY_TEXT, alignment=TA_CENTER))],
            [Paragraph(str(item['achieved']), ParagraphStyle(
                name='_KPICompValue', fontName=FONT_BOLD, fontSize=22,
                textColor=SPARE_BLUE_DARK, alignment=TA_CENTER))],
        ]

        cell_content = Table(rows_data, colWidths=[box_width])
        cell_content.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), STAT_BG),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('TOPPADDING', (0, 0), (-1, 0), 8),
            ('BOTTOMPADDING', (0, -1), (-1, -1), 8),
            ('BOX', (0, 0), (-1, -1), 0.5, TABLE_BORDER),
            ('ROUNDEDCORNERS', [4, 4, 4, 4]),
        ]))
        cells.append(cell_content)

    row_table = Table([cells], colWidths=[box_width + 3] * n)
    row_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 1),
        ('RIGHTPADDING', (0, 0), (-1, -1), 1),
    ]))

    return KeepTogether([Spacer(1, 6), row_table, Spacer(1, 10)])


# =============================================================================
# RFP TRACEABILITY TABLE — HART Section 3 style
# =============================================================================

def build_rfp_traceability_table(requirements, caption=None, table_num=None):
    """
    Build an RFP Requirement Traceability Matrix (HART Section 3 style).

    Args:
        requirements: List of dicts with keys: requirement, spare_implementation
        caption: Optional caption
        table_num: Optional table number

    Returns:
        List of flowables
    """
    headers = ["RFP Requirement", "Spare Implementation"]
    rows = []
    for req in requirements:
        rows.append([
            req.get('requirement', ''),
            req.get('spare_implementation', ''),
        ])

    col_widths = [CONTENT_WIDTH * 0.30, CONTENT_WIDTH * 0.70]

    return build_data_table(headers, rows, col_widths, caption=caption,
                            bold_first_col=True, table_num=table_num)


# =============================================================================
# ROI VALUE DRIVERS TABLE — HART Section 9 style
# =============================================================================

def build_roi_value_drivers_table(drivers, caption=None, table_num=None):
    """
    Build the ROI Value Drivers table (HART Section 9 style).

    Args:
        drivers: List of dicts with keys: driver, annual_value, basis
        caption: Optional caption
        table_num: Optional table number

    Returns:
        List of flowables
    """
    headers = ["ROI Value Driver", "Annual Value", "Basis / Calculation"]
    rows = []
    for d in drivers:
        rows.append([
            d.get('driver', ''),
            str(d.get('annual_value', '')),
            str(d.get('basis', '')),
        ])

    col_widths = [CONTENT_WIDTH * 0.32, CONTENT_WIDTH * 0.18, CONTENT_WIDTH * 0.50]

    return build_data_table(headers, rows, col_widths, caption=caption,
                            table_num=table_num)


# =============================================================================
# FIVE-YEAR FINANCIAL PROJECTION TABLE — HART Section 9 style
# =============================================================================

def build_five_year_table(projections, caption=None, table_num=None):
    """
    Build the Five-Year Financial Projection table (HART Section 9 style).

    Args:
        projections: List of dicts with keys: year, dedicated, deadhead, total, cumulative
        caption: Optional caption
        table_num: Optional table number

    Returns:
        List of flowables
    """
    headers = ["Year", "Dedicated Savings", "Deadhead", "Total Annual", "Cumulative"]
    rows = []
    for p in projections:
        rows.append([
            str(p.get('year', '')),
            str(p.get('dedicated', '')),
            str(p.get('deadhead', '')),
            str(p.get('total', '')),
            str(p.get('cumulative', '')),
        ])

    col_widths = [
        CONTENT_WIDTH * 0.12,
        CONTENT_WIDTH * 0.22,
        CONTENT_WIDTH * 0.18,
        CONTENT_WIDTH * 0.22,
        CONTENT_WIDTH * 0.26,
    ]

    return build_data_table(headers, rows, col_widths, caption=caption,
                            table_num=table_num)


# =============================================================================
# RISK REGISTER TABLE — HART Section 7 style
# =============================================================================

def build_risk_table(risks, caption=None, table_num=None):
    """
    Build the Risk Assessment table (HART Section 7 style).

    Args:
        risks: List of dicts with keys: risk, likelihood, impact, mitigation
        caption: Optional caption
        table_num: Optional table number

    Returns:
        List of flowables
    """
    headers = ["Risk", "Likelihood", "Impact", "Spare Mitigation"]
    rows = []
    for r in risks:
        rows.append([
            r.get('risk', ''),
            r.get('likelihood', ''),
            r.get('impact', ''),
            r.get('mitigation', ''),
        ])

    col_widths = [
        CONTENT_WIDTH * 0.22,
        CONTENT_WIDTH * 0.12,
        CONTENT_WIDTH * 0.10,
        CONTENT_WIDTH * 0.56,
    ]

    return build_data_table(headers, rows, col_widths, caption=caption,
                            table_num=table_num)


# =============================================================================
# ROI CALCULATION HELPERS
# =============================================================================

def calculate_roi_metrics(current_opex_do, current_upt_do, current_vrh_do,
                          current_opex_tx=0, current_upt_tx=0, current_vrh_tx=0,
                          simulated_bpvh=None, cost_escalation_rate=0.05,
                          projection_years=5):
    """
    Calculate ROI metrics from NTD baseline and simulation results.

    Args:
        current_opex_do: DO operating expenses (annual)
        current_upt_do: DO unlinked passenger trips (annual)
        current_vrh_do: DO vehicle revenue hours (annual)
        current_opex_tx: TX operating expenses (annual, default 0)
        current_upt_tx: TX unlinked passenger trips (annual, default 0)
        current_vrh_tx: TX vehicle revenue hours (annual, default 0)
        simulated_bpvh: Simulated boardings per vehicle hour (from Spare Engine)
        cost_escalation_rate: Annual cost increase rate (default 5%)
        projection_years: Number of years for projection (default 5)

    Returns:
        Dict with all calculated metrics
    """
    # Combined baseline
    combined_opex = current_opex_do + current_opex_tx
    combined_upt = current_upt_do + current_upt_tx
    combined_vrh = current_vrh_do + current_vrh_tx

    # Current metrics
    cost_per_trip_do = current_opex_do / current_upt_do if current_upt_do else 0
    cost_per_trip_combined = combined_opex / combined_upt if combined_upt else 0
    cost_per_vrh_do = current_opex_do / current_vrh_do if current_vrh_do else 0
    cost_per_vrh_combined = combined_opex / combined_vrh if combined_vrh else 0
    current_bpvh_do = current_upt_do / current_vrh_do if current_vrh_do else 0
    current_bpvh_combined = combined_upt / combined_vrh if combined_vrh else 0

    result = {
        'current': {
            'do': {
                'opex': current_opex_do,
                'upt': current_upt_do,
                'vrh': current_vrh_do,
                'cost_per_trip': cost_per_trip_do,
                'cost_per_vrh': cost_per_vrh_do,
                'bpvh': current_bpvh_do,
            },
            'tx': {
                'opex': current_opex_tx,
                'upt': current_upt_tx,
                'vrh': current_vrh_tx,
                'cost_per_trip': current_opex_tx / current_upt_tx if current_upt_tx else 0,
                'cost_per_vrh': current_opex_tx / current_vrh_tx if current_vrh_tx else 0,
                'bpvh': current_upt_tx / current_vrh_tx if current_vrh_tx else 0,
            },
            'combined': {
                'opex': combined_opex,
                'upt': combined_upt,
                'vrh': combined_vrh,
                'cost_per_trip': cost_per_trip_combined,
                'cost_per_vrh': cost_per_vrh_combined,
                'bpvh': current_bpvh_combined,
            },
        },
    }

    # Simulated projections (only if BPVH provided)
    if simulated_bpvh:
        projected_vrh = combined_upt / simulated_bpvh
        vrh_reduction = combined_vrh - projected_vrh
        annual_savings = vrh_reduction * cost_per_vrh_combined
        projected_total_cost = projected_vrh * cost_per_vrh_combined
        projected_cost_per_trip = projected_total_cost / combined_upt if combined_upt else 0

        # Five-year projection
        five_year = []
        cumulative = 0
        for year in range(1, projection_years + 1):
            if year <= 2:
                escalated_savings = annual_savings
            else:
                escalated_savings = annual_savings * (1 + cost_escalation_rate) ** (year - 2)
            cumulative += escalated_savings
            five_year.append({
                'year': year,
                'annual_savings': escalated_savings,
                'cumulative': cumulative,
            })

        result['simulated'] = {
            'bpvh': simulated_bpvh,
            'projected_vrh': projected_vrh,
            'vrh_reduction': vrh_reduction,
            'vrh_reduction_pct': (vrh_reduction / combined_vrh * 100) if combined_vrh else 0,
            'annual_savings': annual_savings,
            'projected_cost_per_trip': projected_cost_per_trip,
            'cost_per_trip_reduction': cost_per_trip_combined - projected_cost_per_trip,
            'cost_per_trip_reduction_pct': ((cost_per_trip_combined - projected_cost_per_trip) / cost_per_trip_combined * 100) if cost_per_trip_combined else 0,
            'five_year_projection': five_year,
            'five_year_total': cumulative,
        }

    return result


def _auto_font_size(text, max_width_inches, base_size, min_size=8, font_name=FONT_BOLD):
    """
    Calculate a font size that fits text within max_width_inches.
    Uses a simple heuristic: average char width ≈ fontSize * 0.55 for Helvetica-Bold.

    Args:
        text: The text string to fit
        max_width_inches: Maximum available width in inches
        base_size: Starting (preferred) font size
        min_size: Minimum font size floor
        font_name: Font name (affects width estimate)

    Returns:
        Appropriate font size (float)
    """
    if not text:
        return base_size
    # Helvetica-Bold average char width ≈ 0.55 * fontSize (in points)
    # 1 inch = 72 points
    max_width_pts = max_width_inches * 72
    char_factor = 0.62 if 'Bold' in font_name or font_name == FONT_BOLD else 0.56
    needed_width = len(text) * base_size * char_factor
    if needed_width <= max_width_pts:
        return base_size
    scaled = max_width_pts / (len(text) * char_factor)
    return max(scaled, min_size)


def format_currency(value, decimals=0):
    """Format a number as currency string."""
    if decimals == 0:
        return f"${value:,.0f}"
    return f"${value:,.{decimals}f}"


def format_number(value, decimals=0):
    """Format a number with commas."""
    if decimals == 0:
        return f"{value:,.0f}"
    return f"{value:,.{decimals}f}"


def format_pct(value, decimals=1):
    """Format a number as percentage."""
    return f"{value:,.{decimals}f}%"


# =============================================================================
# CONVENIENCE: FULL REPORT SKELETON (HART structure)
# =============================================================================

def build_report_skeleton(agency_name, date_str, doc_title="Paratransit Software Simulation",
                          cover_kpis=None, cover_stats=None):
    """
    Build a full report skeleton following the HART section structure.
    Returns (doc, elements) — fill in the elements, then build.

    HART report structure:
      Cover Page
      Section 1 — Executive Summary
      Section 2 — Agency Current State Analysis
      Section 3 — Simulation Methodology & Assumptions
      Section 4 — Fleet & Operational Profile
      Section 5 — Detailed Simulation Report
        5a. Trip Analysis
        5b. Geographic Analysis
        5c. Productivity & Cost Analysis — BPVH, Cost Per Trip & ROI
        5d. Passenger Experience Metrics
      Section 6 — Answering the Agency's Key Question
      Section 7 — Risk Assessment
      Section 8 — Trip Manifest Data (if RFP requires)
      Section 9 — ROI Summary
      Section 10 — Conclusions & Next Steps
      Sources & Disclaimer
    """
    filename = f"{agency_name.replace(' ', '_')}_Simulation_Report.pdf"
    doc, elements = create_document(filename, agency_name,
                                     doc_title=doc_title, doc_date=date_str)

    # Cover page
    elements.extend(build_cover_page(agency_name, date_str=date_str,
                                      target_kpis=cover_kpis, stat_boxes=cover_stats))
    elements.append(PageBreak())

    # Section structure matching HART
    sections = [
        ("Executive Summary", 1, 1),
        ("Agency Current State Analysis", 1, 2),
        ("Simulation Methodology & Assumptions", 1, 3),
        ("Fleet & Operational Profile", 1, 4),
        ("Detailed Simulation Report", 1, 5),
        ("5a. Trip Analysis", 2, None),
        ("5b. Geographic Analysis", 2, None),
        ("5c. Productivity & Cost Analysis — BPVH, Cost Per Trip & ROI", 2, None),
        ("5d. Passenger Experience Metrics", 2, None),
        ("Answering the Agency's Key Question", 1, 6),
        ("Risk Assessment", 1, 7),
        ("Trip Manifest Data", 1, 8),
        ("ROI Summary", 1, 9),
        ("Conclusions & Next Steps", 1, 10),
        ("Sources & Disclaimer", 1, None),
    ]

    for title, level, section_num in sections:
        elements.append(section_heading(title, level, section_num=section_num))
        if level == 1:
            elements.append(section_divider())
        elements.append(body_text(f"[{title} content goes here]"))
        if level == 1:
            elements.append(Spacer(1, 8))

    return doc, elements
