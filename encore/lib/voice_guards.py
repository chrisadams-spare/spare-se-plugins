"""Shared voice guards for every encore renderer.

Both the financial ROI PDF and the qualitative What We Learned PDF run
these checks before render. The checks are advisory (warnings, never
hard-blocks) because the renderer can produce a useful document even
when warnings fire; the SE clears the warnings before sharing externally.

Two scanners:

    scan_for_forbidden(profile) -> list of hits
        Catches commitment-language phrases the SE cannot put in writing
        without product + legal sign-off. Things like "Spare commits to
        95% OTP" or "Spare guarantees the productivity number."

    scan_for_em_dashes(profile) -> list of hits
        Catches em-dash relics (`--` between words). These read as
        AI-generated. Spare's writing guide bans them in customer-facing
        prose. Rewrite as commas, periods, or parens.

Both scanners walk the profile recursively and return a list of strings
formatted as "  at <path>: '<phrase>' in '<excerpt>...'". Caller surfaces
these to the SE alongside the rendered output.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List


# Commitment-language phrases. The SE cannot put numeric service-level
# commitments in writing without product + legal sign-off. Add to this list
# when a new red-flag phrase shows up in a deal.
FORBIDDEN_PHRASES: List[str] = [
    "spare commits to",
    "spare guarantees",
    "spare promises",
    "guaranteed savings",
    "guaranteed otp",
    "guaranteed productivity",
    "we commit to",                                # generic first-person form
    "we guarantee",
    "100% on-time",                                # impossible-to-achieve claims
    "zero denials guaranteed",
    "will deliver exactly",                        # numeric over-promise
    "is guaranteed to",
]


def scan_for_forbidden(profile: Dict[str, Any]) -> List[str]:
    """Walk every string in the profile, collect any that contains a
    commitment-language phrase. Caller surfaces these to the SE before
    render.

    Returns a list of formatted hit lines, e.g.:
        "  at strategic.top_priorities[0]: 'spare commits to' in '...'"
    """
    hits: List[str] = []

    def walk(node: Any, path: str = "") -> None:
        if isinstance(node, str):
            low = node.lower()
            for phrase in FORBIDDEN_PHRASES:
                if phrase in low:
                    hits.append(
                        f"  at {path}: '{phrase}' in "
                        f"'{node[:120]}{'...' if len(node) > 120 else ''}'"
                    )
        elif isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    walk(profile)
    return hits


# Em-dash relics: literal '--' between words read as AI-generated.
_EM_DASH_RE = re.compile(r"\w\s+--\s+\w")


def scan_for_em_dashes(profile: Dict[str, Any]) -> List[str]:
    """Walk every string in the profile, collect any that contains an
    em-dash relic (`--` between words). Caller surfaces these to the SE
    so they can be rewritten as commas, periods, or parens before render.
    """
    hits: List[str] = []

    def walk(node: Any, path: str = "") -> None:
        if isinstance(node, str):
            if _EM_DASH_RE.search(node):
                hits.append(
                    f"  at {path}: "
                    f"'{node[:120]}{'...' if len(node) > 120 else ''}'"
                )
        elif isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    walk(profile)
    return hits


def run_all(profile: Dict[str, Any]) -> Dict[str, List[str]]:
    """Run every voice guard at once and return a single structured
    result. Convenient for renderers that just want one call.

    Returns:
        {"forbidden_phrases": [...], "em_dashes": [...]}
    """
    return {
        "forbidden_phrases": scan_for_forbidden(profile),
        "em_dashes":         scan_for_em_dashes(profile),
    }
