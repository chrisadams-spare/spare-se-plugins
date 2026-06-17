"""Severity engine — classify a profile dict into red/amber/green per field.

Consumes the field registry from `field_schema.py` and a profile dict.
Produces a SeverityReport that:
  - The Customize Assumptions artifact renders as colored badges.
  - The `generate_roi_pdf` MCP tool inspects to enforce 'no critical-missing'
    before rendering.
  - The PDF's Section 11 citation table reads to auto-populate sourcing notes
    for any field whose value came from a fallback default.

Three tiers:
  - critical missing  -> blocks PDF
  - important missing -> warns, asterisks, generates with caveat
  - minor missing     -> silently uses fallback, documented in appendix

Sourcing provenance is tracked in profile['sources'][<field>] as a dict
{value, source_kind, source_url?, source_note?}. The severity engine reads
that block to decide whether a present-but-defaulted field still counts as
sourced (it doesn't — it counts as defaulted).
"""
from __future__ import annotations

from dataclasses import dataclass, field as _field
from typing import Any, Dict, List, Optional

import field_schema  # lib/ is on sys.path (see mcp-servers/encore-engine/server.py)


# ---------------------------------------------------------------------------
# Report types
# ---------------------------------------------------------------------------


@dataclass
class FieldStatus:
    name: str
    label: str
    severity: str                   # critical | important | minor
    state: str                      # sourced | needs_input | defaulted
    value: Any = None
    source_kind: Optional[str] = None       # csv_metric | ntd | agency_summary | tdp_pdf | industry_default | user_entered
    source_url: Optional[str] = None
    source_note: Optional[str] = None
    fetch_candidates: List[Dict[str, Any]] = _field(default_factory=list)
    prompt: str = ""                # v0.15.3: actionable next-step text propagated from FieldSpec

    def to_badge(self) -> str:
        """green | amber | red — used by artifact badges."""
        if self.state == "sourced":
            return "green"
        if self.state == "defaulted":
            return "amber"
        # needs_input
        if self.severity == "critical":
            return "red"
        if self.severity == "important":
            return "amber"
        return "amber"


@dataclass
class SeverityReport:
    fields: List[FieldStatus]
    block_pdf: bool
    critical_missing: List[FieldStatus]
    important_missing: List[FieldStatus]
    important_defaulted: List[FieldStatus]
    minor_defaulted: List[FieldStatus]
    sourced: List[FieldStatus]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "block_pdf": self.block_pdf,
            "ready_for_pdf": not self.block_pdf,
            "critical_missing": [_status_to_dict(f) for f in self.critical_missing],
            "important_missing": [_status_to_dict(f) for f in self.important_missing],
            "important_defaulted": [_status_to_dict(f) for f in self.important_defaulted],
            "minor_defaulted": [_status_to_dict(f) for f in self.minor_defaulted],
            "sourced": [_status_to_dict(f) for f in self.sourced],
            "fields": [_status_to_dict(f) for f in self.fields],
        }


def _status_to_dict(s: FieldStatus) -> Dict[str, Any]:
    return {
        "name": s.name,
        "label": s.label,
        "severity": s.severity,
        "state": s.state,
        "value": s.value,
        "badge": s.to_badge(),
        "source_kind": s.source_kind,
        "source_url": s.source_url,
        "source_note": s.source_note,
        "fetch_candidates": s.fetch_candidates,
    }


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def _is_field_in_scope(spec, profile: Dict[str, Any]) -> bool:
    """v1.1.1 scope check. Fields in optional pillars (fixed_route, eam,
    microtransit) are only classified when the agency has that pillar in
    scope. Otherwise they're treated as N/A and excluded from the
    severity gate entirely.

    The "in scope" signal is any one of:
      - top-level `fixed_route` block present                 (FR)
      - `modules.fixed_route: true`                           (FR)
      - top-level `eam` block present                         (EAM)
      - `modules.eam: true`                                   (EAM)
      - top-level `operational.microtransit` block, or
        agency.service_types includes 'microtransit'          (commingling)

    The 'modules' group itself is always classified (it's how the SE
    declares scope).

    Returns True if the field should be classified normally; False if it
    should be skipped.
    """
    op = profile.get("operational") or {}
    modules = profile.get("modules") or {}

    if spec.group == "modules":
        return True

    if spec.group == "fixed_route":
        return bool(profile.get("fixed_route") or modules.get("fixed_route")
                    or op.get("fixed_route"))     # back-compat for v1.1.0 paths
    if spec.group == "eam":
        return bool(profile.get("eam") or modules.get("eam")
                    or op.get("eam"))             # back-compat for v1.1.0 paths
    if spec.group == "microtransit":
        return bool(op.get("microtransit") or
                    "microtransit" in ((profile.get("agency") or {}).get("service_types") or []))
    return True


