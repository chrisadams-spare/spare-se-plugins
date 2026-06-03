"""Prospect profile read/write — v0.9.0 schema.

Each prospect that intake walks through gets one YAML file at:

    ~/.encore/prospects/<slug>.yaml

Schema v2 (was v1, bumped because of the new `assumptions` block):

    agency:
        name: "Hillsborough Area Regional Transit"
        ntd_id: "40041"
        city: "Tampa"
        state: "FL"
        service_types: ["paratransit", "fixed_route"]
    operational:
        annual_ridership: 267149
        annual_vehicle_hours: 151283
        annual_call_volume: 1350000
        cost_per_vehicle_hour: 95
        cost_per_call: 5
    strategic:
        top_priorities:
            - "Improve OTP from 88% to 92%"
            - "Replace aging Trapeze platform"
        competitor: "Trapeze"
        # Optional `naming` block. Used by the ROI report builder to
        # render agency-specific vocabulary (service brand names,
        # incumbent platform names, rider-call language mix, regional
        # regulatory context). Every field is optional; absent values
        # fall back to generic phrasing in the report prose.
        naming:
            paratransit_service:    "STAR"          # service brand for paratransit
            microtransit_service:   "FLEX"          # service brand for microtransit
            incumbent_paratransit:  "Trapeze"       # current paratransit platform
            incumbent_microtransit: "Moovit"        # current microtransit platform
            call_languages:                          # rider-call language mix
                - "Arabic"
                - "Spanish"
                - "Hindi"
                - "Mandarin"
            regional_descriptor:    "New York"      # used in regulatory-context prose
    assumptions:                         # NEW in schema v2
        # Cost parameters (feed the engine)
        cost_per_vehicle_hour: 95
        cost_per_call: 5
        # OTP measurement (metadata only - documented in report Methodology;
        # used by csv_ingest when computing OTP from a manifest)
        otp_window_minutes: 15
        penalize_early_arrivals: true
        # Per-lever overrides (set by tune-assumptions). Optional; only the
        # fields a user explicitly tuned appear here. Engine merges these
        # over the scenario presets at calculation time.
        lever_overrides:
            optimization:
                improvement_percent: 12
            self_serve:
                app_adoption_long_run: 0.50
    metadata:
        intake_completed_at: "2026-05-06T15:24:00"
        ntd_source: "fta_live"
        intake_user: "oskar.dunklee@spare.com"
        schema_version: 3
        manifest_summary: {...}          # populated by csv_ingest.merge_into_profile
        # NEW in v3. Flips to true after a Spare team has been onsite.
        # Gates `build-what-we-learned` (the qualitative companion PDF
        # refuses to render before onsite). Also drives the ROI report's
        # lever-table prose: post-onsite uses agency-voiced observations
        # from observations.by_lever; pre-onsite uses data-driven prose
        # composed from operational metrics + sim outputs.
        onsite_completed: false
        onsite_date:      null           # ISO date, populated when flag flips
    observations:                        # NEW in v3 - populated post-onsite
        by_lever:
            optimization:   null         # SE drops in the verbatim observation
            self_serve:     null         #   e.g. "Mike said reservationists hop
            ai_voice:       null         #   4 systems to validate one address"
            commingling:    null
            open_fleet:     null
        # Post-onsite metric updates. Each entry is {field, value, note};
        # the engine applies these on top of the baseline before render so
        # the post-onsite ROI reflects the corrected numbers.
        new_metrics: []
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


SCHEMA_VERSION = 3


# Default assumption values for new profiles (DS tool defaults at v0.9)
DEFAULT_ASSUMPTIONS: Dict[str, Any] = {
    "cost_per_vehicle_hour":   95,
    "cost_per_call":           5,
    "otp_window_minutes":      15,
    "penalize_early_arrivals": True,
    "lever_overrides":         {},
}


def profiles_dir() -> Path:
    override = os.environ.get("ENCORE_PROFILES_DIR")
    if override:
        return Path(override)
    return Path.home() / ".encore" / "prospects"


def slugify(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "unnamed-prospect"


def profile_path(slug: str) -> Path:
    return profiles_dir() / f"{slug}.yaml"


# -- Read / write -------------------------------------------------------------


def save_profile(slug: str, profile: Dict[str, Any]) -> Path:
    try:
        import yaml
    except ImportError as e:
        raise RuntimeError(
            "PyYAML is required to save profiles. "
            "Install with: pip install pyyaml --break-system-packages"
        ) from e

    profile = _ensure_schema(profile)
    p = profile_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.dump(profile, sort_keys=False, allow_unicode=True))
    return p


def load_profile(slug: str) -> Optional[Dict[str, Any]]:
    try:
        import yaml
    except ImportError as e:
        raise RuntimeError(
            "PyYAML is required to load profiles. "
            "Install with: pip install pyyaml --break-system-packages"
        ) from e

    p = profile_path(slug)
    if not p.exists():
        return None
    profile = yaml.safe_load(p.read_text())
    return _migrate_if_needed(profile)


def list_profiles() -> List[Dict[str, Any]]:
    d = profiles_dir()
    if not d.exists():
        return []
    out = []
    for p in d.glob("*.yaml"):
        try:
            data = load_profile(p.stem) or {}
        except Exception:
            continue
        agency = data.get("agency") or {}
        meta = data.get("metadata") or {}
        out.append({
            "slug":                p.stem,
            "agency_name":         agency.get("name"),
            "city":                agency.get("city"),
            "state":               agency.get("state"),
            "intake_completed_at": meta.get("intake_completed_at"),
            "schema_version":      meta.get("schema_version", 1),
            "path":                str(p),
        })
    out.sort(key=lambda r: r["intake_completed_at"] or "", reverse=True)
    return out


def delete_profile(slug: str) -> bool:
    p = profile_path(slug)
    if not p.exists():
        return False
    p.unlink()
    return True


# -- Schema helpers -----------------------------------------------------------


def _ensure_schema(profile: Dict[str, Any]) -> Dict[str, Any]:
    profile = dict(profile)
    meta = dict(profile.get("metadata") or {})
    meta["schema_version"] = SCHEMA_VERSION
    meta.setdefault("intake_completed_at", datetime.now().isoformat(timespec="seconds"))
    # v3: onsite gating fields. Default to "not onsited yet" so brand-new
    # profiles can't accidentally trigger build-what-we-learned without an
    # explicit flag flip.
    meta.setdefault("onsite_completed", False)
    meta.setdefault("onsite_date",      None)
    profile["metadata"] = meta

    # Ensure assumptions block exists with all defaults
    assumptions = dict(profile.get("assumptions") or {})
    for k, v in DEFAULT_ASSUMPTIONS.items():
        assumptions.setdefault(k, v if not isinstance(v, dict) else dict(v))
    profile["assumptions"] = assumptions

    # v3: observations namespace for post-onsite findings.
    observations = dict(profile.get("observations") or {})
    by_lever = dict(observations.get("by_lever") or {})
    for lever in ("optimization", "self_serve", "ai_voice", "commingling", "open_fleet"):
        by_lever.setdefault(lever, None)
    observations["by_lever"] = by_lever
    observations.setdefault("new_metrics", [])
    profile["observations"] = observations

    return profile


def _migrate_if_needed(profile: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if profile is None:
        return None
    meta = profile.get("metadata") or {}
    version = meta.get("schema_version", 1)
    if version >= SCHEMA_VERSION:
        return profile

    op = profile.get("operational") or {}

    # v1 -> v2: synthesize the assumptions block from operational defaults.
    if version < 2:
        profile.setdefault("assumptions", {})
        asm = profile["assumptions"]
        asm.setdefault("cost_per_vehicle_hour", op.get("cost_per_vehicle_hour", 95))
        asm.setdefault("cost_per_call",         op.get("cost_per_call", 5))
        asm.setdefault("otp_window_minutes",    DEFAULT_ASSUMPTIONS["otp_window_minutes"])
        asm.setdefault("penalize_early_arrivals", DEFAULT_ASSUMPTIONS["penalize_early_arrivals"])
        asm.setdefault("lever_overrides",       {})

    # v2 -> v3: add the onsite-gating metadata fields and the observations
    # namespace. Old profiles default to "not onsited" so the gate on
    # build-what-we-learned is conservatively closed. SE flips the flag
    # explicitly after the onsite happens.
    if version < 3:
        meta.setdefault("onsite_completed", False)
        meta.setdefault("onsite_date",      None)
        profile.setdefault("observations", {
            "by_lever": {
                "optimization":  None,
                "self_serve":    None,
                "ai_voice":      None,
                "commingling":   None,
                "open_fleet":    None,
            },
            "new_metrics": [],
        })

    meta["schema_version"] = SCHEMA_VERSION
    profile["metadata"] = meta
    return profile


# -- Resolve a profile from free-text user input ------------------------------


def resolve_profile(query: str) -> Optional[Dict[str, Any]]:
    candidates = list_profiles()
    if not candidates:
        return None
    direct = load_profile(query)
    if direct is not None:
        direct["_slug"] = query
        return direct
    s = slugify(query)
    if s != query:
        direct = load_profile(s)
        if direct is not None:
            direct["_slug"] = s
            return direct
    q = query.lower().strip()
    for c in candidates:
        name = (c.get("agency_name") or "").lower()
        if q == name or q in name or name in q:
            full = load_profile(c["slug"]) or {}
            full["_slug"] = c["slug"]
            return full
    return None


# -- Helpers for downstream skills --------------------------------------------


def calculation_inputs(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Pull the engine inputs from a profile, applying assumptions overrides."""
    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    asm = profile.get("assumptions") or {}
    return {
        "client_name":            agency.get("name", "(unnamed)"),
        "annual_ridership":       op.get("annual_ridership"),
        "annual_vehicle_hours":   op.get("annual_vehicle_hours"),
        "annual_call_volume":     op.get("annual_call_volume"),
        # Assumptions block wins over operational block (it's the source of
        # truth for the customize-assumptions surface).
        "cost_per_vehicle_hour":  asm.get("cost_per_vehicle_hour",
                                          op.get("cost_per_vehicle_hour", 95)),
        "cost_per_call":          asm.get("cost_per_call",
                                          op.get("cost_per_call", 5)),
        "service_types":          agency.get("service_types") or ["paratransit"],
    }


