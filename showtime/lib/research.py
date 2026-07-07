"""Agency research helpers.

Used by the create-simulation skill when the target test-only org is missing
fleets, services, or zones and the SE doesn't have specs to provide. The
helpers in this module:

  - look up an agency by name on transit.land / MobilityData catalog
  - fetch and parse GTFS feeds for service area + route shapes
  - scrape agency websites for hours / fleet info (best-effort)

This is v0.1 scaffolding. The functions below sketch the right shape but
defer concrete implementation to v0.2 — the skill itself does the actual
web searches and orchestrates parsing using its own search/fetch capabilities.

Why scaffold rather than implement: web research benefits enormously from
LLM judgment (which page actually has the hours? what's a reasonable fleet
size for this population?). Hard-coding heuristics here would be brittle.
The skill prompt drives the research; this module is the place to factor
out reusable bits as patterns emerge.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class AgencyProfile:
    name: str
    jurisdiction: Optional[str] = None
    population: Optional[int] = None
    services_offered: List[str] = None  # type: ignore[assignment]
    gtfs_feed_url: Optional[str] = None
    confidence: Dict[str, str] = None  # type: ignore[assignment]
    sources: List[str] = None  # type: ignore[assignment]


def lookup_agency(name: str) -> Optional[AgencyProfile]:
    """Look up an agency by name across public registries.

    Returns a partial AgencyProfile if found; None if no match.

    v0.2 will hit:
      - https://api.transit.land/api/v2/rest/operators?search=<name>
      - https://database.mobilitydata.org/ catalog
      - Direct web search as fallback

    For v0.1, this is a stub. The skill prompt does the research with its own
    tools.
    """
    raise NotImplementedError("Use the create-simulation skill's research workflow directly in v0.1")


def fetch_gtfs_feed_metadata(feed_url: str) -> Dict[str, Any]:
    """Download a GTFS feed, parse feed_info.txt, return last-updated and basic stats.

    Returns:
        {
            "feed_publisher_name": str,
            "feed_publisher_url": str,
            "feed_lang": str,
            "feed_start_date": "YYYYMMDD",
            "feed_end_date": "YYYYMMDD",
            "feed_version": str,
            "route_count": int,
            "stop_count": int,
            "shape_count": int,
        }

    v0.2: implement by streaming the .zip and reading feed_info.txt + counting
    rows in routes.txt / stops.txt / shapes.txt. For now, derive zones from
    GTFS via the create-simulation skill's research workflow and
    org_client.create_zone().
    """
    raise NotImplementedError("Wire in v0.2")


def estimate_fleet_size(population: int, modes: List[str]) -> int:
    """Rule-of-thumb fleet sizing by service-area population.

    Heuristic (very rough):
        < 10,000 pop: 2-4 vehicles
        10,000-25,000: 5-12
        25,000-100,000: 15-40
        100,000-500,000: 40-150
        > 500,000: 150-500+

    Adjust upward if multiple modes are listed.
    """
    if population < 10_000:
        base = 3
    elif population < 25_000:
        base = 8
    elif population < 100_000:
        base = 25
    elif population < 500_000:
        base = 80
    else:
        base = 200

    multimodal_factor = 1.0 + 0.3 * (len(modes) - 1)
    return max(2, int(base * multimodal_factor))


def confidence_label(score: float) -> str:
    """Map a 0..1 confidence score to a human label."""
    if score >= 0.8:
        return "high"
    if score >= 0.5:
        return "medium"
    return "low"
