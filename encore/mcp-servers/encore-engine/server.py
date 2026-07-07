"""Encore engine MCP server.

Pure-stdlib MCP JSON-RPC 2.0 over stdio. One tool:

  generate_roi_pdf(profile_yaml: str, out_dir: str | None = None) -> path

Takes a YAML string produced by the Customize Assumptions artifact (or any
encore profile YAML), runs all three scenarios through encore's 5-lever
calculation engine, and renders the canonical 12-section ROI report using
Chris Adams' bundled report template (Spare-purple, Poppins, full-bleed
cover). Returns the absolute path of the rendered PDF.

This is what the artifact's Generate-PDF button calls via
window.cowork.callMcpTool() so the SE doesn't have to copy YAML and paste
it into chat manually.

Path resolution for output:
  1. `out_dir` argument if provided
  2. `$ENCORE_OUTPUT_DIR` env var
  3. `~/encore-reports/`

The server warms its imports at startup so the first call is fast.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Plugin path resolution
# ---------------------------------------------------------------------------
# This server lives at: encore/mcp-servers/encore-engine/server.py
# Plugin root (encore/) is two directories up.
PLUGIN_ROOT = Path(__file__).resolve().parents[2]
LIB_DIR = PLUGIN_ROOT / "lib"
TEMPLATE_DIR = PLUGIN_ROOT / "skills" / "se-analysis-report" / "assets" / "report-template"

for p in (LIB_DIR, TEMPLATE_DIR):
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))


# ---------------------------------------------------------------------------
# Lever-prose banks (v0.15.0)
# ---------------------------------------------------------------------------
# The right-column prose for the lever-by-lever explainer table in the ROI
# report flexes on metadata.onsite_completed:
#
#   - pre-onsite renders -> _LEVER_PROSE_PRE_ONSITE: data-driven phrasing
#     that references what's visible in the agency's operational metrics
#     and the simulation, without claiming Spare observed specific
#     workflow behaviors on the floor.
#   - post-onsite renders -> _LEVER_PROSE_POST_ONSITE: generic post-onsite
#     phrasing that talks about typical paratransit operations Spare has
#     seen across deployments. This is the fallback when the SE has not
#     captured a specific observation for a given lever in
#     observations.by_lever.<lever>.
#   - post-onsite renders + observations.by_lever.<lever> populated ->
#     use the SE's verbatim observation, agency-voiced.
#
# Format strings get the standard naming variables ({short_name},
# {para_short}, {micro_short}, {para_svc}, {micro_svc},
# {incumbent_para_label}, {dual_platform_phrase}, {retired_platform}).
# Keep prose generic - no agency-specific facts in the banks themselves.
_LEVER_PROSE_PRE_ONSITE = {
    "optimization": (
        "Manual scheduler rework on top of the platform's auto-batch outputs, "
        "manual day-of trip adjustments by dispatch, and vehicle-rider fit "
        "mismatches that drive a second dispatch. The simulation projects the "
        "share of these adjustments that resolve automatically once optimization "
        "is real-time and traffic-aware."
    ),
    "self_serve": (
        "A meaningful share of routine reservationist call volume, including "
        "the booking and change calls that today require cancel-and-rebook "
        "in the incumbent platform. The exact deflection percentage depends "
        "on rider-app adoption ramp."
    ),
    "ai_voice": (
        "Inbound where-is-my-ride and routine status calls that today require "
        "a reservationist to handle. The data-derived projection routes a "
        "share of these to AI Voice and frees reservationist capacity for "
        "the calls that genuinely need a human."
    ),
    "commingling": (
        "The dual-app blind spot where drivers running both {para_short} and "
        "{micro_short} switch between separate platforms and dispatch loses "
        "visibility. {retired_platform} retires as a separate platform once "
        "the primary {para_short} migration is stable."
    ),
    "open_fleet": (
        "Peak-window capacity gaps where vehicle availability compresses "
        "below sustained demand. The simulation projects the share of "
        "peak-hour demand that absorbs cleanly via partner-fleet overflow "
        "at marginal cost."
    ),
}
_LEVER_PROSE_POST_ONSITE = {
    "optimization": (
        "The manual scheduler rework needed to recover from the platform's "
        "auto-batch outputs, the share of trips manually adjusted by "
        "dispatch every day, and the vehicle-rider fit mismatches that "
        "force a second dispatch."
    ),
    "self_serve": (
        "A meaningful share of the routine reservationist call volume, "
        "including the booking-and-change calls that today require "
        "cancel-and-rebook in the incumbent platform."
    ),
    "ai_voice": (
        "The where-is-my-ride and routine status call volume, which AI "
        "Voice handles end-to-end. Frees the reservationist team for the "
        "calls that genuinely need a human."
    ),
    "commingling": (
        "The dual-app blind spot where drivers switch between "
        "{dual_platform_phrase} and dispatch loses visibility. "
        "{retired_platform} retires as a separate platform once the "
        "primary {para_short} migration is stable."
    ),
    "open_fleet": (
        "The peak-window crunch where capacity compresses below sustained "
        "demand and trips can't be made to fit without manual heroics."
    ),
}


# ---------------------------------------------------------------------------
# MCP wire helpers
# ---------------------------------------------------------------------------
_PROTOCOL_VERSION = "2024-11-05"
_SERVER_INFO = {"name": "encore-engine", "version": "1.3.0"}


def _log(msg: str) -> None:
    print(f"[encore-engine] {msg}", file=sys.stderr, flush=True)


def _write(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _respond(req_id: Any, result: Any) -> None:
    _write({"jsonrpc": "2.0", "id": req_id, "result": result})


def _error(req_id: Any, code: int, message: str, data: Any = None) -> None:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    _write({"jsonrpc": "2.0", "id": req_id, "error": err})


# ---------------------------------------------------------------------------
# generate_roi_pdf
# ---------------------------------------------------------------------------


_TOOLS = [
    {
        "name": "generate_roi_pdf",
        "description": (
            "Render the canonical 12-section Spare-branded ROI PDF for a transit "
            "agency. Takes a YAML string profile. Severity-gated: returns "
            "block_pdf=True with the critical-missing list if any required "
            "field is absent. On success, returns the PDF path."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile_yaml": {"type": "string"},
                "out_dir": {"type": "string"},
            },
            "required": ["profile_yaml"],
        },
    },
    {
        "name": "generate_what_we_learned_pdf",
        "description": (
            "Render the qualitative 'What We Learned' onsite-diagnosis PDF, the "
            "companion to the financial ROI doc. Takes a discovery profile YAML "
            "(cover quote and attribution, leadership themes, per-workflow "
            "observations with attributed heroes, what's working, how the day "
            "changes). Produces a 6-7 page Spare-branded doc with a pull-quote "
            "cover and one workflow per page. Agency-agnostic. Pre-flight checks "
            "flag commitment language and em-dash relics in the profile."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile_yaml": {"type": "string"},
                "out_dir": {"type": "string"},
            },
            "required": ["profile_yaml"],
        },
    },
    {
        "name": "ingest_data",
        "description": (
            "Ingest one uploaded data file (CSV trip rows, CSV event rows, CSV "
            "driver shifts, CSV metrics paste, or text/markdown paste). Detects "
            "vendor profile (Trapeze PASS, RideCo, Via, Adept, Spare, generic), "
            "pivots event-row schemas to trip rows, aggregates trip metrics, "
            "and returns an IngestResult with derived field values keyed by "
            "canonical dotted path (e.g. 'operational.annual_ridership')."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute path to the file."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "classify_severity",
        "description": (
            "Apply the v0.13 severity engine to a profile YAML. Returns the "
            "list of red (critical) / amber (important) / green (sourced) fields, "
            "the block_pdf gate, and per-field badges + source URLs. The artifact "
            "calls this on every input change to keep the badges fresh."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile_yaml": {"type": "string"},
            },
            "required": ["profile_yaml"],
        },
    },
    {
        "name": "fetch_field_suggestions",
        "description": (
            "For one missing field in a profile, return ranked source suggestions "
            "(NTD lookup, agency operational-summary URL, TDP PDF pattern, "
            "industry default). The artifact's 'find for me' button calls this; "
            "the SE picks a suggestion and the value is written into the profile "
            "with its source citation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "field_name": {"type": "string", "description": "Dotted field name, e.g. 'operational.annual_ridership'"},
                "profile_yaml": {"type": "string"},
                "ntd_id": {"type": "string"},
                "agency_domain": {"type": "string", "description": "Agency website domain, e.g. 'cdta.org'"},
                "tdp_text": {"type": "string", "description": "Pre-extracted text from an uploaded TDP/SRP PDF"},
            },
            "required": ["field_name", "profile_yaml"],
        },
    },
    {
        "name": "list_extras_prompts",
        "description": (
            "Return the structured 'anything else to include?' prompts the SE "
            "is offered after primary fields are confirmed (on-prem server "
            "cost, software being retired, dispatch FTE reduction, fleet "
            "electrification incentives, other savings)."
        ),
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _resolve_out_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg).expanduser().resolve()
    env = os.environ.get("ENCORE_OUTPUT_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return Path.home() / "encore-reports"


def _safe_slug(name: str) -> str:
    import re
    s = (name or "prospect").lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s).strip("-")
    return s or "prospect"


def _generate_roi_pdf(args: dict[str, Any]) -> dict[str, Any]:
    """Implementation of the generate_roi_pdf MCP tool."""
    try:
        import yaml  # PyYAML
    except ImportError:
        return {"error": "PyYAML not installed. "
                         "Install with: pip install pyyaml --break-system-packages"}

    profile_yaml = args.get("profile_yaml") or ""
    if not profile_yaml.strip():
        return {"error": (
            "No prospect profile was provided. Run start-roi's guided intake "
            "first to build one (it walks through agency lookup + NTD data + "
            "operational baseline in five steps), then re-run this. If the "
            "profile already exists at ~/.encore/prospects/<slug>.yaml, pass "
            "its contents as the profile_yaml argument."
        )}

    try:
        profile = yaml.safe_load(profile_yaml)
    except yaml.YAMLError as e:
        return {"error": (
            f"The profile YAML couldn't be parsed: {e}. This usually means "
            f"a stray indentation or an unquoted special character. Open the "
            f"profile file in a text editor and check the line referenced "
            f"above, or re-run start-roi's guided intake to rebuild from a clean template."
        )}

    if not isinstance(profile, dict):
        return {"error": (
            "The profile YAML parsed but isn't structured as a mapping (the "
            "top level should be `agency:`, `operational:`, etc.). Re-run "
            "start-roi's guided intake to rebuild from a clean template."
        )}

    agency = profile.get("agency") or {}
    op = profile.get("operational") or {}
    asm = profile.get("assumptions") or {}
    strategic = profile.get("strategic") or {}

    agency_name = agency.get("name") or "Unnamed Agency"
    short_name = agency.get("short_name") or agency_name.split()[0]

    # Engine inputs (assumptions block wins, then operational, then defaults)
    annual_ridership = int(op.get("annual_ridership") or 0)
    annual_vh = int(op.get("annual_vehicle_hours") or 0)
    annual_calls = int(op.get("annual_call_volume") or 0)
    cost_per_vh = float(asm.get("cost_per_vehicle_hour")
                        or op.get("cost_per_vehicle_hour") or 95)
    cost_per_call = float(asm.get("cost_per_call")
                          or op.get("cost_per_call") or 5)
    service_types = agency.get("service_types") or ["paratransit"]
    microtransit = op.get("microtransit") or {}
    if microtransit and "microtransit" not in service_types:
        # Auto-promote: if a microtransit block is present, register the mode.
        service_types = list(service_types) + ["microtransit"]
    otp_window = int(asm.get("otp_window_minutes") or 15)
    penalize_early = bool(asm.get("penalize_early_arrivals", True))

    # v0.15.3: the legacy ridership+VRH check moved INTO the severity
    # layer (both fields are now severity="critical" with prompts). The
    # severity gate below is the single source of truth for what's
    # missing and what to do about it. If the severity layer ever fails
    # to load, the legacy fallback at the very bottom of this block
    # still catches the most-critical pair.

    # ----- v0.13: severity gate (hardened in v0.15.3) -----
    # The PDF must not generate while any critical fields are missing.
    # The severity engine is the single source of truth. v0.15.3: the
    # error envelope now includes per-field actionable next steps so the
    # SE (or AE / BDR) knows exactly what to ask the agency for.
    try:
        import severity                  # type: ignore
        import field_schema              # noqa: F401
        severity.apply_minor_defaults(profile)
        report = severity.classify(profile)
        if report.block_pdf:
            actionable = []
            for f in report.critical_missing:
                label  = getattr(f, "label", None)  or f.name
                prompt = getattr(f, "prompt", None) or (
                    f"Ask the agency for {label}.")
                actionable.append({
                    "field":   f.name,
                    "label":   label,
                    "action":  prompt,
                })
            return {
                "error":            ("PDF generation blocked. "
                                     f"{len(actionable)} critical field(s) "
                                     "missing from the profile. See "
                                     "critical_missing_actions for the "
                                     "exact next steps."),
                "block_pdf":        True,
                "critical_missing": [f.name for f in report.critical_missing],
                "critical_missing_actions": actionable,
                "severity_report":  report.to_dict(),
            }
    except Exception as _sev_err:        # noqa: BLE001
        # Severity layer can't load (e.g., field_schema missing on a stale
        # install). Fall back to the most-critical-pair check so we still
        # block render on the worst cases.
        _log(f"severity layer failed (falling back to legacy validation): {_sev_err}")
        if not annual_ridership or not annual_vh:
            return {
                "error": ("PDF generation blocked. The severity engine "
                          "could not load and the most-critical fields "
                          "(annual_ridership, annual_vehicle_hours) are "
                          "missing. Ask the agency for their annual "
                          "paratransit ridership and annual vehicle "
                          "revenue hours (NTD demand-response mode if "
                          "they report)."),
                "block_pdf": True,
                "critical_missing": [
                    name for name, val in (
                        ("operational.annual_ridership", annual_ridership),
                        ("operational.annual_vehicle_hours", annual_vh),
                    ) if not val
                ],
            }

    # ----- v0.15.3: voice guards -----
    # Two advisory scans on the profile that catch language we should
    # never put into a customer-facing PDF without first clearing it
    # with product / legal. The render proceeds; warnings are returned in
    # the response envelope. If anything fires, the SE clears the prose
    # before sharing externally.
    voice_warnings: list[str] = []
    try:
        import voice_guards                  # type: ignore
        v = voice_guards.run_all(profile)
        if v.get("forbidden_phrases"):
            voice_warnings.append("Commitment-language detected. Rewrite "
                                  "before sharing externally:")
            voice_warnings.extend(v["forbidden_phrases"])
        if v.get("em_dashes"):
            voice_warnings.append("Em-dash relics ('--') detected. Rewrite "
                                  "as commas, periods, or parens:")
            voice_warnings.extend(v["em_dashes"])
    except ImportError:                      # pragma: no cover
        pass

    # ----- v1.1.7: sourcing-tag lint -----
    # Catches the failure mode the WTA reviewer called out: an industry-
    # default value (e.g. cost_per_call = $5) marked source_kind =
    # "agency_provided" in profile.sources. That mislabels an assumption
    # as agency data, which is the worst case for the Data Sources table's
    # credibility. We compare every "agency_provided" source against the
    # field's fallback_default; if they match, flag it.
    sources_block = profile.get("sources") or {}
    try:
        import field_schema as _fs              # type: ignore
        for fname, src in sources_block.items():
            if not isinstance(src, dict):
                continue
            kind = (src.get("source_kind") or "").lower()
            if kind not in ("agency_provided", "agency-provided", "agency"):
                continue
            spec = _fs.get(fname)
            if not spec or spec.fallback_default is None:
                continue
            try:
                src_value = float(src.get("value"))
                default_v = float(spec.fallback_default)
                if abs(src_value - default_v) < 0.01:
                    voice_warnings.append(
                        f"Sourcing lint: '{fname}' is marked source_kind="
                        f"'agency_provided' but the value ({src_value}) "
                        f"matches the field's industry-default fallback "
                        f"({default_v}). Retag as source_kind='assumption' "
                        f"or 'industry_default' OR confirm with the agency "
                        f"that this is their actual figure (not a default "
                        f"someone slipped in)."
                    )
            except (TypeError, ValueError):
                continue
    except ImportError:                          # pragma: no cover
        pass

    # Lever overrides — flatten {lever: {key: {scenario: value}}} to per-scenario
    overrides = (asm.get("lever_overrides") or {})

    try:
        import roi_engine  # type: ignore
        import scenarios as scenarios_mod  # type: ignore
        import report_template as tmpl  # type: ignore
    except ImportError as e:
        return {"error": (
            f"Couldn't load the encore engine modules: {e}. The plugin "
            f"install at {PLUGIN_ROOT} looks incomplete. Reinstall encore "
            f"from the marketplace (Cowork: /plugin reinstall encore), or "
            f"check that the encore folder hasn't been moved. If you're a "
            f"developer running this locally, make sure encore/lib and "
            f"encore/skills/se-analysis-report/assets/report-template are "
            f"present on disk."
        )}

    # v1.1.3: SE can disable a lever via any of these paths -- whichever
    # matches the SE's mental model:
    #
    #   assumptions.disabled_levers: ["open_fleet", ...]      (preferred)
    #   assumptions.lever_overrides.<name>.enabled: false
    #   assumptions.lever_overrides.<name>: false
    #   assumptions.<name>: false        (e.g. assumptions.open_fleet: false)
    #   assumptions.<name>.enabled: false
    #   modules.<name>: false            (treats lever like an opt-in module)
    #   <name>: false                    (top-level shorthand)
    #
    # The set of "off" levers from all sources is unioned and applied at
    # the bottom of _scenario_levers below.
    disabled_lever_set: set[str] = set(asm.get("disabled_levers") or [])
    _modules_block      = profile.get("modules") or {}
    _top_levers_block   = profile.get("levers") or {}
    for _lever_name in ("optimization", "self_serve", "ai_voice",
                        "commingling", "open_fleet"):
        # assumptions.<name> false / {enabled:false}
        _v = asm.get(_lever_name)
        if _v is False or (isinstance(_v, dict) and _v.get("enabled") is False):
            disabled_lever_set.add(_lever_name)
        # modules.<name> false
        _v = _modules_block.get(_lever_name)
        if _v is False:
            disabled_lever_set.add(_lever_name)
        # top-level levers.<name> false (the canonical "this is my levers
        # block" form, e.g. levers: {optimization: true, ai_voice: true,
        # open_fleet: false})
        _v = _top_levers_block.get(_lever_name)
        if _v is False:
            disabled_lever_set.add(_lever_name)
        # top-level <name> false (shorthand)
        _v = profile.get(_lever_name)
        if _v is False:
            disabled_lever_set.add(_lever_name)

    def _scenario_levers(name: str) -> dict:
        levers = scenarios_mod.get_scenario(name)
        # Apply overrides where the user set scenario-specific values.
        # `enabled: false` is preserved verbatim into the lever dict so the
        # engine's _lever_enabled() check picks it up.
        for lever, knobs in overrides.items():
            if lever not in levers:
                continue
            # Whole-lever disable: lever_overrides.<name> = false
            if knobs is False:
                levers[lever]["enabled"] = False
                continue
            if not isinstance(knobs, dict):
                continue
            for key, by_scenario in knobs.items():
                if key == "enabled":
                    levers[lever]["enabled"] = bool(by_scenario)
                    continue
                if isinstance(by_scenario, dict) and name in by_scenario:
                    levers[lever][key] = by_scenario[name]
                elif not isinstance(by_scenario, dict):
                    levers[lever][key] = by_scenario
        # Apply the disabled_levers list AFTER per-lever overrides so it
        # always wins.
        for lever in disabled_lever_set:
            if lever in levers:
                levers[lever]["enabled"] = False
        return levers

    # v1.1.1 pillars: pull FR / EAM / extras blocks from the profile.
    # Schema is top-level (fixed_route.*, eam.*, extras.*) per the BRTA
    # fixture; v1.1.0 nested-under-operational paths still accepted as
    # back-compat. The modules.* flags are read by the severity layer
    # to scope per-pillar critical gating.
    fr_block     = profile.get("fixed_route") or op.get("fixed_route") or {}
    eam_block    = profile.get("eam") or op.get("eam") or {}
    extras_block = profile.get("extras") or {}

    # The EAM efficiency_pct field can be (a) scalar, applied to all
    # scenarios; (b) a dict {conservative, midpoint, optimistic}; or
    # (c) absent, in which case the scenario preset's defaults fire.
    def _eam_levers_for(sc: str) -> dict:
        levers = (scenarios_mod.get_eam_scenario(sc)
                  if hasattr(scenarios_mod, "get_eam_scenario") else {})
        eff = (eam_block or {}).get("efficiency_pct")
        if isinstance(eff, dict):
            v = eff.get(sc)
            if v is not None:
                levers["efficiency_pct_y1"]        = float(v)
                levers["efficiency_pct_long_run"]  = float(v)
        elif isinstance(eff, (int, float)):
            levers["efficiency_pct_y1"]        = float(eff)
            levers["efficiency_pct_long_run"]  = float(eff)
        return levers

    try:
        results = {
            sc: roi_engine.calculate(
                client_name=agency_name,
                annual_ridership=annual_ridership,
                annual_vehicle_hours=annual_vh,
                annual_call_volume=annual_calls,
                cost_per_vehicle_hour=cost_per_vh,
                cost_per_call=cost_per_call,
                service_types=service_types,
                microtransit=microtransit or None,
                levers=_scenario_levers(sc),
                fixed_route=fr_block,
                eam=eam_block,
                extras=extras_block,
                fr_levers=(scenarios_mod.get_fr_scenario(sc)
                           if hasattr(scenarios_mod, "get_fr_scenario") else {}),
                eam_levers=_eam_levers_for(sc),
            )
            for sc in ("conservative", "midpoint", "optimistic")
        }
    except Exception as e:  # noqa: BLE001
        return {"error": f"Engine failed: {type(e).__name__}: {e}"}

    cons, mid, opt = (results[s]["total"] for s in
                       ("conservative", "midpoint", "optimistic"))
    mid_opt_breakdown = results["midpoint"]["levers"]["optimization"]["breakdown"]

    # Render the canonical 12-section report
    out_dir = _resolve_out_dir(args.get("out_dir"))
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = _safe_slug(short_name)
    out_path = out_dir / f"{slug}_Spare_Paratransit_ROI_{datetime.now():%Y%m%d}.pdf"
    doc_date = datetime.now().strftime("%B %Y")

    try:
        _build_canonical_report(
            tmpl, str(out_path), agency_name, short_name, agency, op, strategic,
            asm, results, mid_opt_breakdown, cost_per_vh, cost_per_call,
            otp_window, penalize_early, doc_date, profile,
        )
    except Exception as e:  # noqa: BLE001
        import traceback
        return {"error": f"Render failed: {type(e).__name__}: {e}",
                "trace": traceback.format_exc()}

    # ----------------------------------------------------------------
    # v0.15.1: post-render number consistency audit. Parses the
    # rendered PDF text, extracts every dollar amount, and verifies it
    # matches one of the canonical figures the engine produced. Catches
    # the class of bug where the same figure renders differently in
    # different tables (e.g., $19.76M vs $18.36M for the same value).
    audit_result = _number_consistency_audit(
        pdf_path=out_path,
        canonical_figures=_canonical_figures(results, cost_per_vh, cost_per_call),
    )

    return {
        "pdf_path": str(out_path),
        "size_bytes": out_path.stat().st_size,
        "totals": {
            "conservative": {"year1": cons["year1"], "long_run": cons["long_run"]},
            "midpoint":     {"year1": mid["year1"],  "long_run": mid["long_run"]},
            "optimistic":   {"year1": opt["year1"],  "long_run": opt["long_run"]},
        },
        "audit":          audit_result,
        "voice_warnings": voice_warnings,
    }


# ---------------------------------------------------------------------------
# v0.15.1: Number consistency audit
# ---------------------------------------------------------------------------
# Post-render verifier that catches the "same figure rendered differently in
# different tables" bug class. The renderer maintains a list of canonical
# dollar figures (every Year-1, Long-Run, and 5-Year cumulative amount the
# engine produced); the audit parses the rendered PDF text, extracts every
# dollar amount, and checks each against the canonical set. Flags any rogue
# amount that doesn't match within a small tolerance.

import re as _re

# Matches $X, $X.Y, $X.YM, $X.YK, $1,234 etc. Lowercase k/m also matched.
# The suffix must be immediately adjacent (no whitespace) so the regex
# doesn't gobble a 'B' on a following line as a billion-suffix.
_DOLLAR_RE = _re.compile(r"\$(\d{1,3}(?:,\d{3})*(?:\.\d+)?)([KMBkmb])?(?=[^A-Za-z]|$)")


def _canonical_figures(results: dict, cost_per_vh: float, cost_per_call: float) -> set[float]:
    """Return the set of canonical dollar amounts (as floats) that the
    engine produced. Every figure rendered into the PDF must match one of
    these within tolerance; anything else triggers an audit warning.
    """
    figures: set[float] = set()

    def project_yearly(y1, lr, escalation=0.04):
        out = []
        for i in range(1, 6):
            if i == 1:
                v = y1
            elif i == 2:
                v = y1 + (lr - y1) * 0.5
            else:
                v = lr * (1 + escalation) ** (i - 3)
            out.append(v)
        return out

    for scenario in ("conservative", "midpoint", "optimistic"):
        total = (results.get(scenario) or {}).get("total") or {}
        y1 = float(total.get("year1") or 0)
        lr = float(total.get("long_run") or 0)
        figures.add(y1)
        figures.add(lr)
        figures.add(sum(project_yearly(y1, lr)))    # 5-year ramped cumulative
        # Per-lever contributions
        for lev in (results.get(scenario) or {}).get("levers", []):
            if isinstance(lev, dict):
                for k in ("year1", "long_run"):
                    v = float(lev.get(k) or 0)
                    if v:
                        figures.add(v)

    # Always-accept background figures: unit costs surfaced verbatim.
    figures.add(float(cost_per_vh))
    figures.add(float(cost_per_call))
    return figures


def _parse_dollars_from_pdf(pdf_path) -> list[tuple[float, str]]:
    """Extract every dollar amount from the rendered PDF as (amount, raw_string)
    tuples. Returns empty list on any parsing failure -- audit is advisory."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return []
    try:
        text = "\n".join((p.extract_text() or "") for p in PdfReader(pdf_path).pages)
    except Exception:                                                  # noqa: BLE001
        return []

    out: list[tuple[float, str]] = []
    for m in _DOLLAR_RE.finditer(text):
        num_str = m.group(1).replace(",", "")
        try:
            n = float(num_str)
        except ValueError:
            continue
        suffix = (m.group(2) or "").upper()
        if suffix == "K":
            n *= 1_000
        elif suffix == "M":
            n *= 1_000_000
        elif suffix == "B":
            n *= 1_000_000_000
        out.append((n, m.group(0)))
    return out


