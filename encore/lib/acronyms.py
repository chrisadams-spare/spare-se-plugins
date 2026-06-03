"""Shared acronym glossary for the encore plugin.

Used by every encore renderer that produces customer-facing prose. The
canonical dictionary lives here so the ROI PDF, the What We Learned PDF,
and any future renderer share one source of truth.

Two API surfaces:

    GLOSSARY -- the dict of {acronym: full-name}. Read-only by convention.

    Expander() -- a small stateful helper that scans prose for acronyms
    and expands them at first use. Each render builds one Expander; every
    customer-facing string passes through `expander(text)` before reaching
    the template. The first occurrence of "BPVH" becomes "Boardings Per
    Vehicle Hour (BPVH)"; subsequent occurrences stay as "BPVH".

Design rules:

    1. Acronyms in the glossary expand once per document. Subsequent uses
       are left bare so the prose doesn't drown in parentheticals.
    2. Acronyms NOT in the glossary are left untouched. The glossary is
       additive; nothing surprising happens to unknown tokens.
    3. The expander matches whole-word, case-sensitive. "STAR" the
       service brand is NOT in the glossary, so it stays "STAR" -- no
       false expansion to "Specialized Transportation Around the Region"
       or similar. Service brand names belong in strategic.naming, not
       here.
    4. Acronyms inside HTML tags (e.g. inside <b>...</b>) are still
       expanded; the regex is content-aware enough to skip the tag itself.
"""
from __future__ import annotations

import re
from typing import Optional


# The canonical glossary. Mirror with the same keys used by what_we_learned.py;
# that file imports from here in v0.15.1+.
GLOSSARY: dict[str, str] = {
    # Federal / regulatory
    "NTD":  "National Transit Database",
    "FTA":  "Federal Transit Administration",
    "ADA":  "Americans with Disabilities Act",
    "RFP":  "Request for Proposal",
    "RFI":  "Request for Information",
    "TDP":  "Transit Development Plan",
    "FY":   "Fiscal Year",

    # Operational metrics
    "BPVH": "Boardings Per Vehicle Hour",
    "PPVH": "Passengers Per Vehicle Hour",
    "VRH":  "Vehicle Revenue Hours",
    "VH":   "Vehicle Hours",
    "OTP":  "On-Time Performance",
    "DR":   "Demand Response",
    "MB":   "Motorbus",

    # Service / operating modes
    "DO":   "Directly Operated",
    "PT":   "Purchased Transportation",

    # Roles / partners
    "TNC":  "Transportation Network Company",
    "CSP":  "Customer Success Partner",
    "SOP":  "Standard Operating Procedure",

    # Spare / commercial
    "AE":   "Account Executive",
    "SE":   "Solutions Engineer",
    "BDR":  "Business Development Representative",
}


# Acronyms we deliberately do NOT expand even though they sometimes look
# expandable. Reserved for service brand names or terms that are agency-
# specific and should never get a generic expansion.
_NEVER_EXPAND: set[str] = {
    "STAR",        # CDTA service brand (handled by strategic.naming)
    "FLEX",        # CDTA service brand (handled by strategic.naming)
    "PASS",        # Trapeze product name
}


# Regex matches whole-word uppercase acronyms (2-5 letters, all caps).
# Allows an optional trailing lowercase 's' to handle plurals (SOPs, OTPs).
# The plural is preserved in the expanded form: "Standard Operating
# Procedures (SOPs)" rather than "Standard Operating Procedure (SOP)s".
_ACRO_RE = re.compile(r"\b([A-Z]{2,5})(s?)\b(?!')")


class Expander:
    """Stateful first-use expander for one document.

    Usage:

        expand = Expander()
        para_1 = expand("BPVH is the headline operational metric.")
        # -> "Boardings Per Vehicle Hour (BPVH) is the headline operational metric."
        para_2 = expand("BPVH on most paratransit deployments runs ~2.0.")
        # -> "BPVH on most paratransit deployments runs ~2.0."

    The Expander tracks which acronyms have been seen in this document
    and only expands first occurrence. Pass the SAME Expander instance to
    every string in one render so the doc reads consistently.
    """

    def __init__(self, glossary: Optional[dict[str, str]] = None,
                 never_expand: Optional[set[str]] = None):
        self._glossary = dict(glossary if glossary is not None else GLOSSARY)
        self._never = set(never_expand if never_expand is not None else _NEVER_EXPAND)
        self._seen: set[str] = set()

    def __call__(self, text: str) -> str:
        if not text or not isinstance(text, str):
            return text

        def _sub(m: re.Match) -> str:
            acro    = m.group(1)
            plural  = m.group(2) or ""
            if acro in self._never:
                return acro + plural
            if acro not in self._glossary:
                return acro + plural
            if acro in self._seen:
                return acro + plural
            self._seen.add(acro)
            full = self._glossary[acro]
            # For plurals, pluralize the expansion sensibly. The common
            # case is "Standard Operating Procedure" -> "Standard
            # Operating Procedures (SOPs)". Pluralize the last word of the
            # full form when the acronym carries a trailing 's'.
            if plural:
                words = full.split()
                if words:
                    last = words[-1]
                    # Simple pluralization rules; safe defaults.
                    if last.endswith(("s", "x", "z", "ch", "sh")):
                        words[-1] = last + "es"
                    elif last.endswith("y") and len(last) > 1 and last[-2] not in "aeiou":
                        words[-1] = last[:-1] + "ies"
                    else:
                        words[-1] = last + "s"
                full_plural = " ".join(words)
                return f"{full_plural} ({acro}{plural})"
            return f"{full} ({acro})"

        return _ACRO_RE.sub(_sub, text)

    def reset(self) -> None:
        """Clear the seen-set. Call between renders to start fresh."""
        self._seen.clear()

    def seen(self) -> set[str]:
        """Read-only view of acronyms expanded in this document."""
        return set(self._seen)


# Convenience: a module-level factory so callers can just import and use.
def expander(glossary: Optional[dict[str, str]] = None) -> Expander:
    """Build a fresh Expander. Each render should call this once."""
    return Expander(glossary=glossary)
