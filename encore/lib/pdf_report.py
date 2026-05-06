"""DEPRECATED. Encore no longer has its own PDF renderer.

All PDF rendering goes through the canonical `se-analysis-report` skill
(originally authored by Chris Adams), which composes the bundled report
template at `encore/skills/se-analysis-report/assets/report-template/
report_template.py` using the brand-correct Poppins typography and
Spare purple palette.

If you find yourself wanting to call `pdf_report.render_report(...)`,
stop and invoke the `se-analysis-report` skill instead. That skill's
SKILL.md body encodes structural decisions and voice rules that don't fit
cleanly in a pre-baked Python renderer, which is why the previous
implementation here kept producing inferior output despite using the
same template.

The single source of visual truth for any PDF this plugin generates is
Chris's `report_template.py`. The single source of structural and voice
truth is Chris's `se-analysis-report/SKILL.md`. Don't bypass either.

For programmatic access to the building blocks (e.g., when building a
new skill that needs ad-hoc PDFs), import the template module directly
and use its public functions. Don't add a wrapper here.

    sys.path.insert(0, '<plugin_root>/skills/se-analysis-report/assets/report-template')
    from report_template import (
        create_document, cover_page_template, interior_page_template,
        build_cover_page, section_heading, section_divider,
        body_text, bullet_list, build_data_table,
        build_callout_box, build_math_callout, build_kpi_row,
        build_kpi_comparison_row, build_rfp_traceability_table,
        build_day_type_table, source_attribution,
    )
"""
from __future__ import annotations


def render_report(*args, **kwargs):
    """DEPRECATED. Raises a clear error pointing to se-analysis-report."""
    raise RuntimeError(
        "encore.lib.pdf_report.render_report is deprecated. The "
        "download-report skill now hands off to se-analysis-report "
        "(Chris Adams' canonical skill) for all PDF rendering. Invoke "
        "the se-analysis-report skill instead, or import the building "
        "blocks from the bundled report_template.py directly."
    )