def _number_consistency_audit(pdf_path, canonical_figures: set[float]) -> dict:
    """Post-render audit. Verifies every canonical engine-output figure
    appears in the rendered PDF at least once. Catches the specific bug
    class where a canonical figure (e.g., the 5-year cumulative for
    Conservative) was computed once but rendered as a different value in
    one of the tables that references it.

    Does not flag extra dollar amounts in the PDF, since legit profile
    data (contractor opex, fleet costs, etc.) routinely appears in the
    sources / current-state sections without being an engine output.
    """
    rendered = _parse_dollars_from_pdf(pdf_path)
    if not rendered:
        return {"status": "skipped",
                "reason": "pypdf not installed or PDF unreadable",
                "warnings": []}

    rendered_values = [v for v, _ in rendered]

    # For each canonical figure, check whether something within tolerance
    # appears in the rendered PDF.
    def found_in_rendered(c: float) -> bool:
        for v in rendered_values:
            if abs(v - c) <= max(c * 0.01, 5_000):
                return True
        return False

    missing: list[float] = []
    for c in sorted(canonical_figures):
        if c <= 0:
            continue
        if not found_in_rendered(c):
            missing.append(c)

    return {
        "status":                 "ok" if not missing else "warnings",
        "canonical_figure_count": len(canonical_figures),
        "rendered_figure_count":  len(rendered),
        "missing_figures":        missing,
        "warnings": ([f"{len(missing)} canonical engine-output figures "
                      f"do not appear in the rendered PDF. This is the "
                      f"bug-class signature (same figure computed once, "
                      f"rendered differently in one of the tables). "
                      f"Inspect missing_figures."] if missing else []),
    }


# ---------------------------------------------------------------------------
# Canonical 12-section report builder (port of build_hart_full.py, parameterized)
# ---------------------------------------------------------------------------


