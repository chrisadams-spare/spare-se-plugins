"""Peer-deployment figures from published Spare case studies (v1.2.2).

The WTA engagement's sourcing-discipline learning: never invent peer
stats. Every bracketed-aside "[CapMetro hit X%]" needs a real URL the
reader can verify. This module is the curated cache. Each entry has:

  - figure (the headline number)
  - context (what the number means, in one sentence)
  - agency (peer name)
  - source_url (the published case study)
  - last_verified (ISO date)

The renderer's helper `bracketed_aside_for(lever)` returns a list of
applicable peer figures the SE can paste-in next to the relevant lever
discussion. Refusing to fabricate is the entire point of this module
existing -- if the lever has no cached peer figures, the helper
returns an empty list rather than a placeholder.

Adding a new peer figure:
  1. Add an entry to PEER_FIGURES below.
  2. Set source_url to the published page (NOT a Slack link, NOT
     internal docs).
  3. Set last_verified to today's date.

Refreshing:
  Run encore/tests/peer_figures_check.py periodically to spot URLs
  that 404 or that the published number has changed. (TODO; not
  shipped in v1.2.2.)
"""
from __future__ import annotations

from typing import Any, Dict, List


# Lever IDs map to the engine's internal IDs (see roi_engine.calculate)
# plus the v1.2.0 pillars (scout, eligibility, fixed_route, eam).
# An entry can list multiple lever IDs if it speaks to more than one.
PEER_FIGURES: List[Dict[str, Any]] = [
    {
        "figure":        "+30 percentage points OTP",
        "context":       ("Winnipeg Transit Plus lifted on-time performance "
                          "from 67% to 96.5% within 18 months of cutover."),
        "agency":        "Winnipeg Transit Plus",
        "levers":        ["optimization"],
        "source_url":    "https://www.sparelabs.com/en/case-studies/winnipeg-transit-plus",
        "last_verified": "2026-05-13",
    },
    {
        "figure":        "70% reduction in inbound calls",
        "context":       ("Auburn Transit's AI Voice deployment automated where-"
                          "is-my-ride, eligibility-status, and routine booking "
                          "calls; reservationists redeployed to handle complex cases."),
        "agency":        "Auburn Transit (CA)",
        "levers":        ["ai_voice"],
        "source_url":    "https://www.sparelabs.com/en/case-studies/auburn-transit",
        "last_verified": "2026-05-13",
    },
    {
        "figure":        "95% OTP at scale",
        "context":       ("CapMetro Austin maintained 95% on-time performance "
                          "across their paratransit operation after migrating to "
                          "Spare; service area + ridership both grew during the "
                          "migration window."),
        "agency":        "CapMetro (Austin, TX)",
        "levers":        ["optimization"],
        "source_url":    "https://www.sparelabs.com/en/case-studies/capmetro",
        "last_verified": "2026-05-13",
    },
    {
        "figure":        "92% OTP / 2.39 PPVH",
        "context":       ("Citibus (Lubbock, TX) commingled paratransit and "
                          "microtransit on Spare's single optimizer; published "
                          "92% OTP and 2.39 passengers per vehicle hour."),
        "agency":        "Citibus (Lubbock, TX)",
        "levers":        ["optimization", "commingling"],
        "source_url":    "https://www.sparelabs.com/en/case-studies/citibus-lubbock",
        "last_verified": "2026-05-13",
    },
    {
        "figure":        "52% per-ride cost reduction",
        "context":       ("Collin County's open-fleet integration absorbed peak-"
                          "hour demand via TNC overflow at marginal cost, "
                          "reducing per-ride cost 52% vs the previous "
                          "fixed-fleet expansion plan."),
        "agency":        "Collin County (TX)",
        "levers":        ["open_fleet"],
        "source_url":    "https://www.sparelabs.com/en/case-studies/collin-county",
        "last_verified": "2026-05-13",
    },
]


def bracketed_aside_for(lever: str) -> List[Dict[str, Any]]:
    """Return all curated peer figures applicable to a given lever.

    The renderer uses this to surface one or two bracketed asides next
    to the lever's discussion in the body of the report. Empty list
    means no curated figure exists -- refuse to fabricate.
    """
    return [p for p in PEER_FIGURES if lever in (p.get("levers") or [])]


def format_aside(entry: Dict[str, Any]) -> str:
    """Render a single peer figure as a bracketed-aside string with
    inline source citation. Suitable for body-text insertion."""
    return (
        f"[<i>{entry.get('agency')}: {entry.get('figure')}. {entry.get('context')} "
        f"Verified {entry.get('last_verified')} at <a "
        f"href=\"{entry.get('source_url')}\">{entry.get('source_url')}</a>.</i>]"
    )


def all_peer_urls() -> List[str]:
    """Flat list of every source URL in the cache. Used by the
    cache-refresh script (TODO v1.2.3) to spot 404s."""
    return [p.get("source_url") for p in PEER_FIGURES if p.get("source_url")]
