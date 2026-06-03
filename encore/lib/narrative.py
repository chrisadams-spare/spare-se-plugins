"""Narrative-driven lever ordering (v0.16.0).

The same five-lever engine produces the same numbers regardless of which
narrative an agency cares about. What differs is which lever leads, which
"Where Spare Stands Apart" bullet shows up first, and how much real estate
each section gets. This module encodes that re-ordering.

Two surfaces:

    TAGS_LABELS
        {tag_id: display_label}. Internal IDs stay snake_case so the
        engine can switch on them; SE-facing UI uses the labels.

    LEVER_WEIGHTS
        {lever: {tag: weight}}. The weight expresses how strongly the
        lever serves the narrative tag. HIGH = lead with this lever for
        a deal whose primary tag is this one. MEDIUM = supporting role.
        LOW = present but not emphasized.

    order_levers(narrative_tags, all_levers)
        Returns the lever list re-ordered by weighted score against the
        narrative tags. First tag gets full weight, second 0.5x, etc.

    pick_top_bullets(narrative_tags, bullets, k)
        Same scoring for "Where Spare Stands Apart" bullets. Each bullet
        has a tag-weight map; the top-k by score lead the list, the
        remainder follow in original order.

Design rules:

    1. Narratives can combine. Profile stores a prioritized list; the
       primary frames the cover and lead-in, secondary/tertiary tags
       weight the rest.
    2. Tags are agency-level vocabulary, not engine-level. New tags
       only require updating LEVER_WEIGHTS + TAGS_LABELS, not the
       engine or the report shape.
    3. Reordering is stable - levers with equal scores keep original
       order.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Tag catalog. Internal ID -> SE-facing label.
# ---------------------------------------------------------------------------

TAGS_LABELS: Dict[str, str] = {
    "cost_savings":     "Cost savings / right-sizing",
    "productivity":     "Productivity / PPVH improvement",
    "rider_experience": "Rider experience",
    "modernization":    "Platform modernization",
    "partnership":      "Long-term partnership",
    "compliance":       "Compliance / ADA",
}


def tag_label(tag: str) -> str:
    """SE-facing label for an internal tag ID. Falls back to the ID if
    the tag isn't in the catalog (so new agency-specific tags don't
    cause render failures while the catalog grows)."""
    return TAGS_LABELS.get(tag, tag)


# ---------------------------------------------------------------------------
# Lever-to-narrative weight matrix.
# Weight values are normalized to {3: HIGH, 2: MEDIUM, 1: LOW, 0: unused}.
# ---------------------------------------------------------------------------

H, M, L = 3, 2, 1

LEVER_WEIGHTS: Dict[str, Dict[str, int]] = {
    "optimization": {
        "cost_savings":     M,
        "productivity":     H,
        "rider_experience": M,
        "modernization":    M,
        "partnership":      L,
        "compliance":       L,
    },
    "self_serve": {
        "cost_savings":     L,
        "productivity":     L,
        "rider_experience": H,
        "modernization":    M,
        "partnership":      L,
        "compliance":       M,
    },
    "ai_voice": {
        "cost_savings":     M,
        "productivity":     M,
        "rider_experience": H,
        "modernization":    M,
        "partnership":      L,
        "compliance":       M,
    },
    "commingling": {
        "cost_savings":     M,
        "productivity":     H,
        "rider_experience": L,
        "modernization":    H,
        "partnership":      L,
        "compliance":       L,
    },
    "open_fleet": {
        "cost_savings":     H,
        "productivity":     H,
        "rider_experience": L,
        "modernization":    M,
        "partnership":      M,
        "compliance":       L,
    },
}


# ---------------------------------------------------------------------------
# Profile accessors
# ---------------------------------------------------------------------------

def read_narrative(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return the narrative block as a normalized dict.

    Output shape:
        {
            "seed":  "<free text the SE captured at intake>",
            "tags":  ["cost_savings", "partnership", ...]   # primary-first
        }

    Both fields default to empty if absent. Tags are filtered to known
    catalog IDs so a typo in the YAML doesn't break ordering math (the
    typoed tag is silently ignored; SE catches it at intake review).
    """
    strategic = profile.get("strategic") or {}
    n         = strategic.get("narrative") or {}
    seed      = (n.get("seed") or "").strip()
    raw_tags  = n.get("tags") or []
    if not isinstance(raw_tags, list):
        raw_tags = []
    clean_tags: List[str] = []
    for t in raw_tags:
        if isinstance(t, str) and t.strip() and t.strip() in LEVER_WEIGHTS["optimization"]:
            clean_tags.append(t.strip())
    return {"seed": seed, "tags": clean_tags}


# ---------------------------------------------------------------------------
# Ordering helpers
# ---------------------------------------------------------------------------

def _tag_weights_for(tags: List[str]) -> Dict[str, float]:
    """Convert a prioritized tag list into a {tag: weight} map.
    First tag gets full weight, second 0.6, third 0.36, etc.
    """
    if not tags:
        return {}
    out: Dict[str, float] = {}
    w = 1.0
    for t in tags:
        out[t] = out.get(t, 0) + w
        w *= 0.6
    return out


def score_lever(lever: str, narrative_tags: List[str]) -> float:
    """Compute the weighted score for one lever given the narrative tags."""
    if lever not in LEVER_WEIGHTS:
        return 0.0
    tag_w   = _tag_weights_for(narrative_tags)
    if not tag_w:
        return 0.0
    weights = LEVER_WEIGHTS[lever]
    return sum(weights.get(tag, 0) * w for tag, w in tag_w.items())


def order_levers(narrative_tags: List[str], all_levers: List[str]) -> List[str]:
    """Return levers re-ordered by weighted score against the narrative tags.

    Stable: levers with equal scores preserve their input order. When the
    narrative is empty (no tags), returns the input order untouched.
    """
    if not narrative_tags:
        return list(all_levers)
    scored = [(score_lever(lv, narrative_tags), -i, lv)
              for i, lv in enumerate(all_levers)]
    # Higher score first; negated index keeps stable order for ties.
    scored.sort(reverse=True)
    return [lv for _, _, lv in scored]


# ---------------------------------------------------------------------------
# "Where Spare Stands Apart" reordering. Each bullet carries its own
# tag-weight map (subset of TAGS_LABELS keys -> H/M/L). The renderer
# scores each bullet against the narrative tags and surfaces the top
# ones first.
# ---------------------------------------------------------------------------

def pick_top_bullets(narrative_tags: List[str],
                     bullets: List[Dict[str, Any]],
                     k: Optional[int] = None) -> List[Dict[str, Any]]:
    """Reorder bullets by weighted relevance to the narrative.

    Each bullet is a dict with at least:
        {"text": str, "tags": {tag_id: weight, ...}}

    Returns the bullets in new order. If `k` is given, the top-k bullets
    by score are placed first, with the remainder following in input
    order. If narrative_tags is empty, returns the input order untouched.
    """
    if not narrative_tags:
        return list(bullets)
    tag_w = _tag_weights_for(narrative_tags)
    def _score(b: Dict[str, Any]) -> float:
        bt = b.get("tags") or {}
        return sum(bt.get(tag, 0) * w for tag, w in tag_w.items())
    indexed = list(enumerate(bullets))
    indexed.sort(key=lambda r: (-_score(r[1]), r[0]))
    ordered = [b for _, b in indexed]
    if k is None:
        return ordered
    head = ordered[:k]
    head_ids = {id(b) for b in head}
    tail = [b for b in bullets if id(b) not in head_ids]
    return head + tail