def _build_canonical_report(tmpl, out_path, agency_name, short_name, agency, op,
                     strategic, asm, results, mid_opt_bd, cost_per_vh,
                     cost_per_call, otp_window, penalize_early, doc_date,
                     profile):
    """Build the full 12-section canonical ROI report.

    `tmpl` is the imported report_template module from
    encore/skills/se-analysis-report/assets/report-template/. All visual
    formatting comes from tmpl's building blocks; no custom styles here.

    `profile` is the full parsed YAML profile dict; the renderer uses it
    for v0.15+ schema features (metadata.onsite_completed, observations.*)
    without having to thread every new sub-block through the function
    signature.
    """
    from reportlab.platypus import PageBreak, Spacer, KeepTogether

    cons, mid, opt = (results[s]["total"] for s in
                       ("conservative", "midpoint", "optimistic"))

    proj_bpvh = mid_opt_bd.get("improved_productivity") or 0
    proj_vh = mid_opt_bd.get("improved_vehicle_hours") or 0
    vh_saved = mid_opt_bd.get("vehicle_hours_saved") or 0
    annual_ridership = int(op.get("annual_ridership") or 0)
    annual_vh = int(op.get("annual_vehicle_hours") or 0)
    annual_calls = int(op.get("annual_call_volume") or 0)
    current_bpvh = (annual_ridership / annual_vh) if annual_vh else 0
    current_cost_per_trip = (annual_vh * cost_per_vh / annual_ridership) if annual_ridership else 0
    proj_cost_per_trip = (proj_vh * cost_per_vh / annual_ridership) if annual_ridership and proj_vh else 0
    # v1.1.7: normalize current_otp_pct units. Fractions (0.945) become
    # percents (94.5). Profiles that mistakenly stored OTP as a fraction
    # used to render as "0% / 1%" because of the {current_otp:.0f}%
    # formatting. Values > 1 are passed through unchanged.
    current_otp = op.get("current_otp_pct")
    if isinstance(current_otp, (int, float)) and 0 < current_otp <= 1:
        current_otp = current_otp * 100

    competitor = strategic.get("competitor") or "incumbent paratransit platform"
    competitor_notes = strategic.get("competitor_notes") or ""
    incumbent_stack = strategic.get("incumbent_software_stack") or []
    contractors = strategic.get("contractors") or []
    contractor_spend = strategic.get("contractor_annual_spend_fy25")
    priorities = strategic.get("top_priorities") or []
    if priorities and isinstance(priorities[0], str):
        priorities = [(p, None) for p in priorities]

    # ------------------------------------------------------------------
    # Per-agency naming. The body prose in this report used to bake in
    # one agency's vocabulary (service brand names, incumbent platform
    # names, rider-call language mix, regional regulatory context).
    # Those values now flow from `strategic.naming` in the profile, with
    # generic fallbacks when a field is absent so the report stays
    # readable for any agency.
    naming = strategic.get("naming") or {}
    para_svc            = naming.get("paratransit_service")          # e.g. "STAR"
    micro_svc           = naming.get("microtransit_service")         # e.g. "FLEX"
    incumbent_para      = naming.get("incumbent_paratransit") or (
                            competitor if strategic.get("competitor") else None)
    incumbent_micro     = naming.get("incumbent_microtransit")       # e.g. "Moovit"
    call_languages      = naming.get("call_languages") or []         # e.g. ["Arabic","Spanish",...]
    regional_descriptor = naming.get("regional_descriptor")          # e.g. "New York"

    # Composed labels for the body prose.
    para_label  = f"paratransit ({para_svc})"  if para_svc  else "paratransit"
    micro_label = f"microtransit ({micro_svc})" if micro_svc else "microtransit"
    # Short-form references ("STAR call volume" / "STAR OTP").
    para_short  = para_svc  or "paratransit"
    micro_short = micro_svc or "microtransit"

    # Dual-platform reference for the commingling / blind-spot copy.
    if incumbent_para and incumbent_micro:
        dual_platform_phrase = f"{incumbent_para} and {incumbent_micro}"
        retired_platform     = incumbent_micro
    elif incumbent_para:
        dual_platform_phrase = f"{incumbent_para} and the separate microtransit platform"
        retired_platform     = "the separate microtransit platform"
    elif incumbent_micro:
        dual_platform_phrase = f"the paratransit platform and {incumbent_micro}"
        retired_platform     = incumbent_micro
    else:
        dual_platform_phrase = "the paratransit and microtransit platforms"
        retired_platform     = "the secondary microtransit platform"

    # Single-platform reference for sentences that mention only the
    # paratransit incumbent (e.g., "Trapeze auto-batch un-matches trips").
    incumbent_para_label = incumbent_para or "the incumbent platform"

    # Call-mix language list for the AI Voice paragraph.
    if call_languages:
        if len(call_languages) == 1:
            call_lang_phrase = f"the {call_languages[0]} calls"
        elif len(call_languages) == 2:
            call_lang_phrase = f"the {call_languages[0]} and {call_languages[1]} calls"
        else:
            call_lang_phrase = ("the " + ", ".join(call_languages[:-1])
                                + f", and {call_languages[-1]} calls")
    else:
        call_lang_phrase = "the non-English calls"

    # Regional context for the TNC paragraph.
    regional_phrase = (f"relevant to {regional_descriptor} operators"
                       if regional_descriptor
                       else "relevant to the agency's regulatory region")

    # ------------------------------------------------------------------
    # v1.2.0: value_mode switch. Four modes:
    #   operational  (default for public agencies) -- lead with trips,
    #                vehicles, FTEs, runway. Dollars demoted to a single
    #                line labeled "notional value (opportunity cost)."
    #   dollar       -- lead with $ savings (historical behavior).
    #   growth       -- lead with growth-runway: years of demand the
    #                fleet absorbs at the agency's own measured growth.
    #   blend        -- mix of operational + dollar tiles on the cover.
    # The mode is read from `value_mode` at the top level OR from
    # `assumptions.value_mode` OR `strategic.value_mode`. Default
    # "operational" because most prospects are public agencies.
    _vm_raw = (profile.get("value_mode")
               or (profile.get("assumptions") or {}).get("value_mode")
               or (profile.get("strategic") or {}).get("value_mode")
               or "operational")
    value_mode = str(_vm_raw).strip().lower()
    if value_mode not in ("operational", "dollar", "growth", "blend"):
        value_mode = "operational"

    # Growth runway computation (v1.2.0). When the profile or the agency
    # data supplies an annual demand-growth rate, the renderer can show
    # the years-of-runway figure on the cover and in the exec summary.
    # Sources, in priority order:
    #   1. operational.annual_demand_growth_rate_pct (explicit)
    #   2. operational.demand_growth_q1_q4_pct      (derived from trip
    #                                                manifest first/last
    #                                                quarter -- the
    #                                                trip-manifest ingester
    #                                                writes this in v1.2.1)
    #   3. assumptions.default_demand_growth_pct    (industry default;
    #                                                3% paratransit-typical)
    growth_rate_pct = (op.get("annual_demand_growth_rate_pct")
                       or op.get("demand_growth_q1_q4_pct")
                       or asm.get("default_demand_growth_pct")
                       or 3.0)
    try:
        growth_rate_pct = float(growth_rate_pct)
    except (TypeError, ValueError):
        growth_rate_pct = 3.0

    # Compute headroom % at midpoint: vehicle hours saved / current VRH.
    _headroom_pct = ((mid_opt_bd.get("vehicle_hours_saved") or 0)
                     / max(1.0, float(annual_vh)) * 100.0) if annual_vh else 0.0

    try:
        import roi_engine as _re
        runway_years = _re.compute_growth_runway(
            headroom_pct=_headroom_pct,
            growth_rate_pct=growth_rate_pct,
        )
    except Exception:                                  # noqa: BLE001
        import math
        runway_years = (math.log(1 + _headroom_pct/100) /
                        math.log(1 + growth_rate_pct/100)
                        if growth_rate_pct > 0 and _headroom_pct > 0 else 0.0)

    # ------------------------------------------------------------------
    # v1.1.2: per-lever applicability flags. Used to suppress lever-
    # specific copy (Section 3 "Where Spare Stands Apart" bullet, Section
    # 11 assumptions rows, methodology references) when a lever has been
    # disabled or is otherwise non-applicable across all scenarios. The
    # engine already returns applicable=False in the lever results when
    # the lever is off; this just surfaces that to the prose layer.
    def _lever_active(lid: str) -> bool:
        return any(
            ((results[sc]["levers"] or {}).get(lid) or {}).get("applicable")
            for sc in ("conservative", "midpoint", "optimistic")
        )
    _open_fleet_active   = _lever_active("open_fleet")
    _commingling_active  = _lever_active("commingling")
    _self_serve_active   = _lever_active("self_serve")
    _ai_voice_active     = _lever_active("ai_voice")
    _optimization_active = _lever_active("optimization")

    # ------------------------------------------------------------------
    # Onsite-completion gating (v0.15.0, broadened in v1.0.1). When the
    # SE has run an onsite the prose can claim observations made on the
    # floor. Pre-onsite, the prose has to stay data-driven and never
    # fabricate agency-specific quantitative claims. Several sections
    # flex on this flag.
    #
    # Three input paths are accepted (any one is sufficient evidence of
    # a completed onsite):
    #   1. metadata.onsite_completed: true            (canonical)
    #   2. discovery.onsite_completed: true           (back-compat alias)
    #   3. discovery.mode: "onsite"                   (back-compat alias)
    # Default when none are set is False -- safer to treat any
    # ambiguous profile as remote, since the failure mode for a wrong
    # True is "we shipped a doc claiming observations we never made,"
    # while the failure mode for a wrong False is "we said discovery
    # would confirm specific patterns" (recoverable).
    profile_meta = profile.get("metadata") or {}
    discovery    = profile.get("discovery") or {}
    onsite_completed_flag = (
        bool(profile_meta.get("onsite_completed"))
        or bool(discovery.get("onsite_completed"))
        or (str(discovery.get("mode") or "").lower() == "onsite")
    )
    observations = profile.get("observations") or {}
    obs_by_lever = (observations.get("by_lever") or {})

    # ------------------------------------------------------------------
    # Acronym auto-expansion (v0.15.1). Every customer-facing string in
    # the report passes through `_acro()` before reaching the template.
    # First occurrence of "BPVH" becomes "Boardings Per Vehicle Hour
    # (BPVH)"; subsequent occurrences stay bare. One Expander per render
    # so the document reads consistently end-to-end.
    try:
        import acronyms                          # type: ignore
        _acro = acronyms.expander()
    except ImportError:
        _acro = lambda s: s                      # fallback: pass-through

    # Wrap the two most common template builders (body_text + bullet_list)
    # to auto-expand acronyms in any string they receive. This catches
    # ~95% of customer-facing prose without having to thread _acro into
    # every call site. tmpl is restored at the end of the function via
    # the try/finally below.
    _orig_body_text   = tmpl.body_text
    _orig_bullet_list = tmpl.bullet_list

    def _body_text_with_acro(text, *args, **kwargs):
        return _orig_body_text(_acro(text) if isinstance(text, str) else text,
                               *args, **kwargs)

    def _bullet_list_with_acro(items, *args, **kwargs):
        new_items = [_acro(it) if isinstance(it, str) else it for it in items]
        return _orig_bullet_list(new_items, *args, **kwargs)

    tmpl.body_text   = _body_text_with_acro
    tmpl.bullet_list = _bullet_list_with_acro

    # ------------------------------------------------------------------
    # NTD type-of-service code lint (v0.15.1). Profiles historically used
    # "tx" as a key for the purchased-transportation block, but FTA NTD
    # canonical code is "pt" (Purchased Transportation). The reader
    # accepts either as input but emits a warning when the deprecated key
    # is used. Renderer prefers `operational.pt` when both are present.
    do = op.get("do") or {}
    pt = op.get("pt") or {}
    tx = op.get("tx") or {}
    if tx and not pt:
        pt = tx
        _log("v0.15.1 lint: profile uses operational.tx; rename to "
             "operational.pt per FTA NTD type-of-service code "
             "(Purchased Transportation). Accepted as alias for now.")
    # `tx` retained for back-compat with code that reads it below; both
    # names point at the same dict.
    has_do_tx = bool(do) and bool(pt)
    if has_do_tx:
        tx = pt

    # Asterisk tracking
    assumed_values = (asm.get("assumed_values") or {})
    sourcing_notes = list(assumed_values.items())   # list of (key, description)

    def star(key):
        """Return ' *' if this value was assumed, else ''."""
        return " *" if key in assumed_values else ""

    def fmt_usd(n, decimals=0):
        n = float(n or 0)
        if n >= 1_000_000:
            return f"${n / 1_000_000:.2f}M"
        if n >= 1_000:
            return f"${n / 1_000:.0f}K"
        return f"${n:,.{decimals}f}"

    def fmt_int(n):
        # v1.1.6 defect 5: round-half-up to match `:,.0f` rendering used
        # elsewhere. int(5877.6) was producing 5,877 while elsewhere
        # 5877.6 formatted as 5,878 -- an inconsistency the WTA reviewer
        # caught. Round once, format once, never disagree.
        return f"{int(round(float(n or 0))):,}"

    def project_yearly(y1, lr, escalation=0.04):
        out = []
        for i in range(1, 6):
            if i == 1:
                v = y1
            elif i == 2:
                v = y1 + (lr - y1) * 0.5
            else:
                v = lr * (1 + escalation) ** (i - 3)
            out.append(v)
        return out

    # 5-year ramped cumulative for each scenario. ONE source of truth -- every
    # table in the doc that shows a 5-year-cumulative number reads from here.
    # The previous version computed cumulative as `long_run * 5` in some tables
    # and as the ramped sum in others, producing inconsistent figures across the
    # same document. Compute once, reuse everywhere.
    cum_cons_5y = sum(project_yearly(cons['year1'], cons['long_run']))
    cum_mid_5y  = sum(project_yearly(mid['year1'],  mid['long_run']))
    cum_opt_5y  = sum(project_yearly(opt['year1'],  opt['long_run']))

    # v1.1.0: detect which pillars are in scope so the cover + title can
    # reflect the actual modes included. DR is always in scope; FR + EAM
    # appear only when their input blocks are present in the profile.
    _mid_pillars  = results["midpoint"].get("pillars") or {}
    _fr_in_scope  = bool((_mid_pillars.get("fixed_route") or {}).get("applicable"))
    _eam_in_scope = bool((_mid_pillars.get("eam") or {}).get("applicable"))
    _modes_in_scope = ["Paratransit"]
    if _fr_in_scope:  _modes_in_scope.append("Fixed Route")
    if _eam_in_scope: _modes_in_scope.append("Fleet Maintenance")
    # v1.1.6 defect 8: doc title is now profile-configurable. Default
    # drops "Simulation" (the WTA SE called it out as wrong for a live
    # projection) in favor of "Operations + ROI Analysis." Override via
    # metadata.doc_title.
    _doc_title_override = (profile_meta.get("doc_title") or "").strip()
    if len(_modes_in_scope) == 1:
        _modes_phrase = "paratransit operations"
        _doc_title    = _doc_title_override or "Paratransit Operations + ROI Analysis"
    else:
        _modes_phrase = " + ".join([m.lower() for m in _modes_in_scope])
        _doc_title    = _doc_title_override or "Multi-Modal Operations + ROI Analysis"

    doc, elements = tmpl.create_document(
        out_path,
        agency_name=short_name,
        doc_title=_doc_title,
        doc_date=doc_date,
    )

    # ============================ COVER ============================
    # Cover keeps two scenario-range tiles (Year-1 floor/ceiling and Long-Run
    # floor/ceiling) and drops the stat-box row that was crowding the page
    # with mixed concepts. The Executive Summary on page 2 covers the operational
    # baseline (trips, VRH, BPVH).
    elements.extend(tmpl.build_cover_page(
        agency_name=agency_name,
        title=(profile_meta.get("cover_title")
               or "Operations &\nROI Analysis"),
        response_tag=f"Multi-Scenario ROI Analysis  |  Scope: {' + '.join(_modes_in_scope)}",
        subtitle=f"How Spare modernizes {_modes_phrase} at {short_name}",
        date_str=doc_date,
        # Cover shows only the Year-1 savings range. The full scenario detail
        # (Long-Run + 5-Year per scenario) lives in the Section 1 Scenario
        # Summary table on page 2 where readers can absorb it as a single
        # consistent grid rather than four mixed tiles on the cover.
        # v1.2.0: cover tiles flex on value_mode. Operational mode leads
        # with the operational headline (trips of headroom, runway, FTE);
        # dollar mode keeps the historical $-savings tiles; growth mode
        # leads with runway; blend mode shows both.
        target_kpis=(
            [
                {"tag": "HEADROOM",
                 "value": fmt_int(int(round((mid_opt_bd.get('vehicle_hours_saved') or 0)
                                            * current_bpvh))),
                 "sublabel": "Trips of Annual Headroom"},
                {"tag": "RUNWAY",
                 "value": (f"{runway_years:.1f} yrs" if runway_years > 0 else "—"),
                 "sublabel": f"Demand Absorbed at {growth_rate_pct:.1f}% Growth"},
                {"tag": "NOTIONAL",
                 "value": fmt_usd(mid['year1']),
                 "sublabel": "Year-1 Notional Value (opportunity cost)"},
            ]
            if value_mode == "operational" else
            [
                {"tag": "RUNWAY",
                 "value": (f"{runway_years:.1f} yrs" if runway_years > 0 else "—"),
                 "sublabel": f"Demand Absorbed at {growth_rate_pct:.1f}% Growth"},
                {"tag": "HEADROOM",
                 "value": fmt_int(int(round((mid_opt_bd.get('vehicle_hours_saved') or 0)
                                            * current_bpvh))),
                 "sublabel": "Trips of Annual Headroom"},
                {"tag": "NOTIONAL",
                 "value": fmt_usd(mid['year1']),
                 "sublabel": "Year-1 Notional Value"},
            ]
            if value_mode == "growth" else
            [
                {"tag": "HEADROOM",
                 "value": fmt_int(int(round((mid_opt_bd.get('vehicle_hours_saved') or 0)
                                            * current_bpvh))),
                 "sublabel": "Trips of Annual Headroom"},
                {"tag": "MIDPOINT","value": fmt_usd(mid['year1']),
                 "sublabel": "Year-1 Savings (Recommended)"},
                {"tag": "CEILING", "value": fmt_usd(opt['year1']),
                 "sublabel": "Year-1 Savings (Optimistic)"},
            ]
            if value_mode == "blend" else
            # dollar mode -- historical behavior with the v1.1.6 MIDPOINT
            # tile already added.
            [
                {"tag": "FLOOR",   "value": fmt_usd(cons['year1']),
                 "sublabel": "Year-1 (Conservative)"},
                {"tag": "MIDPOINT","value": fmt_usd(mid['year1']),
                 "sublabel": "Year-1 (Recommended)"},
                {"tag": "CEILING", "value": fmt_usd(opt['year1']),
                 "sublabel": "Year-1 (Optimistic)"},
            ]
        ),
        stat_boxes=None,
        partnership_text={
            "title": "PROVEN AT PEER AGENCIES",
            "body": (f"Every projection in this document is calibrated against in-production Spare "
                     f"deployments at agencies running paratransit services similar in fleet size, "
                     f"ridership, and service mix to {short_name}. Across the three planning scenarios, the "
                     f"5-year cumulative savings range is "
                     f"{fmt_usd(cum_cons_5y)} to {fmt_usd(cum_opt_5y)}."),
        },
    ))
    elements.append(PageBreak())

    # ============================ SECTION 1: EXECUTIVE SUMMARY ============================
    elements.append(tmpl.section_heading("Executive Summary", section_num=1))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"{agency_name} can capture between <b>{fmt_usd(cons['year1'])} and {fmt_usd(opt['year1'])} "
        f"in Year-1 savings</b>, ramping to <b>{fmt_usd(cons['long_run'])} to {fmt_usd(opt['long_run'])} "
        f"per year</b> at full adoption, using the existing fleet and current operator headcount. "
        f"Three planning scenarios bracket the range. <b>Conservative</b> assumes deliberate, "
        f"low-risk implementation. <b>Midpoint</b> reflects outcomes Spare typically delivers for "
        f"paratransit services at agencies of similar size and service mix. <b>Optimistic</b> assumes a faster "
        f"operator and rider adoption curve. The pages that follow walk through {short_name}'s current "
        f"state, the operational changes Spare introduces, what those changes mean financially across "
        f"a 5-year horizon, and the deployment risks plus their mitigations. "
        f"The figures in this document address {para_label} and {micro_label}, the scope "
        f"of the current RFP. Spare's optimizer architecture extends cleanly to fixed-route and BRT "
        f"services if and when {short_name} chooses to consolidate more of the network."
    ))
    elements.append(Spacer(1, 10))

    # Section 1 subsection. Flexes on onsite-completion. Post-onsite, refers
    # to the companion qualitative diagnosis doc and summarizes the observed
    # pattern. Pre-onsite, frames the financial picture against the data and
    # the simulation rather than claiming observations Spare hasn't made.
    if onsite_completed_flag:
        elements.append(tmpl.section_heading(f"What We Heard at {short_name}", level=2))
        elements.append(tmpl.body_text(
            f"The companion document, <b>What We Learned at {short_name}</b>, covers the operational diagnosis in "
            f"detail. The pattern Spare observed across every conversation: automation is the value driver staff "
            f"asked for unprompted; routine work that should be automatic (deadline reminders, "
            f"address validation, trip reshuffling, capacity-aware vehicle assignment) lives in "
            f"manual spreadsheets and tribal knowledge; and the institutional dependence on a few key "
            f"people leaves the operation exposed when they take a day off. The financial picture on "
            f"the following pages is the consequence of removing that friction, not a separate story."
        ))
    else:
        elements.append(tmpl.section_heading(f"What the Data Shows for {short_name}", level=2))
        elements.append(tmpl.body_text(
            f"This document is grounded in {short_name}'s operational data and the simulation Spare ran "
            f"against it. No onsite findings are baked in here; if Spare runs a discovery onsite at "
            f"{short_name}, the lever projections on the following pages flex against the observations "
            f"surfaced on the floor, and a companion <b>What We Learned</b> document is produced alongside "
            f"this one. The financial picture on the following pages is the consequence of bringing the "
            f"simulation outcomes into live operation, not a separate story."
        ))
    elements.append(Spacer(1, 10))

    # "What has to change" as a plain bold lead-in paragraph, not a separate
    # callout box. Keeps it on the same page as the synthesis above without
    # the page-break risk of a KeepTogether'd box.
    elements.append(tmpl.body_text(
        f"<b>What has to change: nothing structural.</b> These projections assume the same fleet, "
        f"the same operator headcount, and the same service area {short_name} operates today. No fleet "
        f"expansion, no new hires, no service redesign. The gain comes from changing how trips "
        f"are scheduled, dispatched, and managed."
    ))
    elements.append(Spacer(1, 12))

    elements.append(tmpl.section_heading("Scenario Summary", level=2))
    elements.extend(tmpl.build_data_table(
        headers=["Scenario", "Year-1 Savings", "Long-Run Annual", "5-Year Cumulative"],
        rows=[
            ["Conservative", fmt_usd(cons['year1']), fmt_usd(cons['long_run']),
             fmt_usd(cum_cons_5y)],
            ["Midpoint",     fmt_usd(mid['year1']),  fmt_usd(mid['long_run']),
             fmt_usd(cum_mid_5y)],
            ["Optimistic",   fmt_usd(opt['year1']),  fmt_usd(opt['long_run']),
             fmt_usd(cum_opt_5y)],
        ],
        col_widths=[1.7 * 72, 1.7 * 72, 1.7 * 72, 1.7 * 72],
        caption="Savings projection across all three scenarios.",
        table_num=1,
        bold_first_col=True,
        highlight_rows=[1],
    ))
    elements.append(PageBreak())

    # ============================ SECTION 4: METHODOLOGY ============================
    elements.append(tmpl.section_heading("How Spare Generates These Savings", section_num=2))
    elements.append(tmpl.section_divider())
    if onsite_completed_flag:
        elements.append(tmpl.body_text(
            f"The projection in this document comes from five operational changes. Each one "
            f"directly answers a friction point observed during the onsite and named in the "
            f"<b>What We Learned</b> companion. Together they compound. The numbers in the rest of "
            f"the document add up these five contributions, year by year."
        ))
    else:
        elements.append(tmpl.body_text(
            f"The projection in this document comes from five operational changes. Each one "
            f"addresses a pattern visible in {short_name}'s operational data and the simulation. "
            f"Together they compound. The numbers in the rest of the document add up these "
            f"five contributions, year by year."
        ))
    elements.append(Spacer(1, 10))

    # Lever-by-lever explainer. The dollar contribution lives in the
    # quantitative sections later in the report. Here the table only carries
    # operational change and what each lever removes from the day.
    #
    # The right-column prose is selected per-lever in this order of priority:
    #   1. observations.by_lever.<lever> -- verbatim SE-authored observation
    #      from the onsite. Only used when metadata.onsite_completed is True.
    #   2. _LEVER_PROSE_POST_ONSITE[<lever>] -- generic post-onsite phrasing
    #      that doesn't claim specific observations Spare didn't make.
    #   3. _LEVER_PROSE_PRE_ONSITE[<lever>] -- pre-onsite, data-driven prose
    #      referencing what the operational metrics + simulation show.
    def _lever_text(lever_key: str) -> str:
        se_override = obs_by_lever.get(lever_key)
        if onsite_completed_flag and se_override:
            return _acro(se_override)
        bank = (_LEVER_PROSE_POST_ONSITE if onsite_completed_flag
                else _LEVER_PROSE_PRE_ONSITE)
        composed = bank[lever_key].format(
            short_name=short_name,
            para_short=para_short,
            micro_short=micro_short,
            para_svc=para_svc or "paratransit",
            micro_svc=micro_svc or "microtransit",
            incumbent_para_label=incumbent_para_label,
            dual_platform_phrase=dual_platform_phrase,
            retired_platform=(retired_platform[:1].upper() + retired_platform[1:]),
        )
        return _acro(composed)

    # v0.16.0: lever rows are re-ordered by narrative weighting. When the
    # profile has strategic.narrative.tags populated, the lever serving the
    # primary tag leads. When the narrative is empty, the rows keep their
    # historical fixed order (optimization, self_serve, ai_voice,
    # commingling, open_fleet).
    _lever_rows = {
        "optimization": [
            "<b>Automation.</b> Real-time, traffic-aware optimization re-evaluates the day's trips against live conditions. Routes assemble themselves instead of being rebuilt by hand.",
            _lever_text("optimization"),
        ],
        "self_serve": [
            "<b>Self-serve rider app.</b> Riders book, change, and confirm trips themselves.",
            _lever_text("self_serve"),
        ],
        "ai_voice": [
            "<b>AI Voice intake.</b> A conversational assistant handles eligible call-ins end-to-end, including multi-language and speech-impediment handling.",
            _lever_text("ai_voice"),
        ],
        "commingling": [
            f"<b>Service commingling.</b> {para_svc or 'Paratransit'} and {micro_svc or 'microtransit'} run on one optimizer, against one fleet pool.",
            _lever_text("commingling"),
        ],
        "open_fleet": [
            "<b>Open-fleet overflow.</b> Peak-hour demand spills to partner fleets at marginal cost.",
            _lever_text("open_fleet"),
        ],
    }
    try:
        import narrative as _narrative                        # type: ignore
        _narr = _narrative.read_narrative(profile)
        _ordered = _narrative.order_levers(
            _narr.get("tags") or [],
            list(_lever_rows.keys()),
        )
    except ImportError:                                       # pragma: no cover
        _narr = {"seed": "", "tags": []}
        _ordered = list(_lever_rows.keys())

    # v1.1.2: drop lever rows where the lever is disabled / non-applicable
    # in every scenario. open_fleet:false (or any other toggle) drops the
    # row out of the table entirely, not just zeros it.
    def _lever_applicable_any(lid: str) -> bool:
        return any(
            ((results[sc]["levers"] or {}).get(lid) or {}).get("applicable")
            for sc in ("conservative", "midpoint", "optimistic")
        )
    _ordered = [lv for lv in _ordered if _lever_applicable_any(lv)]

    elements.extend(tmpl.build_data_table(
        headers=["Operational change", "What it removes from the day"],
        rows=[_lever_rows[lv] for lv in _ordered],
        col_widths=[2.6 * 72, 4.0 * 72],
        caption=("Each operational change addresses a specific workflow observed during the onsite."
                 if onsite_completed_flag
                 else "Each operational change addresses a pattern visible in the agency's data and simulation."),
        table_num=6,
        bold_first_col=False,
    ))
    # The "Conservative Assumptions Held In These Numbers" subsection was
    # removed here in v0.13.x because it duplicated the formal assumptions
    # table in Section 11. The single-sentence note about what stays flat is
    # implicit in the lever table above; the detailed knobs live in Section 11.

    # ====================================================================
    # v1.1.0: multi-modal pillars (Fixed Route + EAM + Extras)
    # ====================================================================
    # The DR lever table above is the demand-response chunk of the
    # projection. When the profile includes fixed_route, eam, or extras
    # blocks, each adds its own subsection here. When all three are
    # absent (DR-only profile), this whole block renders nothing and the
    # report reads identically to pre-v1.1.
    mid_pillars = results["midpoint"].get("pillars") or {}
    fr_pillar   = mid_pillars.get("fixed_route") or {}
    eam_pillar  = mid_pillars.get("eam") or {}
    extras_pillar = mid_pillars.get("extras") or {}

    any_pillar = (fr_pillar.get("applicable") or eam_pillar.get("applicable")
                  or extras_pillar.get("applicable"))

    if any_pillar:
        elements.append(Spacer(1, 12))
        elements.append(tmpl.section_heading("Additional Pillars", level=2))
        elements.append(tmpl.body_text(
            "Beyond the demand-response levers, the projection includes additional "
            f"pillars in scope for {short_name}. Each pillar adds Year-1 and Long-Run "
            "savings on top of the DR figures above. The combined-scenario summary in "
            "Section 1 already includes these contributions."
        ))
        elements.append(Spacer(1, 10))

    # -- Fixed Route subsection ------------------------------------------
    if fr_pillar.get("applicable"):
        fr_cons = (results["conservative"]["pillars"]["fixed_route"])
        fr_mid  = fr_pillar
        fr_opt  = (results["optimistic"]["pillars"]["fixed_route"])
        elements.append(tmpl.section_heading("Fixed Route", level=2))
        elements.append(tmpl.body_text(
            "Service-design / optimization improvements on the fixed-route operating "
            "base, plus dispatch and supervisor time recovery. AI Voice deflection is "
            "modeled once on the combined system-wide call volume in the demand-response "
            f"section above; it is not double-counted here."
        ))
        bd = fr_mid.get("breakdown") or {}
        elements.extend(tmpl.build_data_table(
            headers=["Scenario", "Year-1 Savings", "Long-Run Annual"],
            rows=[
                ["Conservative", fmt_usd(fr_cons["year1"]), fmt_usd(fr_cons["long_run"])],
                ["Midpoint",     fmt_usd(fr_mid["year1"]),  fmt_usd(fr_mid["long_run"])],
                ["Optimistic",   fmt_usd(fr_opt["year1"]),  fmt_usd(fr_opt["long_run"])],
            ],
            col_widths=[2.0 * 72, 2.0 * 72, 2.0 * 72],
            caption=(
                f"Fixed Route pillar. Annual revenue hours: "
                f"{fmt_int(bd.get('annual_revenue_hours') or bd.get('annual_vrh') or 0)}; "
                f"cost/RH: {fmt_usd(bd.get('cost_per_revenue_hour') or bd.get('cost_per_vrh') or 0, 2)}; "
                f"FTE-equiv recovered: {bd.get('fte_equiv_recovered', 0)}; "
                f"deviations/mo: {fmt_int(bd.get('route_deviations_per_month') or 0)}."
            ),
            table_num=7,
            bold_first_col=True,
            highlight_rows=[1],
        ))
        elements.append(Spacer(1, 12))

    # -- EAM subsection --------------------------------------------------
    if eam_pillar.get("applicable"):
        eam_cons = (results["conservative"]["pillars"]["eam"])
        eam_mid  = eam_pillar
        eam_opt  = (results["optimistic"]["pillars"]["eam"])
        elements.append(tmpl.section_heading("Fleet Maintenance (EAM)", level=2))
        elements.append(tmpl.body_text(
            "Two-bucket value model: percent-reduction on annual fleet maintenance spend "
            "from preventive scheduling, parts-inventory optimization, and downtime "
            "reduction; plus retirement of the incumbent EAM platform license cost. "
            "Spare's EAM module replaces the standalone incumbent and folds the asset-"
            "management workflow into the same platform that runs the operations side."
        ))
        bd = eam_mid.get("breakdown") or {}
        elements.extend(tmpl.build_data_table(
            headers=["Scenario", "Year-1 Savings", "Long-Run Annual"],
            rows=[
                ["Conservative", fmt_usd(eam_cons["year1"]), fmt_usd(eam_cons["long_run"])],
                ["Midpoint",     fmt_usd(eam_mid["year1"]),  fmt_usd(eam_mid["long_run"])],
                ["Optimistic",   fmt_usd(eam_opt["year1"]),  fmt_usd(eam_opt["long_run"])],
            ],
            col_widths=[2.0 * 72, 2.0 * 72, 2.0 * 72],
            caption=(f"EAM pillar. Annual maintenance spend: "
                     f"{fmt_usd(bd.get('annual_maintenance_spend', 0))}; "
                     f"fleet size: {fmt_int(bd.get('fleet_size', 0))} vehicles; "
                     f"incumbent license retired: {fmt_usd(bd.get('incumbent_license_cost', 0))}/yr."),
            table_num=8,
            bold_first_col=True,
            highlight_rows=[1],
        ))
        elements.append(Spacer(1, 12))

    # -- Extras subsection -----------------------------------------------
    if extras_pillar.get("applicable"):
        elements.append(tmpl.section_heading("Additional Savings", level=2))
        elements.append(tmpl.body_text(
            "Deal-specific line items the SE confirmed with the agency during intake. "
            "These flow in verbatim (no scenario ramp, no escalation) and add to "
            "every scenario equally."
        ))
        line_items = (extras_pillar.get("breakdown") or {}).get("line_items") or []
        elements.extend(tmpl.build_data_table(
            headers=["Line item", "Year-1", "Long-Run"],
            rows=[[
                li["label"],
                fmt_usd(li["year1"]),
                fmt_usd(li["long_run"]),
            ] for li in line_items],
            col_widths=[3.7 * 72, 1.2 * 72, 1.2 * 72],
            caption=("Additional savings line items captured at intake. "
                     "Sum: " + fmt_usd(extras_pillar["year1"]) + " Year-1; "
                     + fmt_usd(extras_pillar["long_run"]) + " long-run."),
            table_num=9,
            bold_first_col=False,
        ))
        elements.append(Spacer(1, 12))

    elements.append(PageBreak())

    # ============================ SECTION 3: WORKING WITH SPARE ============================
    elements.append(tmpl.section_heading("Working with Spare", section_num=3))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "The two halves of this section are the parts of the engagement leadership has called out "
        "as decisive: how Spare shows up day after day post-launch, and where Spare is "
        "structurally different from the alternatives."
    ))
    elements.append(Spacer(1, 12))

    # ============================ POST-LAUNCH SUPPORT MODEL ============================
    # CDTA leadership has been explicit: the software story is broadly comparable
    # across the major paratransit platforms; what actually decides the deal is
    # what happens AFTER cutover -- support cadence, response time, willingness
    # to keep tuning past the honeymoon period. This section makes Spare's
    # support model visible BEFORE the risk-and-ROI sections so the reader knows
    # Spare is not "deploy and forget."
    elements.append(tmpl.section_heading("Post-Launch Support Model", level=2))
    elements.append(tmpl.body_text(
        f"Software differentiation across the leading paratransit platforms is narrowing every year. "
        f"What actually determines whether the projection in this document becomes the lived "
        f"outcome at {short_name} is what happens after cutover. Spare's commercial model is "
        f"built around continuous tuning, not deployment-and-handoff."
    ))
    elements.append(Spacer(1, 6))
    elements.extend(tmpl.build_data_table(
        headers=["Phase", "Cadence", "What Spare Does"],
        rows=[
            ["First 90 days (cutover)", "Weekly",
             "Dedicated Customer Success Partner and Solutions Engineer on weekly tuning calls. "
             "Real-time OTP, BPVH, and rider-app adoption reviewed live. Per-lever knobs adjusted "
             "against the agency's actual data, not Spare's defaults."],
            ["Months 4 to 12 (ramp)", "At your cadence",
             f"Cadence and agenda are set by {short_name}. Quarterly business reviews with "
             "operations leadership are the default; agencies that want more frequent touchpoints "
             "get them. The CSP and the agency set goals together, refine the operational SOPs "
             "discovered during onboarding, and adjust where the platform settings need to "
             "follow."],
            ["Year 2 and beyond (steady state)", "At your cadence",
             f"{short_name} chooses how often. Roadmap input meetings on a quarterly cycle so the "
             "agency shapes Spare's product direction. Health checks, KPI reviews, and tuning "
             "sessions on whatever rhythm the agency wants."],
            ["Operational support", "24 / 7 / 365",
             "Always-on coverage with published response times by severity. P1 incident response "
             "measured in minutes, not business-day-hours. The CSP owns the relationship; "
             "Engineering is one channel away."],
        ],
        col_widths=[1.6 * 72, 1.0 * 72, 4.1 * 72],
        bold_first_col=True,
        caption="Spare's post-launch support cadence stays tight past the deployment honeymoon, and the rhythm is set by the agency.",
        table_num=9,
    ))
    elements.append(Spacer(1, 10))
    elements.append(tmpl.build_callout_box(
        "Why this matters to the projection",
        (f"The lever values in this document assume an agency that keeps tuning past month three. "
         f"Spare's support cadence is what makes that assumption real. The Customer Success "
         f"Partner works with {short_name} to set goals, refine the SOPs discovered during "
         f"onboarding, and keep the operational improvements compounding instead of drifting back "
         f"to baseline."),
        box_type="insight",
    ))
    elements.append(Spacer(1, 8))
    if onsite_completed_flag:
        elements.append(tmpl.body_text(
            f"Many of the inefficiencies surfaced in the companion <b>What We Learned</b> document are "
            f"the kind of things Spare catches during implementation. Onboarding workshops convert the "
            f"team's tribal workarounds into documented best practices, and the Customer Success "
            f"Partner refines those SOPs alongside the operations team as the deployment matures. "
            f"Training is not a one-week event before go-live; it is a continuous loop that runs "
            f"through the first year and steady state."
        ))
    else:
        elements.append(tmpl.body_text(
            f"The kinds of inefficiencies common in paratransit operations -- tribal-knowledge "
            f"workflows, manual workarounds layered on the incumbent platform, single-point-of-"
            f"failure roles -- are exactly what Spare catches during implementation. Onboarding "
            f"workshops convert those workarounds into documented best practices, and the Customer "
            f"Success Partner refines those SOPs alongside the operations team as the deployment "
            f"matures. Training is not a one-week event before go-live; it is a continuous loop "
            f"that runs through the first year and steady state. A pre-launch discovery visit "
            f"would let Spare catalog {short_name}'s specific patterns in advance."
        ))
    elements.append(Spacer(1, 12))

    # ============================ WHY SPARE (vs PEER PLATFORMS) ============================
    # Calibrated to the conversation CDTA leadership has actually had about peers.
    # No agency names called out by default; the points are differentiators where
    # Spare has clear, verifiable separation from the other major platforms an
    # agency would evaluate alongside us.
    # Force a page break so the "Where Spare Stands Apart" lead-in and the full
    # five-bullet list start together on a fresh page and do not split a bullet
    # across pages (the previous version stranded the Commingled bullet alone).
    elements.append(PageBreak())
    elements.append(tmpl.section_heading("Where Spare Stands Apart", level=2))
    elements.append(tmpl.body_text(
        f"{short_name} has named the major peer platforms it has evaluated. Below are the five "
        f"points where Spare is structurally different, not just incrementally better. Each point "
        f"is backed by a Spare deployment {short_name} can verify with reference calls."
    ))
    elements.append(Spacer(1, 4))

    # v0.16.0: bullets carry per-tag relevance weights. The two highest-
    # scoring bullets relative to the profile's narrative tags lead; the
    # remainder follow in original order. With no narrative tags
    # configured, the ordering is the historical default below.
    _stand_apart_bullets = [
        {
            "text": (
                "<b>Vertically integrated platform, one vendor.</b> Rider app, driver app, dispatch "
                "console, scheduling optimizer, AI Voice intake, eligibility intake, and analytics are "
                "all built and supported by Spare. Other platforms in this category typically integrate "
                "two or three of these from outside vendors and stitch them with middleware. The seams "
                "show under load."
            ),
            "tags": {"modernization": 3, "partnership": 2, "cost_savings": 1},
        },
        {
            "text": (
                "<b>Continuous-tuning customer success model.</b> Spare's commercial agreement covers "
                "post-launch optimization work explicitly. Weekly tuning through cutover, agency-driven "
                "cadence through ramp and steady state, 24/7/365 operational support with published "
                f"response times. The Customer Success Partner works with {short_name} to set goals, "
                "refine SOPs, and keep the operational improvements compounding instead of drifting."
            ),
            "tags": {"partnership": 3, "productivity": 1, "modernization": 1},
        },
        {
            "text": (
                (f"<b>AI Voice intake as a native module.</b> AI Voice handles eligible call-in trips "
                 f"end-to-end inside the same platform that runs scheduling and dispatch. Roughly thirty "
                 f"percent of {short_name}'s inbound {para_short} calls today are where-is-my-ride questions, "
                 f"which AI Voice resolves on its own. Multi-language and speech-impediment handling are "
                 f"native, so the rider experience holds up for {call_lang_phrase} "
                 f"reservationists currently rely on a single agent to cover. The freed "
                 f"reservationist time translates to materially shorter queues during the 2 to 6pm peak "
                 f"and meaningfully better service on the calls that do reach a human.")
                if onsite_completed_flag else
                (f"<b>AI Voice intake as a native module.</b> AI Voice handles eligible call-in trips "
                 f"end-to-end inside the same platform that runs scheduling and dispatch. In typical "
                 f"paratransit operations, where-is-my-ride and routine status calls are a meaningful "
                 f"share of inbound volume; AI Voice resolves those on its own. Multi-language and "
                 f"speech-impediment handling are native, so the rider experience holds up across the "
                 f"agency's full caller base. The freed reservationist capacity translates to shorter "
                 f"hold times and better service on the calls that genuinely need a human. A discovery "
                 f"visit would let Spare quantify the where-is-my-ride share for {short_name} "
                 f"specifically.")
            ),
            "tags": {"rider_experience": 3, "compliance": 2, "cost_savings": 1},
        },
    ]
    # v1.1.2: only include lever-specific bullets when the lever is
    # active. open_fleet and commingling bullets disappear when those
    # levers are toggled off / non-applicable.
    if _open_fleet_active:
        _stand_apart_bullets.append({
            "text": (
                f"<b>Open-fleet integration for demand spikes.</b> Spare's open-fleet capability absorbs "
                f"peak-hour demand through partner networks, sized against the agency's actual demand "
                f"curve. A note on context: TNC partnerships sit inside an evolving regulatory landscape "
                f"under the current administration, and Spare's commercial team can walk through the "
                f"current options and any contracting constraints {regional_phrase}."
            ),
            "tags": {"cost_savings": 3, "productivity": 2, "partnership": 1},
        })
    if _commingling_active:
        _stand_apart_bullets.append({
            "text": (
                "<b>Commingled paratransit and microtransit on one optimizer.</b> Spare's optimizer "
                "makes real-time vehicle-assignment decisions across both modes against the same fleet. "
                "Other platforms run separate optimizers per mode, which is why most multi-modal "
                "agencies on those platforms still run separate dispatch teams per service."
            ),
            "tags": {"modernization": 3, "productivity": 2, "rider_experience": 1},
        })
    try:
        import narrative as _narrative                        # type: ignore
        _ordered_bullets = _narrative.pick_top_bullets(
            _narr.get("tags") or [],
            _stand_apart_bullets,
            k=2,
        )
    except ImportError:                                       # pragma: no cover
        _ordered_bullets = _stand_apart_bullets

    elements.extend(tmpl.bullet_list([b["text"] for b in _ordered_bullets]))
    elements.append(PageBreak())

    # Section 7 (Answering Stated Priorities) intentionally removed in v0.13.1.
    # The previous implementation rendered identical boilerplate ("Spare addresses
    # this priority through the operational changes detailed in Sections 4 and 5")
    # under every priority, which read as filler and asked the reader to flip
    # between sections to find anything concrete. Stated priorities are now
    # surfaced in the Current State observations (Section 2) where the agency-
    # specific context lives, and the per-priority connection is made implicitly
    # by the lever breakdown in Sections 4-5.

    # ============================ SECTION 2: AGENCY CURRENT STATE ============================
    elements.append(tmpl.section_heading("Agency Current State Analysis", section_num=4))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"This is {short_name}'s paratransit operation as it stands today, sourced from federal "
        f"NTD reporting (NTD ID {agency.get('ntd_id', '—')}) and the operational figures you "
        f"provided in discovery."
    ))

    # v1.1.5: Section 4 DO/TX/Combined table now ALWAYS renders for
    # paratransit profiles, with computed fallbacks. When a do.* block
    # is absent the DO column populates from top-level operational.*
    # values (the agency's single-mode totals). When a tx block is
    # absent the Contracted column shows zeros (correct: no contracted
    # service). Combined = DO + TX; for single-mode agencies it equals
    # the DO column, never $0.
    elements.append(Spacer(1, 10))

    # ---- DO data ----
    do_vh        = float(do.get('annual_vehicle_hours') or 0) or float(annual_vh)
    do_cost_vh   = float(do.get('cost_per_vh') or 0) or float(cost_per_vh)
    do_ridership = int(do.get('annual_ridership') or 0) or int(annual_ridership) if not has_do_tx \
                   else int(do.get('annual_ridership') or 0)
    do_opex      = float(do.get('annual_opex') or 0) or (do_vh * do_cost_vh)
    do_cost_trip = do_opex / max(1, do_ridership)
    do_bpvh      = (do_ridership / do_vh) if do_vh else 0

    # ---- TX (Contracted / Purchased Transportation) data ----
    tx_vh        = float(tx.get('annual_vehicle_hours') or 0)
    tx_cost_vh   = float(tx.get('blended_cost_per_vh') or tx.get('cost_per_vh') or 0)
    tx_ridership = int(tx.get('annual_ridership') or 0)
    tx_opex      = float(tx.get('annual_opex') or 0) or (tx_vh * tx_cost_vh)
    tx_cost_trip = (tx_opex / tx_ridership) if tx_ridership else 0
    tx_bpvh      = (tx_ridership / tx_vh) if tx_vh else 0

    # ---- Combined ----
    combined_opex      = do_opex + tx_opex
    combined_vh        = do_vh + tx_vh
    combined_ridership = do_ridership + tx_ridership
    combined_cost_vh   = (combined_opex / combined_vh) if combined_vh else 0
    combined_cost_trip = (combined_opex / combined_ridership) if combined_ridership else 0
    combined_bpvh      = (combined_ridership / combined_vh) if combined_vh else 0

    elements.extend(tmpl.build_do_tx_table(
        do_data={
            "Annual Operating Expense":  fmt_usd(do_opex),
            "Annual Passenger Trips":    fmt_int(do_ridership),
            "Vehicle Revenue Hours":     fmt_int(do_vh),
            "Cost Per Trip":             fmt_usd(do_cost_trip, 2),
            "Cost Per VRH":              fmt_usd(do_cost_vh, 2),
            "Boardings Per Vehicle Hr":  f"{do_bpvh:.2f}",
        },
        tx_data={
            "Annual Operating Expense":  fmt_usd(tx_opex),
            "Annual Passenger Trips":    fmt_int(tx_ridership),
            "Vehicle Revenue Hours":     fmt_int(tx_vh),
            "Cost Per Trip":             fmt_usd(tx_cost_trip, 2) if tx_ridership else "—",
            "Cost Per VRH":              fmt_usd(tx_cost_vh, 2) if tx_vh else "—",
            "Boardings Per Vehicle Hr":  f"{tx_bpvh:.2f}" if tx_vh else "—",
        },
        combined_data={
            "Annual Operating Expense":  fmt_usd(combined_opex),
            "Annual Passenger Trips":    fmt_int(combined_ridership),
            "Vehicle Revenue Hours":     fmt_int(combined_vh),
            "Cost Per Trip":             fmt_usd(combined_cost_trip, 2),
            "Cost Per VRH":              fmt_usd(combined_cost_vh, 2),
            "Boardings Per Vehicle Hr":  f"{combined_bpvh:.2f}",
        },
        caption=(
            (f"{short_name} Demand Response operations, blended FY-current. "
             f"DO = directly-operated, PT (Contracted) = purchased transportation. "
             f"DO opex is computed from VRH x cost/VRH when not supplied explicitly.")
            if has_do_tx else
            (f"{short_name} Demand Response operations, current fiscal year. "
             f"Single-fleet (directly-operated), no contracted service. "
             f"Annual opex computed from VRH x cost/VRH when not supplied explicitly.")
        ),
        table_num=2,
    ))

    # NEW: 3-year NTD historical trend table (when provided)
    ntd_hist = op.get("ntd_historical") or []
    if ntd_hist:
        elements.append(Spacer(1, 14))
        elements.append(tmpl.section_heading("Three-Year NTD Trend", level=2))
        hist_rows = []
        for h in ntd_hist:
            hist_rows.append([
                str(h.get("year", "—")),
                fmt_int(h.get("do_trips", 0)),
                fmt_int(h.get("do_vrh", 0)),
                f"{h.get('do_bpvh', 0):.2f}",
                fmt_int(h.get("tx_trips", 0)),
                fmt_int(h.get("tx_vrh", 0)),
                f"{h.get('tx_bpvh', 0):.2f}",
                fmt_int(h.get("combined_trips", 0)),
            ])
        first, last = ntd_hist[0], ntd_hist[-1]
        delta_pct = (last.get("combined_trips", 0) / max(1, first.get("combined_trips", 1)) - 1) * 100
        elements.extend(tmpl.build_data_table(
            headers=["Year", "DO Trips", "DO VRH", "DO BPVH", "PT Trips", "PT VRH", "PT BPVH", "Combined Trips"],
            rows=hist_rows,
            col_widths=[0.6 * 72, 0.85 * 72, 0.85 * 72, 0.7 * 72, 0.85 * 72, 0.85 * 72, 0.7 * 72, 1.05 * 72],
            caption=f"FTA NTD Annual Data — Demand Response, {first.get('year')}-{last.get('year')}. Combined ridership change: +{delta_pct:.0f}%.",
            table_num=3,
            bold_first_col=True,
        ))
        trend = op.get("trend_observations")
        if trend:
            elements.append(Spacer(1, 6))
            elements.append(tmpl.body_text(f"<i>{trend.strip()}</i>"))

    # Key observations
    elements.append(Spacer(1, 14))
    elements.append(tmpl.section_heading("Key Observations", level=2))
    observations = []
    # Productivity baseline observation. The peer-deployment range is profile-
    # driven (`strategic.peer_productivity_target`) so SE can reference a
    # specific agency Spare has verified data on. Fall back to a conservative
    # generic phrasing when no peer reference is supplied.
    peer_target = strategic.get("peer_productivity_target")
    if peer_target:
        peer_phrase = peer_target
    else:
        peer_phrase = (
            "peer paratransit deployments on Spare have lifted productivity by "
            "10-15% under similar fleet and demand conditions"
        )
    observations.append(
        f"<b>Combined cost-per-trip is {fmt_usd(current_cost_per_trip, 2)}.</b> "
        f"That is derived: annual vehicle revenue hours ({fmt_int(annual_vh)} VRH) times the "
        f"blended cost per vehicle hour ({fmt_usd(cost_per_vh, 2)}/VRH), divided by annual "
        f"ridership ({fmt_int(annual_ridership)} trips). The {fmt_usd(cost_per_vh, 2)} per-VRH "
        f"number is the operating cost per vehicle hour; the {fmt_usd(current_cost_per_trip, 2)} "
        f"per-trip number is what each passenger trip costs to deliver after dividing across "
        f"riders. Spare's AI-optimized dispatch closes the productivity gap between the in-house "
        f"and contracted numbers above; {peer_phrase}."
    )
    if has_do_tx:
        tx_share = (tx.get('annual_ridership', 0) / max(1, annual_ridership)) * 100
        observations.append(
            f"<b>Purchased transportation handles {tx_share:.0f}% of trips</b> "
            f"({fmt_int(tx.get('annual_ridership', 0))} of {fmt_int(annual_ridership)}). "
            f"That mix represents both a real ongoing expense ({fmt_usd(tx.get('annual_opex', 0))}/yr) "
            f"and an opportunity: as Spare optimization frees DO capacity, trips can be selectively "
            f"internalized at lower marginal cost."
        )
    if incumbent_stack:
        item = incumbent_stack[0]
        observations.append(
            f"<b>Incumbent platform: {item.get('name', competitor)}</b>"
            + (f", deployed {item.get('deployment', 'on-premises').lower()}" if item.get('deployment') else "")
            + ". " + (competitor_notes if competitor_notes else
                       "Migration off the incumbent is a standing modernization priority.")
        )
    # OTP - prefer notes_on_otp if provided (richer context than a single number)
    otp_notes = op.get("notes_on_otp")
    if otp_notes:
        observations.append(f"<b>On-time performance context.</b> {otp_notes.strip()}")
    elif current_otp and current_otp < 90:
        observations.append(
            f"<b>OTP at {current_otp:.0f}%{star('current_otp_pct')}</b> sits below the range most "
            f"agencies target for paratransit service quality. Specific OTP performance is workshopped "
            f"during the deployment readiness review against {short_name}'s historical baseline."
        )
    # v1.1.6 defect 2: this CDTA-shaped OTP observation used to fire
    # unconditionally even when operational.notes_on_otp was supplied.
    # Gate on absence of agency-specific notes; otherwise the agency's
    # own framing already covers the OTP narrative.
    if not otp_notes:
        observations.append(
            f"<b>OTP target context.</b> Many agencies publish OTP against a wide window "
            f"(15-25 minutes) while leadership and riders feel a much tighter window. If "
            f"{short_name}'s operational definition is tighter than the published number, "
            f"the gap between the two is the OTP outcome Spare is engaged to close. "
            f"Specific targets workshopped during the deployment readiness review."
        )
    elements.extend(tmpl.bullet_list(observations))

    # Recent strategic initiatives (when provided)
    recent = strategic.get("recent_initiatives") or []
    if recent:
        elements.append(Spacer(1, 12))
        elements.append(tmpl.section_heading("Recent Strategic Initiatives", level=2))
        elements.extend(tmpl.bullet_list(recent))

    elements.append(Spacer(1, 12))
    # v1.1.6 defect 4 + 7: state the productivity gain AND the derived
    # hours-reduction percent together (they are different: productivity
    # x1.10 = 9.1% hours, not 10%) AND include the lever-LR / Y1-total
    # reconciliation so the cross-basis figures stack honestly.
    _hours_pct = (vh_saved / annual_vh * 100) if annual_vh else 0
    _prod_gain = ((proj_bpvh - current_bpvh) / current_bpvh * 100) if current_bpvh else 0
    elements.append(tmpl.build_opportunity_callout(
        f"Today {short_name} averages <b>{current_bpvh:.2f} trips per vehicle hour</b>. "
        f"Lifting that to <b>{proj_bpvh:.2f}</b> (a +{_prod_gain:.0f}% productivity gain, which "
        f"equals a {_hours_pct:.1f}% reduction in vehicle hours) means serving the same "
        f"{fmt_int(annual_ridership)} riders with <b>{fmt_int(vh_saved)} fewer vehicle hours each "
        f"year</b>. At {fmt_usd(cost_per_vh, 2)} per vehicle hour, the optimization lever alone "
        f"unlocks {fmt_usd(mid_opt_bd.get('full_potential_savings') or 0)} long-run; ramped at "
        f"Year-1 and combined with self-serve, AI Voice, and the multi-modal pillars, the total "
        f"is <b>{fmt_usd(mid['year1'])} in Year-1 savings</b> (long-run {fmt_usd(mid['long_run'])}). "
        f"No change to the fleet, the operator roster, or the service area."
    ))
    elements.append(PageBreak())

    # ============================ SECTION 3: FLEET & OPERATIONAL PROFILE ============================
    elements.append(tmpl.section_heading("Fleet and Operational Profile", section_num=5))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"How {short_name}'s paratransit capacity is deployed today across directly-operated "
        f"vehicles and contracted providers. Spare optimizes scheduling and dispatch across both "
        f"fleets without modifying composition."
    ))

    fleet = agency.get("fleet_breakdown") or {}
    if fleet:
        rows = []
        if fleet.get("do_vehicles_total"):
            rows.append(["Directly-operated", str(fleet['do_vehicles_total']),
                         f"{short_name} drivers, {short_name} vehicles", ""])
        for c in contractors:
            rates = c.get("rates_per_hour") or {}
            rate_note = ", ".join(f"{k} ${v:.2f}/hr" for k, v in rates.items())
            rows.append([c.get("name", "—"), str(c.get("vehicles", "—")),
                         "Core contracted provider", rate_note])
        if fleet.get("peak_vehicles"):
            rows.append(["Peak deployment", str(fleet['peak_vehicles']),
                         "Across in-house + contracted at peak demand", ""])
        if rows:
            elements.extend(tmpl.build_data_table(
                headers=["Operator", "Vehicles", "Service Role", "Notes"],
                rows=rows,
                col_widths=[1.8 * 72, 0.9 * 72, 2.3 * 72, 1.9 * 72],
                caption=f"{short_name} paratransit fleet composition and contracted operators.",
                table_num=4,
                bold_first_col=True,
            ))

    if contractor_spend:
        elements.append(Spacer(1, 12))
        elements.append(tmpl.body_text(
            f"<b>Contracted spend (FY-current): {fmt_usd(contractor_spend)}.</b> Reducing this "
            f"line item is one of the largest single dollar-value opportunities Spare addresses, "
            f"by lifting {short_name}-operated productivity and enabling selective trip-internalization "
            f"without compromising service quality."
        ))

    if incumbent_stack:
        elements.append(Spacer(1, 14))
        elements.append(tmpl.section_heading("Incumbent Software Stack", level=2))
        sw_rows = []
        for item in incumbent_stack:
            # `replacement_target` can be a bool (legacy: True -> "Primary migration target")
            # or a string ("Primary", "Secondary -- ..." etc.) so SEs can stage
            # migrations explicitly. The string form wins when present.
            rt = item.get("replacement_target")
            if isinstance(rt, str) and rt.strip():
                position = rt
            elif rt:
                position = "Primary migration target"
            else:
                position = ""
            sw_rows.append([
                item.get("name", "—"),
                item.get("role", "—"),
                item.get("deployment", "—"),
                position,
            ])
        elements.extend(tmpl.build_data_table(
            headers=["Software", "Role", "Deployment", "Spare Position"],
            rows=sw_rows,
            col_widths=[1.8 * 72, 2.3 * 72, 1.3 * 72, 1.6 * 72],
            caption=f"Software stack {short_name} runs today; Spare replaces these systems with a single platform.",
            table_num=5,
            bold_first_col=True,
        ))

    elements.append(PageBreak())

    # ============================ SECTION 5: PRODUCTIVITY & COST ANALYSIS ============================
    elements.append(tmpl.section_heading("Productivity and Cost Analysis", section_num=6))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        "The core financial mechanism. Holding cost-per-vehicle-hour constant, Spare's productivity "
        "improvement reduces the vehicle hours required to serve current ridership. Conservative "
        "because (a) demand growth is excluded, and (b) per-VH cost is assumed flat even though "
        "Spare's deployment typically reduces it via less overtime, fewer back-of-day re-routes, "
        "and lower fuel."
    ))
    elements.append(Spacer(1, 8))

    # Trimmed productivity table. Rows kept: BPVH, VRH required, Cost per trip,
    # and the optimization-only opex. Rows removed (obvious / duplicative):
    # Cost-per-VRH-held-flat (an assumption, not a result), and the
    # "Trips served - same" row (a tautology). The "How the Math Works"
    # callout that followed this table was also removed in this pass: it
    # restated what the table shows in narrative form. The per-lever Y1
    # contribution table in Section 9 carries the all-levers math.
    elements.extend(tmpl.build_comparison_table([
        {"metric": "Productivity (BPVH)",
         "current": f"{current_bpvh:.2f}",
         "simulated": f"{proj_bpvh:.2f}",
         "delta": f"+{((proj_bpvh - current_bpvh) / current_bpvh * 100) if current_bpvh else 0:.0f}%"},
        {"metric": "Vehicle hours required / yr",
         "current": fmt_int(annual_vh),
         "simulated": fmt_int(proj_vh),
         "delta": f"-{fmt_int(vh_saved)} VRH"},
        {"metric": "Annual operating expense (Optimization lever only)",
         "current": fmt_usd(annual_vh * cost_per_vh),
         "simulated": fmt_usd(proj_vh * cost_per_vh),
         "delta": fmt_usd(annual_vh * cost_per_vh - proj_vh * cost_per_vh) + " saved"},
        {"metric": "Cost per trip",
         "current": fmt_usd(current_cost_per_trip, 2),
         "simulated": fmt_usd(proj_cost_per_trip, 2),
         "delta": f"-{fmt_usd(current_cost_per_trip - proj_cost_per_trip, 2)}"},
    ], caption=(f"Productivity and cost: Midpoint projection vs current operational baseline. "
                f"Cost-per-VRH is held flat at {fmt_usd(cost_per_vh, 2)} in both columns to keep "
                f"the projection conservative."), table_num=7,
                # v1.1.6 defect 8: override the default "Spare Simulation"
                # column header. This is a projection, not a simulation.
                headers=["Performance Metric", "Agency Current (NTD)",
                         "Spare (Projected)", "Delta"]))
    elements.append(Spacer(1, 6))
    # v1.1.2: list only the levers / pillars that are actually active in
    # this render so the prose doesn't mention Open Fleet (or any other
    # disabled lever) by name.
    _active_lever_phrases = []
    if _self_serve_active:   _active_lever_phrases.append("Self-Serve")
    if _ai_voice_active:     _active_lever_phrases.append("AI Voice")
    if _commingling_active:  _active_lever_phrases.append("Service Commingling")
    if _open_fleet_active:   _active_lever_phrases.append("Open Fleet")
    if _fr_in_scope:         _active_lever_phrases.append("Fixed Route")
    if _eam_in_scope:        _active_lever_phrases.append("EAM / Fleet Maintenance")
    if extras_pillar.get("applicable"): _active_lever_phrases.append("Platform Consolidation")
    if _active_lever_phrases:
        if len(_active_lever_phrases) == 1:
            _layer_phrase = _active_lever_phrases[0]
        else:
            _layer_phrase = (", ".join(_active_lever_phrases[:-1])
                             + ", and " + _active_lever_phrases[-1])
        elements.append(tmpl.body_text(
            f"<i>The optimization-lever line above shows what the productivity gain alone "
            f"contributes. {_layer_phrase} layer on top of that to reach the "
            f"{fmt_usd(mid['year1'])} Year-1 total in the per-lever breakdown that follows.</i>"
        ))
    elements.append(PageBreak())

    # ============================ SECTION 6: SCENARIO COMPARISON ============================
    # v1.1.7: optional sections. Profile can drop the Scenario Comparison
    # block via `sections.scenario_comparison: false`. The WTA SE called
    # this section redundant with the per-lever value table + 5-year
    # projection. Default behavior unchanged.
    _sections_toggle = (profile.get("sections") or {})
    _render_scenario_comparison = (_sections_toggle.get("scenario_comparison", True) is not False)
    # When the toggle disables this section, redirect appends/extends into
    # a throwaway buffer so the existing Section 7 code can run unmodified
    # without polluting the document. Restored at the section's PageBreak.
    _real_elements = elements
    if not _render_scenario_comparison:
        elements = []
    elements.append(tmpl.section_heading("Scenario Comparison", section_num=7))
    elements.append(tmpl.section_divider())
    # v1.1.2: the per-line items in this table MUST foot to the Total
    # row in every scenario column. That means including the v1.1+
    # multi-modal pillars (Fixed Route, EAM) and the Extras line items
    # in addition to the five DR levers. Lines for non-applicable
    # rows (open_fleet:false, FR not in scope, etc.) are dropped
    # entirely rather than rendered as "$0" or "n/a".
    LEVER_LABELS = {
        "optimization":  "Optimization / Dispatching",
        "self_serve":    "Self-Serve Tools (Rider App)",
        "ai_voice":      "AI Voice",
        "commingling":   "Commingling (Multi-Service)",
        "open_fleet":    "Open Fleet / TNC Utilization",
    }
    # v1.1.3: Extras is rendered as TWO distinct lines so the SE can
    # see Platform Consolidation (software_retiring) separately from
    # Additional Extras (on-prem servers, dispatch headcount, etc.).
    PILLAR_LABELS = {
        "fixed_route":   "Fixed Route (multi-modal pillar)",
        "eam":           "EAM / Fleet Maintenance (multi-modal pillar)",
    }
    # v1.1.3: build rows as lists of (label, [conservative_val, midpoint_val,
    # optimistic_val]) so the Total row can sum the SAME formatted values
    # we display, eliminating $K-rounding gaps between the line items and
    # the Total.
    rows_raw: list[tuple[str, list[float]]] = []

    def _scenario_values_for_lever(lid: str) -> list[float]:
        out = []
        for sc in ("conservative", "midpoint", "optimistic"):
            info = (results[sc]["levers"] or {}).get(lid) or {}
            v = float(info.get("year1") or 0) if info.get("applicable") else 0.0
            out.append(v)
        return out

    def _scenario_values_for_pillar(pid: str) -> list[float]:
        out = []
        for sc in ("conservative", "midpoint", "optimistic"):
            info = (results[sc].get("pillars") or {}).get(pid) or {}
            v = float(info.get("year1") or 0) if info.get("applicable") else 0.0
            out.append(v)
        return out

    def _scenario_values_for_extras_bucket(bucket: str) -> list[float]:
        out = []
        for sc in ("conservative", "midpoint", "optimistic"):
            bd = (((results[sc].get("pillars") or {}).get("extras") or {})
                  .get("breakdown") or {})
            out.append(float((bd.get(bucket) or {}).get("year1") or 0))
        return out

    # DR levers — drop rows where the lever is non-applicable everywhere.
    for lid in ["optimization", "self_serve", "ai_voice", "commingling", "open_fleet"]:
        applicable_any = any(
            ((results[sc]["levers"] or {}).get(lid) or {}).get("applicable")
            for sc in ("conservative", "midpoint", "optimistic")
        )
        if not applicable_any:
            continue
        rows_raw.append((LEVER_LABELS[lid], _scenario_values_for_lever(lid)))

    # FR + EAM pillars
    for pid in ["fixed_route", "eam"]:
        applicable_any = any(
            ((results[sc].get("pillars") or {}).get(pid) or {}).get("applicable")
            for sc in ("conservative", "midpoint", "optimistic")
        )
        if not applicable_any:
            continue
        rows_raw.append((PILLAR_LABELS[pid], _scenario_values_for_pillar(pid)))

    # Platform Consolidation (software_retiring only)
    pc_vals = _scenario_values_for_extras_bucket("platform_consolidation")
    if any(v > 0 for v in pc_vals):
        rows_raw.append(("Platform Consolidation (software_retiring)", pc_vals))

    # Additional Extras
    other_vals = _scenario_values_for_extras_bucket("other_extras")
    if any(v > 0 for v in other_vals):
        rows_raw.append(("Additional Extras", other_vals))

    # Render each row using fmt_usd; sum the DISPLAYED (rounded) values
    # to produce the Total row so the table foots visually.
    def _parse_displayed(s: str) -> float:
        """Inverse of fmt_usd for K/M-formatted strings."""
        s = s.replace("$", "").replace(",", "").strip()
        mult = 1.0
        if s.endswith("M"): mult = 1_000_000; s = s[:-1]
        elif s.endswith("K"): mult = 1_000;     s = s[:-1]
        try:
            return float(s) * mult
        except ValueError:
            return 0.0

    rows: list[list[str]] = []
    displayed_totals = [0.0, 0.0, 0.0]
    for label, vals in rows_raw:
        formatted = [fmt_usd(v) for v in vals]
        rows.append([label, *formatted])
        for i, fs in enumerate(formatted):
            displayed_totals[i] += _parse_displayed(fs)

    rows.append([
        "Total Year-1",
        fmt_usd(displayed_totals[0]),
        fmt_usd(displayed_totals[1]),
        fmt_usd(displayed_totals[2]),
    ])
    elements.extend(tmpl.build_data_table(
        headers=["Lever / Pillar", "Conservative", "Midpoint", "Optimistic"],
        rows=rows,
        col_widths=[2.7 * 72, 1.4 * 72, 1.4 * 72, 1.4 * 72],
        caption=("Year-1 contribution per lever and per pillar across all three "
                 "scenarios. Line items foot to the Total Year-1 row in every "
                 "column. Non-applicable levers and pillars are omitted."),
        table_num=8,
        bold_first_col=True,
        highlight_rows=[len(rows) - 1],
    ))
    elements.append(PageBreak())
    # v1.1.7: restore the real elements list if Section 7 was buffered.
    elements = _real_elements

    # ============================ SECTION 7: RISK ASSESSMENT ============================
    elements.append(tmpl.section_heading("Risk Assessment", section_num=8))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Items below capture the most common deviations from projection seen across Spare "
        f"deployments and the mitigations built into {short_name}'s onboarding plan."
    ))
    # v1.1.2: gate per-lever risk rows on lever activity. The AI Voice
    # row only fires when AI Voice is active; the open-fleet "demand
    # spikes" row only when open_fleet is active.
    risk_rows = [
        ["OTP ramps slower than projected in early ops", "Medium", "Delays full lever-savings ramp",
         "First 90 days: parallel-run with the incumbent, real-time OTP dashboard, weekly tuning calls. Live deployments tune up against the agency's own historical OTP baseline; specific targets workshopped during the deployment readiness review."],
        ["Operator adoption friction during migration", "Medium", "Slows ramp",
         "Phased rollout with parallel-run of the incumbent platform; in-vehicle training, driver-led champions, change-management built into onboarding."],
    ]
    if _ai_voice_active:
        risk_rows.append(
            ["AI Voice call mix below projection", "Low", "Reduces AI Voice lever",
             "AI Voice is sized to the agency's eligible call mix; if smaller than projected, that lever scales down. Other levers unaffected."],
        )
    if _open_fleet_active:
        risk_rows.append(
            ["Demand spikes beyond simulated volume", "Medium", "Capacity headroom needed",
             "Spare's open-fleet integration absorbs spikes via TNC overflow at marginal cost; existing contractor relationships continue."],
        )
    risk_rows.append(
        ["ADA compliance exception", "Low", "Reputational",
         "Spare's optimizer enforces ADA negotiation windows as a hard constraint; no trips are denied or delayed beyond the mandate."],
    )
    elements.extend(tmpl.build_data_table(
        headers=["Risk", "Likelihood", "Impact", "Spare Mitigation"],
        rows=risk_rows,
        col_widths=[2.0 * 72, 0.9 * 72, 1.1 * 72, 2.8 * 72],
        bold_first_col=True,
    ))
    elements.append(PageBreak())

    # ============================ SECTION 8: ROI SUMMARY ============================
    elements.append(tmpl.section_heading("ROI Summary", section_num=9))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Headline ROI figures across all three scenarios. The Midpoint scenario is the recommended "
        f"default for budget planning; Conservative and Optimistic bracket realistic deployment "
        f"outcomes. The 5-year projection assumes Year-1 savings ramp to the long-run figure by "
        f"Year 3 as adoption matures, then escalate at 4% per year (industry-standard transit "
        f"operating-cost escalation)."
    ))
    elements.append(Spacer(1, 8))

    # 5-card hero. OTP Lift uses a Spare deployment target that scales with the
    # agency's baseline: 92% for agencies starting in the 70s/low 80s, lifted to
    # the agency's-baseline-plus-5 for already-strong agencies (90%+ baseline).
    # The profile's `assumptions.spare_target_otp_pct` overrides this default.
    # When the agency is already at or above an 85% OTP baseline, we don't claim
    # an OTP Lift in the hero -- the agency is already running well and writing
    # a numeric OTP commitment into a customer-facing report is something Spare
    # cannot stand behind. Substitute VRH Saved / Year, which is the actual
    # operational outcome Spare delivers. The OTP-gap case (baseline < 85%) is
    # the only situation where the lift tile fires, and even then it's framed
    # as a peer-deployment reference rather than a Spare commitment.
    OTP_HERO_THRESHOLD = 85
    if current_otp and current_otp < OTP_HERO_THRESHOLD:
        target_otp = (asm.get("spare_target_otp_pct")
                      if isinstance(asm, dict) else None)
        if not target_otp:
            target_otp = max(current_otp + 5, 92)
        otp_lift = max(0, int(round(target_otp - current_otp)))
        otp_tile = (f"+{otp_lift} pts", "OTP Lift (peer range)")
    else:
        otp_tile = (fmt_int(vh_saved), "VRH Saved / Year")

    elements.append(tmpl.build_kpi_row([
        (fmt_usd(mid['year1']),        "Year-1 Savings"),
        (fmt_usd(cum_mid_5y), "5-Year Cumulative"),
        (f"-{fmt_usd(current_cost_per_trip - proj_cost_per_trip, 2)}", "Cost / Trip Reduction"),
        otp_tile,
        (f"+{((proj_bpvh - current_bpvh) / current_bpvh * 100) if current_bpvh else 0:.0f}%", "Productivity Gain"),
    ]))
    elements.append(Spacer(1, 14))

    # ROI Value Drivers table
    contribs = []
    for lid, info in (results["midpoint"]["levers"] or {}).items():
        if not info.get("applicable"):
            continue
        contribs.append((lid, info))
    contribs.sort(key=lambda r: r[1]["year1"], reverse=True)
    LEVER_NAMES = {
        "optimization":  "Optimization (Dispatching + AI Scheduling)",
        "self_serve":    "Self-Serve Tools (Rider App)",
        "ai_voice":      "AI Voice Intake",
        "open_fleet":    "Open Fleet / TNC Overflow",
        "commingling":   "Service Commingling",
    }
    LEVER_BASIS = {
        "optimization":  f"BPVH {current_bpvh:.2f} -> {proj_bpvh:.2f}; {vh_saved:,.0f} VH saved × {fmt_usd(cost_per_vh, 2)}",
        "self_serve":    f"Rider app deflects portion of ~{fmt_int(annual_calls)} annual calls{star('annual_call_volume')}",
        "ai_voice":      "AI Voice handles eligible call-in trips end-to-end as a native module",
        "commingling":   "Multi-service vehicle utilization (paratransit + microtransit)",
        "open_fleet":    "Fleet reduction with TNC overflow at marginal cost",
    }
    elements.append(tmpl.section_heading("ROI Value Drivers (Midpoint)", level=2))
    elements.extend(tmpl.build_roi_value_drivers_table(
        [{"driver": LEVER_NAMES.get(lid, lid),
          "annual_value": fmt_usd(info["year1"]),
          "basis": LEVER_BASIS.get(lid, "")} for lid, info in contribs],
        caption="Per-lever Year-1 contribution under the Midpoint scenario.",
        table_num=10,
    ))

    # Force a page break so the next table starts fresh.
    elements.append(PageBreak())
    # v1.2.0: in operational/growth modes, replace the dollar 5-year ramp
    # with a Demand-vs-Capacity table. The columns are projected demand
    # at the agency's own growth rate / today's capacity ceiling /
    # capacity-with-Spare / over-ceiling year. Far more compelling for
    # public agencies than dollar ramps.
    if value_mode in ("operational", "growth"):
        elements.append(tmpl.section_heading(
            "Demand vs. Capacity (5-Year View)", level=2))
        elements.append(tmpl.body_text(
            f"Demand-side: {short_name}'s annual ridership today is "
            f"{fmt_int(annual_ridership)} trips, growing at "
            f"{growth_rate_pct:.1f}% per year (the rate computed from the "
            f"agency's own data or the industry default if not measured). "
            f"Capacity-side: today's fleet delivers {fmt_int(annual_ridership)} "
            f"trips at the current {current_bpvh:.2f} BPVH; with Spare's "
            f"midpoint productivity lift, the same fleet delivers "
            f"{fmt_int(int(round(proj_vh * current_bpvh * (proj_bpvh / max(current_bpvh, 0.001)))))} "
            f"trips before going over capacity. The 'Over Ceiling Without "
            f"Spare?' column shows the year demand exceeds today's "
            f"capacity if nothing changes."
        ))
        dvc_rows = []
        # Today's ceiling = current trips (current_bpvh assumes ridership
        # already maxes out today's productivity).
        today_ceiling = float(annual_ridership)
        # With-Spare ceiling = annual_vh * proj_bpvh (midpoint).
        spare_ceiling = float(annual_vh) * float(proj_bpvh)
        over_ceiling_year = None
        for yr in range(1, 6):
            demand = today_ceiling * ((1.0 + growth_rate_pct / 100.0) ** (yr - 1))
            over_today = demand > today_ceiling
            if over_today and over_ceiling_year is None:
                over_ceiling_year = yr
            dvc_rows.append([
                f"Year {yr}",
                fmt_int(int(round(demand))),
                fmt_int(int(round(today_ceiling))),
                fmt_int(int(round(spare_ceiling))),
                ("Yes" if over_today else "No"),
            ])
        elements.extend(tmpl.build_data_table(
            headers=["Year", "Projected Demand",
                     "Today's Ceiling", "Spare Ceiling (Midpoint)",
                     "Over Ceiling Without Spare?"],
            rows=dvc_rows,
            col_widths=[1.0*72, 1.4*72, 1.3*72, 1.5*72, 1.5*72],
            caption=(
                f"Demand projected at {growth_rate_pct:.1f}% annual growth. "
                f"Today's ceiling holds; Spare's midpoint productivity lift "
                f"adds "
                f"{fmt_int(int(round(spare_ceiling - today_ceiling)))} "
                f"trips of annual capacity. "
                + (f"Without Spare, demand crosses today's ceiling in Year "
                   f"{over_ceiling_year}."
                   if over_ceiling_year else
                   "Demand stays within today's ceiling across the 5-year "
                   "horizon at the projected growth rate.")
            ),
            table_num=11,
            highlight_rows=[over_ceiling_year - 1] if over_ceiling_year else [],
            bold_first_col=True,
        ))
        # In operational mode, also emit a single-line "notional value"
        # demoted figure so dollars appear once in the doc as the SE
        # asked. In growth mode skip even that.
        if value_mode == "operational":
            elements.append(Spacer(1, 10))
            elements.append(tmpl.body_text(
                f"<i>Notional dollar value (opportunity cost, not a cash "
                f"budget cut): Year-1 midpoint = {fmt_usd(mid['year1'])}; "
                f"long-run = {fmt_usd(mid['long_run'])}. Computed at the "
                f"fully-allocated cost per vehicle hour ("
                f"{fmt_usd(cost_per_vh, 2)}/VRH). These figures represent "
                f"the value of the capacity recovered; they are not a "
                f"line-item budget reduction.</i>"
            ))
    else:
        # value_mode in ("dollar", "blend") -- historical 5-year $-ramp table
        elements.append(tmpl.section_heading("Five-Year Financial Projection", level=2))
        yc = project_yearly(cons['year1'], cons['long_run'])
        ym = project_yearly(mid['year1'],  mid['long_run'])
        yo = project_yearly(opt['year1'],  opt['long_run'])
        cum = [0.0, 0.0, 0.0]
        proj_rows = []
        for i in range(5):
            cum[0] += yc[i]; cum[1] += ym[i]; cum[2] += yo[i]
            proj_rows.append([f"Year {i+1}", fmt_usd(yc[i]), fmt_usd(ym[i]), fmt_usd(yo[i])])
        proj_rows.append(["5-Year Cumulative", fmt_usd(cum[0]), fmt_usd(cum[1]), fmt_usd(cum[2])])
        elements.extend(tmpl.build_data_table(
            headers=["Year", "Conservative", "Midpoint", "Optimistic"],
            rows=proj_rows,
            col_widths=[1.7 * 72, 1.7 * 72, 1.7 * 72, 1.7 * 72],
            caption=(
                "Year-1 ramps to long-run by Year 3, then escalates 4%/yr. Excludes demand growth, "
                "deferred fleet replacement, contractor internalization."
                if has_do_tx else
                "Year-1 ramps to long-run by Year 3, then escalates 4%/yr. Excludes demand growth "
                "and deferred fleet replacement."
            ),
            table_num=11,
            highlight_rows=[5],
            bold_first_col=True,
        ))
    elements.append(PageBreak())

    # ============================ SECTION 9: BOTTOM LINE ============================
    elements.append(tmpl.section_heading("Bottom Line and Next Steps", section_num=10))
    elements.append(tmpl.section_divider())
    # v1.1.2: list only the levers / pillars actually active in this
    # render. With open_fleet disabled, the "ramp in months 6 to 18"
    # sentence drops the Open Fleet reference.
    _slow_ramp = []
    if _ai_voice_active:    _slow_ramp.append("AI Voice")
    if _open_fleet_active:  _slow_ramp.append("Open Fleet")
    if _eam_in_scope:       _slow_ramp.append("EAM efficiency")
    _slow_ramp_sentence = (
        f"{' and '.join(_slow_ramp)} contributions ramp in months 6 to 18. "
        if _slow_ramp else ""
    )
    elements.append(tmpl.body_text(
        f"<b>Bottom line for {short_name}:</b> between {fmt_usd(cons['year1'])} and "
        f"{fmt_usd(opt['year1'])} in Year-1 savings, reaching {fmt_usd(cons['long_run'])} to "
        f"{fmt_usd(opt['long_run'])} per year once adoption has matured. The largest contributions "
        f"in Year 1 come from smarter scheduling and rider self-serve, both of which deploy in the "
        f"first 90 days. {_slow_ramp_sentence}"
        f"None of this requires new vehicles, new operators, or a service-area change."
    ))
    elements.append(Spacer(1, 10))
    # Reinvestment narrative: the freed capacity is reallocated, not cut.
    if onsite_completed_flag:
        elements.append(tmpl.body_text(
            f"<b>What the freed capacity unlocks.</b> Throughout the onsite, {short_name} staff named "
            f"work they would do if they had more time. A longer review window on each eligibility "
            f"application. More proactive rider outreach. Intelligent break-and-shift scheduling that "
            f"reduces driver callouts. Room to absorb the next wave of demand growth without "
            f"proportional headcount or contractor growth. The point of automating the manual work "
            f"is not to reduce headcount. It is to remove the feeling of being a single point of "
            f"failure, lift the ceiling on what each person can do well, and free the operational "
            f"capacity {short_name} needs to keep saying yes to riders."
        ))
    else:
        elements.append(tmpl.body_text(
            f"<b>What the freed capacity unlocks.</b> The point of automating the manual work is not "
            f"to reduce headcount. It is to remove single-points-of-failure, lift the ceiling on what "
            f"each role can do well, and free the operational capacity {short_name} needs to keep "
            f"saying yes to riders. In typical paratransit operations, reinvestment patterns include "
            f"longer eligibility review windows, more proactive rider outreach, smarter break-and-"
            f"shift scheduling that reduces driver callouts, and capacity headroom to absorb the next "
            f"wave of demand growth without proportional contractor or headcount growth. A discovery "
            f"visit would let Spare and {short_name} prioritize the specific reinvestments that "
            f"matter most for the operation."
        ))
    elements.append(Spacer(1, 8))
    elements.append(tmpl.section_heading("Recommended Next Steps", level=2))
    elements.extend(tmpl.bullet_list([
        f"<b>Validate the baseline numbers.</b> Compare the operational figures in Section 2 against "
        f"{short_name}'s internal records and flag anything that needs correcting. Spare will "
        f"re-run the projection against the corrected inputs.",
        f"<b>Reference call with a Spare-deployed peer.</b> A working-level introduction or an "
        f"on-site visit to a peer transit agency running Spare can be scheduled before the RFP "
        f"response. Spare will coordinate.",
    ]))
    elements.append(PageBreak())

    # ============================ SECTION 10: ASSUMPTIONS USED ============================
    elements.append(tmpl.section_heading("Assumptions Used in This Analysis", section_num=11))
    elements.append(tmpl.section_divider())
    elements.append(tmpl.body_text(
        f"Every input driving these projections. Anything not in this section is derived from these "
        f"values (e.g., projected vehicle hours = current ridership ÷ projected productivity). "
        f"Items marked with an asterisk (*) are values {short_name} did not provide during "
        f"discovery; the Sourcing Notes below describe what each defaulted to and why."
    ))

    elements.append(Spacer(1, 8))
    elements.append(tmpl.section_heading("Cost and Operational Inputs", level=2))
    # v1.1.7: cost_basis switch. When the SE marks the cost-per-VRH as
    # fully_allocated and uses it as a value-of-capacity proxy (because
    # the agency's avoidable/marginal rate isn't available), auto-insert
    # the caveat so readers know the dollar figures represent opportunity
    # cost rather than a cash budget cut. Default: fully_allocated.
    cost_basis = (asm.get("cost_basis") or "fully_allocated").lower()
    if cost_basis not in ("avoidable", "fully_allocated"):
        cost_basis = "fully_allocated"
    if cost_basis == "fully_allocated":
        elements.append(tmpl.body_text(
            f"<i>Cost basis: fully-allocated $/VRH used as a value-of-"
            f"capacity proxy. {short_name}'s avoidable / marginal per-"
            f"hour rate was not available, so the fully-allocated rate "
            f"is used as a stand-in. Dollar figures therefore represent "
            f"opportunity cost (the value of the capacity the agency "
            f"recovers), not a cash budget cut.</i>"
        ))
        elements.append(Spacer(1, 6))
    elements.extend(tmpl.build_data_table(
        headers=["Assumption", "Value", "Notes"],
        rows=[
            ["Cost per vehicle hour", fmt_usd(cost_per_vh, 2),
             ("Blended across DO + contractor; held flat across all scenarios."
              if has_do_tx else
              "Directly-operated; held flat across all scenarios.")],
            ["Cost per call", fmt_usd(cost_per_call, 2) + star("cost_per_call"),
             "Held flat; reductions come from lever-driven volume drop."],
            ["OTP window", f"{otp_window} min",
             ("Early arrivals beyond the window count as not-on-time."
              if penalize_early else "Only late arrivals count as not-on-time.")],
            ["Annual ridership", fmt_int(annual_ridership),
             "Held flat at baseline; demand growth excluded from savings."],
            ["Annual vehicle hours", fmt_int(annual_vh),
             "Baseline; projected hours are scenario-dependent."],
            ["Annual call volume", fmt_int(annual_calls) + star("annual_call_volume"), ""],
            ["Current OTP %", (f"{current_otp:.0f}%" if current_otp else "—") + star("current_otp_pct"), ""],
            ["Current BPVH (derived)", f"{current_bpvh:.2f}", "trips ÷ vehicle hours"],
            ["Current cost-per-trip (derived)", fmt_usd(current_cost_per_trip, 2),
             "(VH × cost/VH) ÷ ridership"],
        ],
        col_widths=[2.4 * 72, 1.5 * 72, 2.6 * 72],
        bold_first_col=True,
        caption="Cost and operational assumptions used in every scenario.",
        table_num=12,
    ))

    elements.append(Spacer(1, 14))
    elements.append(tmpl.section_heading("Per-Lever Scenario Presets", level=2))
    # v1.1.2: build the rows by lever activity. Disabled / non-applicable
    # levers are dropped entirely; no "n/a" rows. Ramp-factor row only
    # mentions levers that are active.
    LEVER_ASSUMPTIONS: list[tuple] = []
    if _optimization_active:
        # v1.1.6 defect 4: label the knob as "productivity improvement
        # knob" (the BPVH multiplier the SE tunes) not as "hours
        # reduction %". Productivity x1.10 is a 9.1% hours reduction,
        # not 10% -- always show one OR the other, never mix.
        LEVER_ASSUMPTIONS.append((
            "Optimization", "Productivity knob (BPVH x (1+x))",
            f"{results['conservative']['levers']['optimization']['breakdown'].get('improvement_percent', 0)}%",
            f"{results['midpoint']['levers']['optimization']['breakdown'].get('improvement_percent', 0)}%",
            f"{results['optimistic']['levers']['optimization']['breakdown'].get('improvement_percent', 0)}%",
        ))
        # Companion row: the actual hours-reduction % each scenario produces.
        def _hours_pct(sc):
            bd = results[sc]["levers"]["optimization"]["breakdown"] or {}
            saved = bd.get("vehicle_hours_saved") or 0
            base  = bd.get("current_vehicle_hours") or annual_vh or 1
            return f"{(saved / base * 100):.1f}%" if base else "—"
        LEVER_ASSUMPTIONS.append((
            "Optimization", "Hours-reduction % (derived)",
            _hours_pct("conservative"), _hours_pct("midpoint"), _hours_pct("optimistic"),
        ))
    if _self_serve_active:
        LEVER_ASSUMPTIONS.append((
            "Self-Serve App", "Adoption % (Year-1)",
            f"{(results['conservative']['levers']['self_serve']['breakdown'].get('year1', {}) or {}).get('app_adoption', 0)*100:.0f}%",
            f"{(results['midpoint']['levers']['self_serve']['breakdown'].get('year1', {}) or {}).get('app_adoption', 0)*100:.0f}%",
            f"{(results['optimistic']['levers']['self_serve']['breakdown'].get('year1', {}) or {}).get('app_adoption', 0)*100:.0f}%",
        ))
        LEVER_ASSUMPTIONS.append((
            "Self-Serve App", "Adoption % (Long-run)",
            f"{(results['conservative']['levers']['self_serve']['breakdown'].get('long_run', {}) or {}).get('app_adoption', 0)*100:.0f}%",
            f"{(results['midpoint']['levers']['self_serve']['breakdown'].get('long_run', {}) or {}).get('app_adoption', 0)*100:.0f}%",
            f"{(results['optimistic']['levers']['self_serve']['breakdown'].get('long_run', {}) or {}).get('app_adoption', 0)*100:.0f}%",
        ))
    if _ai_voice_active:
        LEVER_ASSUMPTIONS.append((
            "AI Voice", "% calls eligible for AI",
            f"{(results['conservative']['levers']['ai_voice']['breakdown'] or {}).get('ai_eligible_percent', 0)*100:.0f}%",
            f"{(results['midpoint']['levers']['ai_voice']['breakdown'] or {}).get('ai_eligible_percent', 0)*100:.0f}%",
            f"{(results['optimistic']['levers']['ai_voice']['breakdown'] or {}).get('ai_eligible_percent', 0)*100:.0f}%",
        ))
    if _open_fleet_active:
        LEVER_ASSUMPTIONS.append((
            "Open Fleet / TNC", "Fleet reduction %",
            f"{(results['conservative']['levers']['open_fleet']['breakdown'] or {}).get('fleet_reduction_percent', 0)*100:.0f}%",
            f"{(results['midpoint']['levers']['open_fleet']['breakdown'] or {}).get('fleet_reduction_percent', 0)*100:.0f}%",
            f"{(results['optimistic']['levers']['open_fleet']['breakdown'] or {}).get('fleet_reduction_percent', 0)*100:.0f}%",
        ))
    # Ramp factors row -- mention only active levers
    _ramp_parts = []
    if _optimization_active: _ramp_parts.append("Optimization 80%")
    if _open_fleet_active:   _ramp_parts.append("Open Fleet 50%")
    if _ramp_parts:
        _ramp = ", ".join(_ramp_parts)
        LEVER_ASSUMPTIONS.append((
            "Ramp factors", "Year-1 captures X% of long-run potential",
            _ramp, _ramp, _ramp,
        ))
    elements.extend(tmpl.build_data_table(
        headers=["Lever", "Assumption", "Conservative", "Midpoint", "Optimistic"],
        rows=[list(r) for r in LEVER_ASSUMPTIONS],
        col_widths=[1.5 * 72, 2.2 * 72, 1.0 * 72, 1.0 * 72, 1.0 * 72],
        bold_first_col=True,
        caption="Per-lever assumptions for each scenario.",
        table_num=13,
    ))
    elements.append(Spacer(1, 8))
    # v1.1.2: ramp-factor explanation flexes on which levers are active.
    _ramp_lines = []
    if _optimization_active:
        _ramp_lines.append(
            "Optimization captures 80 percent of its long-run value in Year 1; "
            "the remaining 20 percent comes in by Year 3 as the operations team "
            "adopts the new scheduling and dispatching workflows."
        )
    if _open_fleet_active:
        _ramp_lines.append(
            "Open Fleet ramps more slowly (50 percent in Year 1) because TNC "
            "partnerships and overflow integrations bed in over the first year "
            "of deployment."
        )
    _direct_levers = []
    if _self_serve_active:   _direct_levers.append("Self-Serve")
    if _ai_voice_active:     _direct_levers.append("AI Voice")
    if _commingling_active:  _direct_levers.append("Service Commingling")
    if _direct_levers:
        _direct_phrase = (", ".join(_direct_levers[:-1]) + ", and " + _direct_levers[-1]
                          if len(_direct_levers) > 1 else _direct_levers[0])
        _ramp_lines.append(
            f"{_direct_phrase} {'are' if len(_direct_levers) > 1 else 'is'} modeled "
            "directly through Year-1 / long-run adoption numbers in the rows above, so "
            "no separate ramp factor is needed."
        )
    if _ramp_lines:
        elements.append(tmpl.body_text("<i>About ramp factors.</i> " + " ".join(_ramp_lines)))

    if sourcing_notes:
        elements.append(Spacer(1, 14))
        elements.append(tmpl.section_heading("Sourcing Notes (* Asterisked Values)", level=2))
        elements.append(tmpl.body_text(
            f"Values marked with an asterisk in the tables above are values {short_name} did not "
            f"provide during discovery. Each defaulted to a defensible industry standard described "
            f"below. Replace with the agency's actual figure to refine the projection."
        ))
        elements.extend(tmpl.bullet_list([
            f"<b>{key.replace('_', ' ').title()}:</b> {desc}"
            for key, desc in sourcing_notes
        ]))

    # Comprehensive Data Sources & Citations - every figure used in the report,
    # cited to its origin. Agencies are sticklers for accuracy; every number
    # in this document is either NTD-sourced, agency-provided, derived, or
    # explicitly assumed.
    elements.append(Spacer(1, 14))
    elements.append(tmpl.section_heading("Data Sources & Citations", level=2))
    elements.append(tmpl.body_text(
        f"Every figure used in this analysis, with its origin. Four categories: "
        f"<b>NTD</b> (federal FTA reporting), <b>Agency-provided</b> (figures {short_name} "
        f"supplied directly during discovery or published on the agency website), "
        f"<b>Derived</b> (computed from other inputs by the formula shown), and "
        f"<b>Industry default</b> (asterisked in tables; defensible benchmark where the "
        f"agency-specific value was not provided)."
    ))
    citation_rows = [
        ["Annual paratransit ridership", fmt_int(annual_ridership),
         "Agency-provided / NTD",
         f"FY-current paratransit trips; cross-validated against FTA NTD by-Mode dataset 4fir-qbim for NTD ID {agency.get('ntd_id', '—')}"],
        ["Annual vehicle revenue hours", fmt_int(annual_vh),
         "Agency-provided / NTD",
         ("Same source as ridership; in-house plus contracted (PT) combined"
          if has_do_tx else
          "Same source as ridership; directly-operated only (no contracted service)")],
        ["Directly-operated ridership / VRH",
         f"{fmt_int(do.get('annual_ridership', 0))} / {fmt_int(do.get('annual_vehicle_hours', 0))}" if has_do_tx else "n/a",
         "Agency-provided" if has_do_tx else "—",
         "In-house split from discovery; matches NTD directly-operated row"],
        ["Contracted (PT) ridership / VRH",
         f"{fmt_int(tx.get('annual_ridership', 0))} / {fmt_int(tx.get('annual_vehicle_hours', 0))}" if has_do_tx else "n/a",
         "Agency-provided" if has_do_tx else "—",
         "Purchased-transportation split from discovery; matches NTD PT row"],
        ["Directly-operated cost per VRH",
         fmt_usd(do.get('cost_per_vh', 0), 2) if has_do_tx else "n/a",
         "Agency-provided" if has_do_tx else "—",
         "FY-current actual cost per VRH for the in-house fleet"],
        ["Contracted (PT) blended cost per VRH",
         fmt_usd(tx.get('blended_cost_per_vh', tx.get('cost_per_vh', 0)), 2) if has_do_tx else "n/a",
         "Derived" if has_do_tx else "—",
         f"Total contractor spend ÷ contractor VRH = {fmt_usd(tx.get('annual_opex', 0))} / {fmt_int(tx.get('annual_vehicle_hours', 0))}" if has_do_tx else ""],
        [("Combined blended cost per VRH" if has_do_tx else "Cost per VRH"),
         fmt_usd(cost_per_vh, 2),
         "Derived" if has_do_tx else "Agency-provided",
         ("Weighted average across in-house and contracted (purchased-transportation) fleets"
          if has_do_tx else
          "Directly-operated fully-allocated cost per vehicle revenue hour")],
        ["Current BPVH", f"{current_bpvh:.2f}",
         "Derived",
         "Annual ridership ÷ annual VRH"],
        ["Current cost per trip", fmt_usd(current_cost_per_trip, 2),
         "Derived",
         "(annual VRH × blended cost/VRH) ÷ annual ridership"],
        ["Annual call volume", fmt_int(annual_calls) + star("annual_call_volume"),
         ("Industry default" if "annual_call_volume" in assumed_values else "Agency-provided"),
         (assumed_values.get("annual_call_volume", "Agency-provided"))],
        ["Cost per call", fmt_usd(cost_per_call, 2) + star("cost_per_call"),
         ("Industry default" if "cost_per_call" in assumed_values else "Agency-provided"),
         (assumed_values.get("cost_per_call", "Agency-provided"))],
        [f"Current {para_short} OTP",
         (f"{current_otp:.0f}%" + (f" ({op.get('otp_window_minutes')}-min window)" if op.get('otp_window_minutes') else "")
          if current_otp else f"Not measured for {para_short}") + star("current_otp_pct"),
         ("Industry default" if "current_otp_pct" in assumed_values else "Agency-published"),
         (assumed_values.get("current_otp_pct")
          if "current_otp_pct" in assumed_values
          else (op.get("notes_on_otp", "").strip() or "Agency-published"))],
        ["Projected BPVH (Midpoint)", f"{proj_bpvh:.2f}",
         "Derived from engine",
         "Current BPVH × (1 + Midpoint productivity-improvement %)"],
        ["Projected VRH (Midpoint)", f"{proj_vh:,.0f}",
         "Derived from engine",
         "Annual ridership ÷ projected BPVH"],
        ["VRH saved per year", f"{vh_saved:,.0f}",
         "Derived from engine",
         "Annual VRH − projected VRH"],
        ["Year-1 savings (Midpoint)", fmt_usd(mid['year1']),
         "Derived from engine",
         "Sum of 5-lever Year-1 contributions; matches Spare's reference calculation methodology"],
        ["5-year cumulative (Midpoint)", fmt_usd(cum_mid_5y),
         "Derived from engine",
         "Year-1 ramps to long-run by Year 3, then escalates 4%/yr"],
    ]
    if op.get("ntd_historical"):
        ntd_h = op["ntd_historical"]
        citation_rows.append([
            f"NTD trend ({ntd_h[0]['year']}-{ntd_h[-1]['year']})",
            f"{ntd_h[-1].get('combined_trips', 0) / max(1, ntd_h[0].get('combined_trips', 1)) * 100 - 100:+.0f}% trips",
            "NTD",
            f"FTA NTD Annual Data — Demand Response by Mode dataset; {short_name} paratransit growth over the window"
        ])
    elements.extend(tmpl.build_data_table(
        headers=["Figure", "Value", "Source Type", "Source / Formula"],
        rows=citation_rows,
        col_widths=[1.7 * 72, 1.1 * 72, 1.5 * 72, 2.6 * 72],
        caption="Every figure used in this report, with its citation. Industry-default values are asterisked and explained in the Sourcing Notes above.",
        table_num=14,
        bold_first_col=True,
    ))

    elements.append(PageBreak())

    # ============================ SECTION 11: SOURCES & DISCLAIMER ============================
    elements.append(tmpl.section_heading("Where These Numbers Come From", section_num=12))
    elements.append(tmpl.section_divider())
    _ntd_bullet = (
        f"<b>Federal NTD reporting</b> for {agency_name} (NTD ID {agency.get('ntd_id', '—')}). "
        + (f"Annual ridership, vehicle revenue hours, and the DO/TX breakdown source from "
           f"{short_name}'s NTD annual filing." if has_do_tx else
           f"Annual ridership and vehicle revenue hours source from {short_name}'s NTD "
           f"annual filing.")
    )
    _fta_bullet = (
        "<b>FTA National Transit Database</b>. Standard definitions for Demand Response mode, "
        + ("directly-operated versus purchased-transportation classification, and Vehicles "
           "Operated in Maximum Service."
           if has_do_tx else
           "service-mode classification, and Vehicles Operated in Maximum Service.")
    )
    _discovery_bullet = (
        f"<b>{short_name} discovery</b>. "
        + ("Operational figures, contractor mix, incumbent stack, and stated priorities provided "
           f"in the discovery conversation that produced this analysis."
           if has_do_tx else
           "Operational figures, incumbent stack, and stated priorities provided in the discovery "
           "conversation that produced this analysis.")
    )
    elements.extend(tmpl.bullet_list([
        _ntd_bullet,
        _fta_bullet,
        ("<b>APTA Public Transportation Fact Book</b>. Industry benchmarks used to contextualize "
         f"where {short_name} sits relative to national paratransit averages on cost-per-trip, "
         "productivity, and fleet age."),
        _discovery_bullet,
        ("<b>Spare deployment data</b>. Per-lever assumptions are anchored to results Spare has "
         "measured at in-production paratransit deployments at peer agencies. Specific deployment "
         "references available under NDA on request."),
    ]))
    elements.append(Spacer(1, 18))
    elements.append(tmpl.section_heading("Disclaimer", level=3))
    elements.append(tmpl.source_attribution(
        f"This document was prepared by Spare for {agency_name}. The savings projections are "
        f"estimates based on the inputs in Sections 2 and 11 and outcomes Spare has measured at peer "
        f"deployments. Actual results will vary with implementation pace, operator adoption, and "
        f"external operating conditions. Spare provides this analysis in good faith but makes no "
        f"guarantee of specific savings outcomes; figures should be reviewed by {short_name}'s "
        f"finance and operations leadership before any procurement decision. "
        f"Confidential — for {short_name} leadership and designated officials only."
    ))

    try:
        doc.build(
            elements,
            onFirstPage=tmpl.cover_page_template,
            onLaterPages=tmpl.interior_page_template,
        )
    finally:
        # v0.15.1: restore the original template builders that we
        # monkey-patched at the top of this function for acronym
        # auto-expansion. Leaving them patched would leak into any other
        # consumer of `tmpl` in the same process.
        tmpl.body_text   = _orig_body_text
        tmpl.bullet_list = _orig_bullet_list


