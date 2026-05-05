"""Prospect profile read/write.

Each prospect that intake walks through gets one YAML file at:

    ~/.encore/prospects/<slug>.yaml

The profile is the single source of truth for every other encore skill.
roi-quick, roi-detailed, tune-assumptions, and download-report all read
from this file rather than re-prompting the user. Intake writes it once;
everything downstream consumes it.

Schema (v1):

    agency:
        name: "Whitehorse Transit"
        ntd_id: "9001"            # optional
        city: "Whitehorse"
        state: "YT"
        service_types: ["paratransit"]
    operational:
        annual_ridership: 180000
        annual_vehicle_hours: 65000
        annual_call_volume: 1250000
        cost_per_vehicle_hour: 95
        cost_per_call: 5
    strategic:
        top_priorities: ["OTP improvement", "replace Trapeze"]
        competitor: "Trapeze"      # optional
    metadata:
        intake_completed_at: "2026-05-05T10:24:00"
        ntd_source: "fta_live"     # fta_live | bundled | manual
        intake_user: "oskar.dunklee@spare.com"
        schema_version: 1
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


SCHEMA_VERSION = 1


def profiles_dir() -> Path:
    """Where prospect profiles live. Override with $ENCORE_PROFILES_DIR for tests."""
    override = os.environ.get("ENCORE_PROFILES_DIR")
    if override:
        return Path(override)
    return Path.home() / ".encore" / "prospects"


def slugify(name: str) -> str:
    """Make a safe filename slug from an agency name.

    'Whitehorse Transit' -> 'whitehorse-transit'
    'CARTA (Charleston)' -> 'carta-charleston'
    """
    s = name.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)       # drop punctuation
    s = re.sub(r"[\s_]+", "-", s)        # collapse whitespace to hyphens
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "unnamed-prospect"


def profile_path(slug: str) -> Path:
    return profiles_dir() / f"{slug}.yaml"


# -- Read / write -------------------------------------------------------------


def save_profile(slug: str, profile: Dict[str, Any]) -> Path:
    """Write a profile to disk. Returns the path written."""
    try:
        import yaml
    except ImportError as e:
        raise RuntimeError(
            "PyYAML is required to save profiles. Install with: "
            "pip install pyyaml --break-system-packages"
        ) from e

    profile = dict(profile)
    meta = dict(profile.get("metadata") or {})
    meta.setdefault("schema_version", SCHEMA_VERSION)
    meta.setdefault("intake_completed_at", datetime.now().isoformat(timespec="seconds"))
    profile["metadata"] = meta

    p = profile_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.dump(profile, sort_keys=False, allow_unicode=True))
    return p


def load_profile(slug: str) -> Optional[Dict[str, Any]]:
    """Read a profile from disk. Returns None if not found."""
    try:
        import yaml
    except ImportError as e:
        raise RuntimeError(
            "PyYAML is required to load profiles. Install with: "
            "pip install pyyaml --break-system-packages"
        ) from e

    p = profile_path(slug)
    if not p.exists():
        return None
    return yaml.safe_load(p.read_text())


def list_profiles() -> List[Dict[str, Any]]:
    """Return a summary of every profile on disk, newest first."""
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
            "slug": p.stem,
            "agency_name": agency.get("name"),
            "city": agency.get("city"),
            "state": agency.get("state"),
            "intake_completed_at": meta.get("intake_completed_at"),
            "path": str(p),
        })
    out.sort(key=lambda r: r["intake_completed_at"] or "", reverse=True)
    return out


def delete_profile(slug: str) -> bool:
    """Remove a profile from disk. Returns True if it existed."""
    p = profile_path(slug)
    if not p.exists():
        return False
    p.unlink()
    return True


# -- Resolve a profile from free-text user input ------------------------------


def resolve_profile(query: str) -> Optional[Dict[str, Any]]:
    """Find the most likely profile for a free-text user query.

    Tries (in order):
      1. Exact slug match.
      2. Slugified query match.
      3. Substring match against the agency_name in any saved profile.

    Returns the loaded profile dict (with `_slug` injected), or None.
    """
    candidates = list_profiles()
    if not candidates:
        return None

    # Exact slug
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
    """Pull just the fields roi_engine.calculate() needs out of a profile.

    Lets a downstream skill do:

        from profile import load_profile, calculation_inputs
        result = roi_engine.calculate(**calculation_inputs(load_profile(slug)),
                                      levers=scenarios.get_scenario("midpoint"))
    """
    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    return {
        "client_name": agency.get("name", "(unnamed)"),
        "annual_ridership": op.get("annual_ridership"),
        "annual_vehicle_hours": op.get("annual_vehicle_hours"),
        "annual_call_volume": op.get("annual_call_volume"),
        "cost_per_vehicle_hour": op.get("cost_per_vehicle_hour", 95),
        "cost_per_call": op.get("cost_per_call", 5),
        "service_types": agency.get("service_types") or ["paratransit"],
    }


def missing_required_fields(profile: Dict[str, Any]) -> List[str]:
    """Return the list of fields needed for a calculation that aren't in the profile."""
    op = profile.get("operational") or {}
    missing = []
    if not op.get("annual_ridership"):
        missing.append("operational.annual_ridership")
    if not op.get("annual_vehicle_hours"):
        missing.append("operational.annual_vehicle_hours")
    return missing