def classify(profile: Dict[str, Any]) -> SeverityReport:
    """Walk the field registry, classify each field's state, return a SeverityReport."""
    sources_block = profile.get("sources") or {}
    fields: List[FieldStatus] = []

    for spec in field_schema.all_fields():
        if not _is_field_in_scope(spec, profile):
            # Pillar not in scope for this profile; skip entirely.
            continue
        value = field_schema.read_path(profile, spec.name)
        source_record = sources_block.get(spec.name) or {}
        state, source_kind, source_url, source_note = _classify_one(spec, value, source_record)

        # If the value is missing but the spec has fetch sources, list them as candidates
        candidates = []
        if state == "needs_input":
            for sp in spec.source_paths:
                candidates.append({
                    "kind": sp.kind,
                    "config": sp.config,
                })

        fields.append(FieldStatus(
            name=spec.name,
            label=spec.label,
            severity=spec.severity,
            state=state,
            value=value,
            source_kind=source_kind,
            source_url=source_url,
            source_note=source_note,
            fetch_candidates=candidates,
            prompt=getattr(spec, "prompt", "") or "",
        ))

    critical_missing = [f for f in fields if f.severity == "critical" and f.state == "needs_input"]
    important_missing = [f for f in fields if f.severity == "important" and f.state == "needs_input"]
    important_defaulted = [f for f in fields if f.severity == "important" and f.state == "defaulted"]
    minor_defaulted = [f for f in fields if f.severity == "minor" and f.state == "defaulted"]
    sourced = [f for f in fields if f.state == "sourced"]

    block_pdf = len(critical_missing) > 0

    return SeverityReport(
        fields=fields,
        block_pdf=block_pdf,
        critical_missing=critical_missing,
        important_missing=important_missing,
        important_defaulted=important_defaulted,
        minor_defaulted=minor_defaulted,
        sourced=sourced,
    )


def _classify_one(spec, value: Any, source_record: Dict[str, Any]):
    """Return (state, source_kind, source_url, source_note) for one field."""
    if value is None or value == "" or value == []:
        # Field is missing. If minor with a fallback, treat as defaulted.
        if spec.severity == "minor" and spec.fallback_default is not None:
            return ("defaulted", "industry_default", None, spec.fallback_source_note)
        return ("needs_input", None, None, None)

    # Value is present. Classify by how it got there.
    if source_record:
        kind = source_record.get("source_kind")
        if kind == "industry_default":
            return ("defaulted", "industry_default",
                    source_record.get("source_url"),
                    source_record.get("source_note") or spec.fallback_source_note)
        return ("sourced",
                kind or "user_entered",
                source_record.get("source_url"),
                source_record.get("source_note"))

    # Value present but no provenance record. Assume SE entered it.
    return ("sourced", "user_entered", None, None)


# ---------------------------------------------------------------------------
# Apply defaults
# ---------------------------------------------------------------------------


def apply_minor_defaults(profile: Dict[str, Any]) -> List[str]:
    """For every minor-severity field with a fallback_default that's missing
    from the profile, write the default value and record the sourcing.

    v1.1.1: respects the same scope check as `classify` -- minor defaults
    for fields in optional pillars (FR, EAM) are NOT written unless that
    pillar is in scope for the profile. Otherwise writing the default
    would create the pillar block out of nothing, triggering downstream
    classification of every field in that group.

    Returns the list of field names that received a default. Idempotent.
    """
    applied: List[str] = []
    sources_block = profile.setdefault("sources", {})

    for spec in field_schema.by_severity("minor"):
        if spec.fallback_default is None:
            continue
        if not _is_field_in_scope(spec, profile):
            continue
        if field_schema.has_path(profile, spec.name):
            continue
        field_schema.write_path(profile, spec.name, spec.fallback_default)
        sources_block[spec.name] = {
            "value": spec.fallback_default,
            "source_kind": "industry_default",
            "source_note": spec.fallback_source_note,
        }
        applied.append(spec.name)

    return applied


# ---------------------------------------------------------------------------
# Sourcing helpers
# ---------------------------------------------------------------------------


def record_source(
    profile: Dict[str, Any],
    field_name: str,
    *,
    value: Any,
    source_kind: str,
    source_url: Optional[str] = None,
    source_note: Optional[str] = None,
) -> None:
    """Write a value AND its provenance into the profile. Call this from
    ingest and fetch layers so the severity engine + appendix table see
    full source detail."""
    field_schema.write_path(profile, field_name, value)
    sources = profile.setdefault("sources", {})
    sources[field_name] = {
        "value": value,
        "source_kind": source_kind,
        "source_url": source_url,
        "source_note": source_note,
    }