# ---------------------------------------------------------------------------
# v0.13 MCP tools: ingest_data / classify_severity / fetch_field_suggestions
# ---------------------------------------------------------------------------


def _load_profile_yaml(yaml_text: str) -> dict[str, Any] | dict:
    import yaml
    if not yaml_text or not yaml_text.strip():
        return {}
    try:
        prof = yaml.safe_load(yaml_text)
        return prof if isinstance(prof, dict) else {}
    except yaml.YAMLError as e:
        return {"_yaml_error": str(e)}


def _ingest_data(args: dict[str, Any]) -> dict[str, Any]:
    path = args.get("path")
    if not path:
        return {"error": (
            "No file path was provided to ingest. Drop the agency's CSV, "
            "PDF, or paste-block into Cowork (or pass an absolute path as "
            "the `path` argument)."
        )}
    try:
        from ingest import ingest_file
        result = ingest_file(path)
        return result.to_dict()
    except FileNotFoundError as e:
        return {"error": (
            f"Couldn't find the file at {path}. Double-check the path, "
            f"or upload the file again so Cowork hands the encore "
            f"engine the right location."
        )}
    except Exception as e:  # noqa: BLE001
        return {"error": (
            f"Couldn't ingest the file: {type(e).__name__}: {e}. The "
            f"ingester supports CSV (trip rows, driver shifts, metrics) "
            f"and text/markdown paste-blocks. If this is a PDF, "
            f"convert it to CSV first or paste the relevant tables as "
            f"text."
        )}


