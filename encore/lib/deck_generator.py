"""CDTA-shaped deck generator for Gamma (v1.3.0).

Produces a Gamma-ready markdown string with explicit card breaks (`---`)
that mirrors the CDTA deck flow (first shipped May 2026). The output is designed for
Gamma's `preserve` text mode so exact numbers and quotes aren't
rewritten by Gamma's prose-pass.

Deck flow (CDTA structure):
  Slide 1   Cover (agency + headline operational figure + recommended)
  Slide 2   Onsite quote (if onsite_completed, verbatim cover quote)
  Slide 3-5 What We Learned summary (3 slides max: day on the floor,
                                     themes, what we saw at each desk)
  Slide 6   What it means: capacity numbers (HEADROOM, RUNWAY, NOTIONAL)
  Slide 7-9 How Spare changes the day (one slide per top-3 lever)
  Slide 10  Working with Spare (post-launch support model)
  Slide 11  Where Spare Stands Apart (top 3 bullets)
  Slide 12  Risks + mitigations (table)
  Slide 13  How we got the numbers (sourcing summary)
  Slide 14  Demand vs Capacity (5-year view)
  Slide 15  Next Steps (action items)

The deck is downstream of an already-rendered profile -- this module
reads from the same shape the PDF renderer consumes. SE generates the
PDF first, then the deck as a companion.

Usage:
    from encore.lib import deck_generator
    md = deck_generator.build_deck_markdown(profile, results, runway_years)
    # Hand to Gamma via the user's Gamma MCP client; Gamma renders the
    # deck and exports pptx for sharing.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


CARD_BREAK = "\n\n---\n\n"


def _fmt_usd(n: float, decimals: int = 0) -> str:
    n = float(n or 0)
    if n >= 1_000_000:
        return f"${n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"${n / 1_000:.0f}K"
    return f"${n:,.{decimals}f}"


def _fmt_int(n: Any) -> str:
    return f"{int(round(float(n or 0))):,}"


def build_deck_markdown(
    profile: Dict[str, Any],
    results: Dict[str, Any],
    *,
    runway_years: float = 0,
    growth_rate_pct: float = 0,
    headroom_trips: int = 0,
) -> str:
    """Build the full CDTA-shaped deck as a Gamma-ready markdown string.

    profile         the same prospect-profile dict the PDF renderer takes
    results         the engine's results dict (scenarios + pillars + totals)
    runway_years    pre-computed (from server.py); pass-through
    growth_rate_pct pre-computed
    headroom_trips  pre-computed trips of annual headroom at midpoint
    """
    agency      = profile.get("agency") or {}
    short_name  = agency.get("short_name") or (agency.get("name") or "").split()[0] or "Agency"
    full_name   = agency.get("name") or "Agency"
    op          = profile.get("operational") or {}
    metadata    = profile.get("metadata") or {}
    discovery   = profile.get("discovery") or {}
    observations = profile.get("observations") or {}
    obs_by_lever = (observations.get("by_lever") or {})
    onsite_completed = bool(metadata.get("onsite_completed")
                            or discovery.get("onsite_completed")
                            or discovery.get("onsite_date"))

    mid     = (results.get("midpoint") or {}).get("total") or {}
    pillars = (results.get("midpoint") or {}).get("pillars") or {}
    levers  = (results.get("midpoint") or {}).get("levers") or {}

    parts: List[str] = []

    # ===== Slide 1: COVER =====
    parts.append(
        f"# Spare × {short_name}\n"
        f"## Capacity & Growth Analysis\n\n"
        f"**Year-1 Headroom: {_fmt_int(headroom_trips)} trips** "
        f"&nbsp;&nbsp;|&nbsp;&nbsp; "
        f"**Demand Runway: {runway_years:.1f} years** at {growth_rate_pct:.1f}% growth\n\n"
        f"_Confidential. For {full_name} leadership._"
    )

    # ===== Slide 2: COVER QUOTE (only when onsite_completed) =====
    cover_quote = (discovery.get("cover") or {}).get("quote") or ""
    cover_attrib = (discovery.get("cover") or {}).get("attribution") or ""
    if onsite_completed and cover_quote:
        parts.append(
            f"> \"{cover_quote}\"\n\n"
            f"_{cover_attrib}_"
        )

    # ===== Slides 3-5: WHAT WE LEARNED summary (onsite only) =====
    if onsite_completed:
        synthesis = (discovery.get("synthesis") or "").strip()
        if synthesis:
            parts.append(
                f"## What We Learned at {short_name}\n\n"
                f"_A day on the floor with the team that runs it._\n\n"
                f"{synthesis}"
            )
        themes = discovery.get("leadership_themes") or []
        if themes:
            theme_md = "## Themes from Leadership\n\n"
            for t in themes:
                theme_md += f"- **{t.get('title', '')}.** {t.get('body', '')}\n"
            parts.append(theme_md.rstrip())
        workflows = discovery.get("workflows") or []
        if workflows:
            wf_md = "## What We Saw at Each Desk\n\n"
            for wf in workflows[:4]:                  # cap at 4 to fit one slide
                wf_md += (f"- **{wf.get('name', '')}.** "
                          f"{wf.get('hero', '')[:120]}\n")
            parts.append(wf_md.rstrip())

    # ===== Slide: WHAT IT MEANS — capacity numbers =====
    parts.append(
        f"## What It Means: The Capacity Math\n\n"
        f"| Metric | Today | With Spare (Midpoint) |\n"
        f"|---|---|---|\n"
        f"| Annual ridership | {_fmt_int(op.get('annual_ridership'))} trips | "
        f"+{_fmt_int(headroom_trips)} trips of annual headroom |\n"
        f"| Demand runway at {growth_rate_pct:.1f}% growth | "
        f"_today's ceiling_ | **{runway_years:.1f} years** absorbed |\n"
        f"| Year-1 notional value | _opportunity cost_ | "
        f"**{_fmt_usd(mid.get('year1', 0))}** |\n\n"
        f"_Dollar figure is opportunity cost — the value of the capacity "
        f"recovered, not a cash budget cut._"
    )

    # ===== Slides 7-9: HOW SPARE CHANGES THE DAY (top-3 levers) =====
    lever_descriptions = {
        "optimization": ("Automation", "Real-time, traffic-aware optimization. "
                          "Routes assemble themselves instead of being rebuilt by hand."),
        "self_serve":   ("Self-Serve Rider App", "Riders book, change, and confirm trips themselves."),
        "ai_voice":     ("AI Voice Intake", "A conversational assistant handles eligible "
                          "call-ins end-to-end."),
        "commingling":  ("Service Commingling", "Paratransit + microtransit on one optimizer."),
        "open_fleet":   ("Open-Fleet Overflow", "Peak-hour demand spills to partner fleets "
                          "at marginal cost."),
    }
    pillar_descriptions = {
        "scout":       ("Scout — Analyst Capacity", "Routine reporting (NTD, "
                        "triannual, eligibility counts) automates the data-"
                        "analyst FTE the agency typically doesn't staff."),
        "eligibility": ("Eligibility — Admin Capacity", "Digitized determinations "
                        "free the admin team for complex cases."),
        "fixed_route": ("Fixed Route", "Supervisor + dispatch capacity recovery, "
                        "route-deviation automation."),
        "eam":         ("Fleet Maintenance (EAM)", "Maintenance efficiency + "
                        "incumbent license retirement."),
    }
    # Sort levers + pillars by midpoint Y1 contribution; take top 3
    scored: List = []
    for lid, info in (levers or {}).items():
        if info.get("applicable"):
            scored.append((info.get("year1") or 0, "lever", lid, info))
    for pid, info in (pillars or {}).items():
        if info.get("applicable"):
            scored.append((info.get("year1") or 0, "pillar", pid, info))
    scored.sort(reverse=True)
    top3 = scored[:3]
    for amount, kind, key, info in top3:
        if kind == "lever":
            label, desc = lever_descriptions.get(key, (key.title(), ""))
        else:
            label, desc = pillar_descriptions.get(key, (key.title(), ""))
        observation = obs_by_lever.get(key)
        body = f"## How Spare Changes the Day — {label}\n\n{desc}\n\n"
        if observation and onsite_completed:
            body += f"**At {short_name}:** _{observation}_\n\n"
        # FTE-equivalent if available
        fte = info.get("fte_equivalent")
        if fte:
            body += f"**FTE-equivalent freed: {fte:.2f}**\n\n"
        body += f"_Year-1 contribution: {_fmt_usd(amount)} notional value._"
        parts.append(body)

    # ===== Slide: WORKING WITH SPARE =====
    parts.append(
        f"## Working with Spare\n\n"
        f"- **Weekly tuning calls through the first 90 days.** Dedicated "
        f"Customer Success Partner + Solutions Engineer on the line. Real-"
        f"time OTP, BPVH, app-adoption reviewed live.\n"
        f"- **Months 4-12: cadence set by {short_name}.** Quarterly business "
        f"reviews default; agencies that want more get more.\n"
        f"- **Year 2+: steady state at the agency's rhythm.** Roadmap input "
        f"meetings on a quarterly cycle; the agency shapes Spare's "
        f"product direction.\n"
        f"- **24/7/365 operational support.** Published response times by "
        f"severity. The CSP owns the relationship; Engineering is one "
        f"channel away."
    )

    # ===== Slide: WHERE SPARE STANDS APART =====
    parts.append(
        f"## Where Spare Stands Apart\n\n"
        f"- **Vertically integrated, one vendor.** Rider app, driver app, "
        f"dispatch console, optimizer, AI Voice, eligibility intake, and "
        f"analytics all built and supported by Spare. Other platforms "
        f"stitch two or three of these from outside vendors.\n"
        f"- **Continuous-tuning commercial model.** Post-launch optimization "
        f"work covered explicitly in the agreement; not a deploy-and-"
        f"handoff vendor.\n"
        f"- **You own your own service.** Zone changes, configuration, and "
        f"reporting happen in the agency's own admin console — no multi-"
        f"week vendor change requests."
    )

    # ===== Slide: RISKS + MITIGATIONS =====
    parts.append(
        f"## Risks + Mitigations\n\n"
        f"| Risk | Likelihood | Mitigation |\n"
        f"|---|---|---|\n"
        f"| OTP ramps slower than projected | Medium | Parallel-run incumbent "
        f"through first 90 days; real-time OTP dashboard; weekly tuning. |\n"
        f"| Operator adoption friction at migration | Medium | Phased rollout; "
        f"in-vehicle training; driver-led champions. |\n"
        f"| Demand spikes beyond projected | Medium | Open-fleet capacity "
        f"available if needed; existing contractor relationships continue. |"
    )

    # ===== Slide: HOW WE GOT THE NUMBERS =====
    parts.append(
        f"## How We Got the Numbers\n\n"
        f"- **{short_name} discovery.** Operational figures, incumbent stack, "
        f"and stated priorities provided directly by the agency.\n"
        f"- **FTA NTD.** Annual ridership and revenue hours from NTD ID "
        f"{agency.get('ntd_id') or '—'}.\n"
        f"- **Spare deployment data.** Per-lever assumptions anchored to "
        f"in-production paratransit deployments at peer agencies. Specific "
        f"references under NDA on request.\n"
        f"- **Open assumptions.** Cost-per-call and per-task minute estimates "
        f"are assumptions, not measured; flagged in the Data Sources "
        f"appendix of the companion PDF."
    )

    # ===== Slide: NEXT STEPS =====
    parts.append(
        f"## Next Steps\n\n"
        f"- Confirm {short_name}'s growth-rate input — replace the estimate "
        f"with measured trips/quarter when available.\n"
        f"- Walk through the per-lever assumptions in the companion PDF; tune "
        f"any that don't match the operations team's read.\n"
        f"- Schedule the technical deep-dive (Spare Engine sim against "
        f"{short_name}'s live manifest)."
    )

    return CARD_BREAK.join(parts)


def write_markdown_to_file(path: str,
                           profile: Dict[str, Any],
                           results: Dict[str, Any],
                           **kwargs) -> str:
    """Convenience: build the deck markdown and write it to disk so the
    SE can paste it into Gamma manually if the MCP integration is
    unavailable. Returns the file path."""
    md = build_deck_markdown(profile, results, **kwargs)
    from pathlib import Path
    Path(path).write_text(md, encoding="utf-8")
    return path
