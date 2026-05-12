"""Agency-website operational-summary fetcher.

Many transit agencies publish a "by-the-numbers" or "operational summary"
page with the exact figures we need. This module:

  1. Generates a list of candidate URLs for the agency's website.
  2. Pulls each page (via the WebFetch tool exposed by the MCP server -
     this module just returns the candidate URLs and selectors; the
     actual fetch is performed by the MCP server tool because URL access
     and content-restriction policy live there).
  3. After fetch, runs `find_in_operational_summary` against the page
     text to locate the selector-labeled value.

The fetch + scrape split keeps this module pure-Python and testable:
the MCP tool fetches HTML, then calls find_in_operational_summary().
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


# Common operational-summary URL patterns on transit agency sites.
_URL_PATTERNS = [
    "/about/by-the-numbers",
    "/about/operational-summary",
    "/about-us/operational-summary",
    "/about/at-a-glance",
    "/about/operations",
    "/about-us/operations",
    "/who-we-are/by-the-numbers",
    "/about-us/by-the-numbers",
    "/news/operational-summary",
    "/operational-summary",
    "/by-the-numbers",
    "/about",
    "/about-us",
]


def candidate_summary_urls(domain: str) -> List[str]:
    """Return likely operational-summary URLs to try for an agency domain.

    Args:
      domain: e.g. "cdta.org" or "https://cdta.org"
    """
    base = domain.strip().rstrip("/")
    if not base.startswith("http"):
        base = "https://" + base
    return [base + p for p in _URL_PATTERNS]


def find_in_operational_summary(
    *,
    page_text: Optional[str] = None,
    url: Optional[str] = None,
    domain: Optional[str] = None,
    selectors: List[str],
) -> List[Dict[str, Any]]:
    """Locate selector-labeled values in operational-summary HTML/text.

    Args:
      page_text: pre-fetched page text (HTML or rendered). If absent, the
                 function returns selector-only candidates that the caller
                 can dispatch through the MCP server's WebFetch tool.
      url: source URL (for citation).
      domain: agency domain (only used when no page_text and no url).
      selectors: list of label strings to search for, e.g.
                 ["STAR Ridership", "Total Calls Answered"].

    Returns: list of {selector, value, url, confidence} dicts.
    """
    if not page_text:
        # No page yet - return the candidate URLs so the caller can fetch.
        return [
            {"selector": s, "value": None, "url": None, "candidate_urls": candidate_summary_urls(domain) if domain else []}
            for s in selectors
        ]

    out: List[Dict[str, Any]] = []
    # Strip HTML tags for easier matching
    plain = _strip_html(page_text)

    for sel in selectors:
        # Pattern: <selector> [non-digit chars] [number with optional commas/decimals]
        pat = re.compile(
            re.escape(sel) + r"[^\d\-]{0,40}([\$\-]?[0-9][0-9,]*(?:\.[0-9]+)?\s*(?:million|M|K|%)?)",
            re.IGNORECASE,
        )
        m = pat.search(plain)
        if not m:
            continue
        raw = m.group(1).strip()
        val = _parse_value(raw)
        if val is None:
            continue
        out.append({
            "selector": sel,
            "value": val,
            "url": url,
            "raw_match": raw,
            "confidence": 75,
        })

    return out


def _strip_html(html: str) -> str:
    """Drop HTML tags and collapse whitespace."""
    s = re.sub(r"<[^>]+>", " ", html)
    s = re.sub(r"\s+", " ", s)
    return s


def _parse_value(raw: str) -> Optional[Any]:
    s = raw.strip()
    # Million / K / % suffix handling
    suffix_mult = 1.0
    if s.lower().endswith("million") or s.lower().endswith(" m"):
        suffix_mult = 1_000_000.0
        s = re.sub(r"\s*(million|m)\s*$", "", s, flags=re.IGNORECASE)
    elif s.lower().endswith("k"):
        suffix_mult = 1_000.0
        s = s[:-1]
    elif s.endswith("%"):
        s = s[:-1]
    s = s.replace("$", "").replace(",", "").strip()
    if not s:
        return None
    try:
        v = float(s) * suffix_mult
        if v.is_integer():
            return int(v)
        return v
    except ValueError:
        return None