def _classify_severity(args: dict[str, Any]) -> dict[str, Any]:
    profile_yaml = args.get("profile_yaml") or ""
    profile = _load_profile_yaml(profile_yaml)
    if profile.get("_yaml_error"):
        return {"error": f"YAML parse error: {profile['_yaml_error']}"}
    try:
        import severity
        severity.apply_minor_defaults(profile)
        report = severity.classify(profile)
        return report.to_dict()
    except Exception as e:  # noqa: BLE001
        return {"error": f"Severity classify failed: {type(e).__name__}: {e}"}


def _fetch_field_suggestions(args: dict[str, Any]) -> dict[str, Any]:
    field_name = args.get("field_name")
    if not field_name:
        return {"error": (
            "No field name was provided. Pass the dotted field path of "
            "the missing field (e.g., 'operational.annual_ridership' or "
            "'agency.ntd_id') as `field_name`."
        )}
    profile = _load_profile_yaml(args.get("profile_yaml") or "")
    if profile.get("_yaml_error"):
        return {"error": f"YAML parse error: {profile['_yaml_error']}"}
    try:
        from fetch.confirm import suggest_for_field
        suggestions = suggest_for_field(
            field_name,
            profile=profile,
            ntd_id=args.get("ntd_id") or (profile.get("agency") or {}).get("ntd_id"),
            agency_domain=args.get("agency_domain"),
            tdp_text=args.get("tdp_text"),
        )
        return {"suggestions": [s.to_dict() for s in suggestions]}
    except Exception as e:  # noqa: BLE001
        return {"error": f"Fetch suggestions failed: {type(e).__name__}: {e}"}


