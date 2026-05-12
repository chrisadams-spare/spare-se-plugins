"""Fetch suggestions + the confirmation contract.

Every value retrieved from a web source must surface to the SE for
confirmation before populating the profile. This module produces the
structured suggestions the artifact (or the chat skill) renders as
"I found X at <url>; accept?" cards.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass
class FetchSuggestion:
    """One suggested value for one field.

    The artifact renders this as a card with:
      - The proposed value
      - The source kind (NTD / agency site / TDP PDF / industry default)
      - A clickable source URL
      - Accept / edit / find-another buttons
    """
    field_name: str
    value: Any
    source_kind: str               # ntd | agency_summary | tdp_pdf | industry_default
    source_url: Optional[str] = None
    source_note: Optional[str] = None
    confidence: float = 0.0        # 0..100

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def suggest_for_field(
    field_name: str,
    *,
    profile: Dict[str, Any],
    ntd_id: Optional[str] = None,
    agency_domain: Optional[str] = None,
    tdp_text: Optional[str] = None,
) -> List[FetchSuggestion]:
    """Try every source-path in the field's spec; return ranked suggestions.

    The caller (artifact or skill) is responsible for surfacing these to
    the SE and writing the accepted suggestion into the profile via
    severity.record_source().
    """
    # Local imports to avoid a circular dependency on field_schema at module load.
    import field_schema
    from . import ntd_fetch, agency_site, tdp_pdf

    spec = field_schema.get(field_name)
    if not spec:
        return []

    suggestions: List[FetchSuggestion] = []

    for path in spec.source_paths:
        if path.kind == "ntd" and ntd_id:
            v = ntd_fetch.fetch_ntd_field(ntd_id, **path.config)
            if v is not None:
                suggestions.append(FetchSuggestion(
                    field_name=field_name,
                    value=v["value"],
                    source_kind="ntd",
                    source_url=v.get("source_url"),
                    source_note=v.get("source_note"),
                    confidence=80,
                ))

        elif path.kind == "agency_summary" and agency_domain:
            hits = agency_site.find_in_operational_summary(
                domain=agency_domain,
                selectors=path.config.get("selectors", []),
            )
            for h in hits:
                suggestions.append(FetchSuggestion(
                    field_name=field_name,
                    value=h["value"],
                    source_kind="agency_summary",
                    source_url=h["url"],
                    source_note=f"Matched '{h['selector']}' on agency operational summary.",
                    confidence=h.get("confidence", 70),
                ))

        elif path.kind == "tdp_pdf" and tdp_text:
            for pat in path.config.get("patterns", []):
                v = tdp_pdf.extract_field_from_pdf(tdp_text, pat)
                if v is not None:
                    suggestions.append(FetchSuggestion(
                        field_name=field_name,
                        value=v,
                        source_kind="tdp_pdf",
                        source_note=f"Matched pattern in uploaded TDP/SRP.",
                        confidence=75,
                    ))

        elif path.kind == "industry_default":
            cfg = path.config
            suggestions.append(FetchSuggestion(
                field_name=field_name,
                value=cfg.get("value"),
                source_kind="industry_default",
                source_note=cfg.get("note") or spec.fallback_source_note,
                confidence=50,
            ))

    # Always offer fallback default last (for minor-severity fields)
    if (spec.fallback_default is not None
            and not any(s.source_kind == "industry_default" for s in suggestions)):
        suggestions.append(FetchSuggestion(
            field_name=field_name,
            value=spec.fallback_default,
            source_kind="industry_default",
            source_note=spec.fallback_source_note,
            confidence=40,
        ))

    # Sort by confidence desc
    suggestions.sort(key=lambda s: s.confidence, reverse=True)
    return suggestions