def lever_overrides(profile: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Return the user's per-lever assumption overrides (may be empty)."""
    return (profile.get("assumptions") or {}).get("lever_overrides") or {}


def set_assumption(profile: Dict[str, Any], key: str, value: Any) -> Dict[str, Any]:
    """Set a top-level assumption (cost_per_vh, otp_window, etc.)."""
    profile = dict(profile)
    asm = dict(profile.get("assumptions") or {})
    asm[key] = value
    profile["assumptions"] = asm
    return profile


def set_lever_override(profile: Dict[str, Any], lever: str, key: str, value: Any) -> Dict[str, Any]:
    """Set a per-lever override (e.g. optimization.improvement_percent = 12)."""
    profile = dict(profile)
    asm = dict(profile.get("assumptions") or {})
    overrides = dict(asm.get("lever_overrides") or {})
    lever_dict = dict(overrides.get(lever) or {})
    lever_dict[key] = value
    overrides[lever] = lever_dict
    asm["lever_overrides"] = overrides
    profile["assumptions"] = asm
    return profile


def missing_required_fields(profile: Dict[str, Any]) -> List[str]:
    op = profile.get("operational") or {}
    missing = []
    if not op.get("annual_ridership"):
        missing.append("operational.annual_ridership")
    if not op.get("annual_vehicle_hours"):
        missing.append("operational.annual_vehicle_hours")
    return missing