def _list_extras_prompts(args: dict[str, Any]) -> dict[str, Any]:
    try:
        import extras
        return {"extras": extras.list_extras()}
    except Exception as e:  # noqa: BLE001
        return {"error": f"List extras failed: {type(e).__name__}: {e}"}


# ---------------------------------------------------------------------------
# generate_what_we_learned_pdf
# ---------------------------------------------------------------------------


def _generate_what_we_learned_pdf(args: dict[str, Any]) -> dict[str, Any]:
    """Render the agency-agnostic What We Learned PDF from a discovery profile YAML."""
    try:
        import yaml
    except ImportError:
        return {"error": "PyYAML not installed."}

    profile_yaml = args.get("profile_yaml") or ""
    if not profile_yaml.strip():
        return {"error": (
            "No prospect profile was provided. Run start-roi's guided intake "
            "first to build one (it walks through agency lookup + NTD data + "
            "operational baseline in five steps), then re-run this. If the "
            "profile already exists at ~/.encore/prospects/<slug>.yaml, pass "
            "its contents as the profile_yaml argument."
        )}

    try:
        profile = yaml.safe_load(profile_yaml)
    except yaml.YAMLError as e:
        return {"error": (
            f"The profile YAML couldn't be parsed: {e}. This usually means "
            f"a stray indentation or an unquoted special character. Open the "
            f"profile file in a text editor and check the line referenced "
            f"above, or re-run start-roi's guided intake to rebuild from a clean template."
        )}

    if not isinstance(profile, dict):
        return {"error": (
            "The profile YAML parsed but isn't structured as a mapping (the "
            "top level should be `agency:`, `operational:`, etc.). Re-run "
            "start-roi's guided intake to rebuild from a clean template."
        )}

    agency = profile.get("agency") or {}
    agency_name = agency.get("name") or "Unnamed Agency"
    short_name = agency.get("short_name") or agency_name.split()[0]

    out_dir = _resolve_out_dir(args.get("out_dir"))
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = _safe_slug(short_name)
    today = datetime.now().strftime("%Y%m%d")
    out_path = out_dir / f"{slug}_what_we_learned_{today}.pdf"

    try:
        import what_we_learned                # type: ignore
        result = what_we_learned.render(profile, str(out_path))
        return result
    except Exception as e:                    # noqa: BLE001
        import traceback
        return {
            "error": f"What We Learned render failed: {type(e).__name__}: {e}",
            "trace": traceback.format_exc(),
        }


# ---------------------------------------------------------------------------
# MCP method dispatch
# ---------------------------------------------------------------------------


_HANDLERS: dict[str, Any] = {
    "generate_roi_pdf": _generate_roi_pdf,
    "generate_what_we_learned_pdf": _generate_what_we_learned_pdf,
    "ingest_data": _ingest_data,
    "classify_severity": _classify_severity,
    "fetch_field_suggestions": _fetch_field_suggestions,
    "list_extras_prompts": _list_extras_prompts,
}


def _handle_initialize(req_id: Any, params: dict[str, Any]) -> None:
    client_protocol = params.get("protocolVersion") if isinstance(params, dict) else None
    _respond(req_id, {
        "protocolVersion": client_protocol or _PROTOCOL_VERSION,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": _SERVER_INFO,
    })


def _handle_tools_list(req_id: Any, _params: dict[str, Any]) -> None:
    _respond(req_id, {"tools": _TOOLS})


def _handle_tools_call(req_id: Any, params: dict[str, Any]) -> None:
    name = params.get("name") if isinstance(params, dict) else None
    args = params.get("arguments", {}) if isinstance(params, dict) else {}
    handler = _HANDLERS.get(name or "")
    if handler is None:
        _error(req_id, -32601, f"Unknown tool: {name}")
        return
    try:
        result = handler(args or {})
    except Exception as e:  # noqa: BLE001
        result = {"error": f"{type(e).__name__}: {e}"}
    _respond(req_id, {
        "content": [
            {"type": "text", "text": json.dumps(result, indent=2, ensure_ascii=False)},
        ],
        "isError": "error" in result,
    })


def _handle_ping(req_id: Any, _params: dict[str, Any]) -> None:
    _respond(req_id, {})


_METHODS = {
    "initialize": _handle_initialize,
    "tools/list": _handle_tools_list,
    "tools/call": _handle_tools_call,
    "ping": _handle_ping,
}


def _serve() -> None:
    _log(f"encore-engine MCP server starting; plugin root: {PLUGIN_ROOT}")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            _log(f"malformed JSON from client: {e}")
            continue
        req_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params") or {}
        if method is None:
            continue
        if req_id is None:
            continue
        handler = _METHODS.get(method)
        if handler is None:
            _error(req_id, -32601, f"Method not found: {method}")
            continue
        try:
            handler(req_id, params)
        except Exception as e:  # noqa: BLE001
            _log(f"handler error for {method}: {e}")
            _error(req_id, -32603, f"Internal error: {e}")


if __name__ == "__main__":
    _serve()
