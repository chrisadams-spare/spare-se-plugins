"""Field schema registry for encore v0.13+.

Single source of truth for every profile field the engine consumes:
- severity (critical / important / minor)
- where to find it (ingest paths, NTD field name, web-fetch patterns)
- fallback default (only for minor-severity fields)
- human label + appendix-ready description

Every other module reads from this registry:
- ingest/* uses `source_paths` to know which CSV columns map to which field
- fetch/* uses `source_paths` to know which NTD field or agency-site selector to try
- severity.py uses `severity` to classify a partially-populated profile
- The Customize Assumptions artifact renders badges keyed by severity
- The PDF report's Section 11 citation table pulls labels + appendix_text

Field paths use dotted notation matching the YAML profile structure, e.g.
`operational.annual_ridership` or `operational.do.cost_per_vh`. Helpers in
this module read/write into a nested dict using that notation.
"""
from __future__ import annotations

from dataclasses import dataclass, field as _field
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple


Severity = Literal["critical", "important", "minor"]


@dataclass
class SourcePath:
    """One way to obtain a field's value.

    The ingest + fetch layers try `source_paths` in declared order and stop
    at the first hit. Each kind names a different lookup mechanism:

    - csv_metric        scalar metric extracted from a metrics CSV/paste
    - csv_aggregate     aggregated from a request/shift CSV via a named aggregator
    - ntd               FTA NTD by NTD ID; `field` is the NTD column name
    - agency_summary    agency-website operational-summary URL pattern
    - tdp_pdf           regex pattern against an uploaded TDP/SRP PDF
    - industry_default  the documented default for minor-severity fields
    - derived           computed from other already-populated fields
    """
    kind: Literal[
        "csv_metric",
        "csv_aggregate",
        "ntd",
        "agency_summary",
        "tdp_pdf",
        "industry_default",
        "derived",
    ]
    # Free-form payload for each kind. Examples:
    #   csv_metric:      {"match": ["annual_ridership", "total_trips"]}
    #   csv_aggregate:   {"aggregator": "total_trips"}
    #   ntd:             {"field": "annual_passenger_trips", "mode": "DR"}
    #   agency_summary:  {"selectors": ["STAR Ridership", "Paratransit Ridership"]}
    #   tdp_pdf:         {"patterns": [r"STAR Ridership.*?([0-9,]+)"]}
    #   industry_default: {"value": 5.0, "note": "..."}
    #   derived:         {"compute": "annual_ridership_per_trip_book"}
    config: Dict[str, Any] = _field(default_factory=dict)


@dataclass
class FieldSpec:
    name: str                     # dotted path, e.g. "operational.annual_ridership"
    label: str                    # human label shown in artifact + appendix
    severity: Severity
    type: Literal["int", "float", "str", "bool", "list", "dict"] = "float"
    unit: str = ""                # e.g. "trips/yr", "USD/VH", "%", ""
    source_paths: List[SourcePath] = _field(default_factory=list)
    fallback_default: Optional[Any] = None     # only used for minor-severity
    fallback_source_note: str = ""             # appendix text when defaulted
    appendix_text: str = ""                    # short description for citations
    group: str = "operational"                 # used to organize artifact UI
    # v0.15.3+: actionable SE-facing prompt shown when the field is
    # missing and the renderer wants to tell the SE / AE / BDR exactly
    # what to ask the agency for. Use plain language, not internal
    # vocabulary. If omitted, the renderer falls back to a generic
    # "Ask the agency for <label>." sentence.
    prompt: str = ""


# ---------------------------------------------------------------------------
# The registry
# ---------------------------------------------------------------------------


REGISTRY: List[FieldSpec] = [
    # === AGENCY IDENTITY (critical to render the report at all) ===
    FieldSpec(
        name="agency.name",
        label="Agency name",
        severity="critical",
        type="str",
        appendix_text="Full legal name of the transit agency.",
        prompt=("Set agency.name in the profile to the agency's full legal "
                "name (e.g., 'Capital District Transportation Authority'). "
                "This appears on the cover and in every section header."),
        group="agency",
    ),
    FieldSpec(
        name="agency.ntd_id",
        label="NTD ID",
        severity="important",
        type="str",
        source_paths=[
            SourcePath("ntd", {"field": "ntd_id"}),
        ],
        appendix_text="Federal Transit Administration NTD identifier.",
        group="agency",
    ),
    FieldSpec(
        name="agency.short_name",
        label="Short name",
        severity="minor",
        type="str",
        fallback_default=None,
        fallback_source_note="Derived from agency.name when not provided.",
        group="agency",
    ),

    # === OPERATIONAL BASELINE (the core inputs the engine reads) ===
    FieldSpec(
        name="operational.annual_ridership",
        label="Annual paratransit ridership",
        severity="critical",
        type="int",
        unit="trips/yr",
        source_paths=[
            SourcePath("csv_metric", {"match": [
                "annual_ridership", "total_trips", "passenger_trips",
                "ridership", "unlinked_passenger_trips",
            ]}),
            SourcePath("csv_aggregate", {"aggregator": "total_completed_trips"}),
            SourcePath("ntd", {"field": "annual_passenger_trips", "mode": "DR"}),
            SourcePath("agency_summary", {"selectors": [
                "STAR Ridership", "Paratransit Ridership", "ADA Ridership",
            ]}),
            SourcePath("tdp_pdf", {"patterns": [
                r"(?:STAR|Paratransit) Ridership[^0-9]*([0-9,]{4,})",
            ]}),
        ],
        appendix_text="Annual unlinked passenger trips on the paratransit service.",
        prompt=("Ask the agency for their annual paratransit ridership "
                "(unlinked passenger trips for the most recent full fiscal "
                "year). For US agencies you can pull this from FTA NTD: try "
                "data.transportation.gov by NTD ID, field "
                "'annual_passenger_trips' on the demand-response mode. For "
                "Canadian or non-NTD agencies, ask the operations team for "
                "the annual ridership figure they report internally."),
    ),
    FieldSpec(
        name="operational.annual_vehicle_hours",
        label="Annual vehicle revenue hours",
        severity="critical",
        type="int",
        unit="VRH/yr",
        source_paths=[
            SourcePath("csv_metric", {"match": [
                "annual_vehicle_hours", "annual_vrh", "vehicle_revenue_hours", "vrh",
            ]}),
            SourcePath("csv_aggregate", {"aggregator": "total_vehicle_hours"}),
            SourcePath("ntd", {"field": "annual_vehicle_revenue_hours", "mode": "DR"}),
        ],
        appendix_text="Annual vehicle revenue hours (DO + TX combined) for paratransit.",
        prompt=("Ask the agency for their total annual vehicle revenue "
                "hours on the paratransit service for the most recent full "
                "fiscal year. Include both directly-operated and "
                "purchased-transportation hours combined. NTD field "
                "'annual_vehicle_revenue_hours' on the DR mode if the "
                "agency reports."),
    ),
    FieldSpec(
        name="operational.cost_per_vehicle_hour",
        label="Cost per vehicle hour (blended)",
        severity="important",
        type="float",
        unit="USD/VH",
        source_paths=[
            SourcePath("csv_metric", {"match": [
                "cost_per_vehicle_hour", "cost_per_vh", "blended_cost_per_vh",
            ]}),
            SourcePath("ntd", {"field": "operating_cost_per_vrh", "mode": "DR"}),
            SourcePath("derived", {"compute": "cost_per_vh_from_opex_and_vrh"}),
        ],
        appendix_text="Blended operating cost per vehicle revenue hour across DO and contracted fleets.",
    ),
    FieldSpec(
        name="operational.annual_call_volume",
        label="Annual paratransit call volume",
        severity="important",
        type="int",
        unit="calls/yr",
        source_paths=[
            SourcePath("csv_metric", {"match": ["annual_call_volume", "call_volume", "calls_per_year"]}),
            SourcePath("agency_summary", {"selectors": [
                "STAR Reservation", "Paratransit Reservation", "Total Calls Answered",
            ]}),
        ],
        appendix_text="Total calls answered annually for paratransit reservations, changes, and cancellations.",
    ),
    FieldSpec(
        name="operational.current_otp_pct",
        label="Current paratransit on-time performance",
        severity="important",
        type="float",
        unit="%",
        source_paths=[
            SourcePath("csv_metric", {"match": ["current_otp_pct", "otp_percent", "otp"]}),
            SourcePath("csv_aggregate", {"aggregator": "otp_from_pickup_events"}),
            SourcePath("agency_summary", {"selectors": ["STAR OTP", "Paratransit OTP"]}),
            SourcePath("tdp_pdf", {"patterns": [
                r"(?:STAR|Paratransit)[^.]*on[\-\s]*time[^.]*?([0-9]{2,3})\s*%",
            ]}),
        ],
        appendix_text="Current on-time performance for paratransit trips, within the agency's defined OTP window.",
    ),
    FieldSpec(
        name="operational.otp_window_minutes",
        label="OTP window (minutes)",
        severity="minor",
        type="int",
        unit="min",
        fallback_default=25,
        fallback_source_note="Industry default for ADA paratransit: 25-minute window. Most agencies use 15-30 min.",
        appendix_text="The pickup-time window within which a trip counts as on-time.",
    ),

    # === DO / TX SPLIT (important when paratransit has both modes) ===
    FieldSpec(
        name="operational.do.annual_ridership",
        label="DO ridership (directly-operated)",
        severity="important",
        type="int",
        unit="trips/yr",
        source_paths=[
            SourcePath("ntd", {"field": "annual_passenger_trips", "mode": "DR", "service": "DO"}),
        ],
        appendix_text="Directly-operated paratransit ridership.",
        group="do_tx",
    ),
    FieldSpec(
        name="operational.do.annual_vehicle_hours",
        label="DO vehicle revenue hours",
        severity="important",
        type="int",
        unit="VRH/yr",
        source_paths=[
            SourcePath("ntd", {"field": "annual_vehicle_revenue_hours", "mode": "DR", "service": "DO"}),
        ],
        appendix_text="Directly-operated paratransit vehicle revenue hours.",
        group="do_tx",
    ),
    FieldSpec(
        name="operational.do.cost_per_vh",
        label="DO cost per vehicle hour",
        severity="important",
        type="float",
        unit="USD/VH",
        source_paths=[
            SourcePath("ntd", {"field": "operating_cost_per_vrh", "mode": "DR", "service": "DO"}),
        ],
        appendix_text="Directly-operated cost per vehicle revenue hour.",
        group="do_tx",
    ),
    FieldSpec(
        name="operational.tx.annual_ridership",
        label="TX ridership (contracted)",
        severity="important",
        type="int",
        unit="trips/yr",
        source_paths=[
            SourcePath("ntd", {"field": "annual_passenger_trips", "mode": "DR", "service": "PT"}),
        ],
        appendix_text="Contracted (purchased transportation) paratransit ridership.",
        group="do_tx",
    ),
    FieldSpec(
        name="operational.tx.annual_vehicle_hours",
        label="TX vehicle revenue hours",
        severity="important",
        type="int",
        unit="VRH/yr",
        source_paths=[
            SourcePath("ntd", {"field": "annual_vehicle_revenue_hours", "mode": "DR", "service": "PT"}),
        ],
        appendix_text="Contracted paratransit vehicle revenue hours.",
        group="do_tx",
    ),
    FieldSpec(
        name="operational.tx.blended_cost_per_vh",
        label="TX blended cost per vehicle hour",
        severity="important",
        type="float",
        unit="USD/VH",
        source_paths=[
            SourcePath("derived", {"compute": "tx_blended_cost_per_vh"}),
        ],
        appendix_text="Blended contracted cost per vehicle hour, computed from total contractor spend divided by contracted VRH.",
        group="do_tx",
    ),

    # === MINOR (silent defaults) ===
    FieldSpec(
        name="assumptions.cost_per_call",
        label="Cost per call",
        severity="minor",
        type="float",
        unit="USD/call",
        fallback_default=5.0,
        fallback_source_note=(
            "Industry default of $5/call. Sensitivity is low (Self-Serve + AI Voice "
            "levers scale linearly with this value)."
        ),
        appendix_text="Loaded cost per call in the agency's reservation/dispatch center.",
        group="assumptions",
    ),
    FieldSpec(
        name="assumptions.penalize_early_arrivals",
        label="Penalize early arrivals",
        severity="minor",
        type="bool",
        fallback_default=True,
        fallback_source_note="Default true: most agencies treat early pickups as off-window.",
        group="assumptions",
    ),

    # === STRATEGIC CONTEXT (important for narrative; not blocking) ===
    FieldSpec(
        name="strategic.competitor",
        label="Incumbent platform",
        severity="important",
        type="str",
        source_paths=[
            SourcePath("agency_summary", {"selectors": ["paratransit software", "scheduling system"]}),
            SourcePath("tdp_pdf", {"patterns": [r"(Trapeze|RideCo|Via|Adept|HBSS|Spare)"]}),
        ],
        appendix_text="Name of the incumbent paratransit scheduling/dispatch platform.",
        group="strategic",
    ),

    # === MICROTRANSIT (when commingling lever applies) ===
    FieldSpec(
        name="operational.microtransit.annual_vehicle_hours",
        label="Microtransit annual vehicle hours",
        severity="minor",
        type="int",
        unit="VRH/yr",
        appendix_text="Annual VRH for the microtransit service (drives commingling lever sizing).",
        group="microtransit",
    ),
    FieldSpec(
        name="operational.microtransit.cost_per_vh",
        label="Microtransit cost per vehicle hour",
        severity="minor",
        type="float",
        unit="USD/VH",
        appendix_text="Cost per vehicle hour for the microtransit service.",
        group="microtransit",
    ),
    FieldSpec(
        name="operational.microtransit.platform_consolidation_savings",
        label="Platform consolidation (annual)",
        severity="minor",
        type="float",
        unit="USD/yr",
        fallback_default=75000,
        fallback_source_note=(
            "Engine default $75K/yr to retire a second-mode vendor stack. Set to 0 if the "
            "agency runs both modes on a single existing platform."
        ),
        group="microtransit",
    ),
    FieldSpec(
        name="operational.microtransit.efficiency_y1_pct",
        label="Microtransit Y1 efficiency gain",
        severity="minor",
        type="float",
        unit="%",
        fallback_default=0.05,
        fallback_source_note="Default 5% Year-1 cross-mode operational efficiency.",
        group="microtransit",
    ),
    FieldSpec(
        name="operational.microtransit.efficiency_long_run_pct",
        label="Microtransit long-run efficiency gain",
        severity="minor",
        type="float",
        unit="%",
        fallback_default=0.08,
        fallback_source_note="Default 8% long-run cross-mode operational efficiency.",
        group="microtransit",
    ),

    # === FIXED ROUTE (v1.1.0; only classified when in scope) ===
    # The severity layer scopes these: a profile with no operational.fixed_route
    # block treats them as N/A. When the block is present, annual_vrh +
    # cost_per_vrh are critical to render the FR pillar; the rest are
    # important / minor.
    FieldSpec(
        name="operational.fixed_route.annual_vrh",
        label="Fixed Route annual vehicle revenue hours",
        severity="critical",
        type="float",
        unit="VRH/yr",
        source_paths=[
            SourcePath("ntd", {"field": "annual_vehicle_revenue_hours", "mode": "MB"}),
            SourcePath("ntd", {"field": "annual_vehicle_revenue_hours", "mode": "FB"}),
        ],
        appendix_text="Annual vehicle revenue hours on the fixed-route service.",
        prompt=("Ask the agency for their annual fixed-route vehicle revenue "
                "hours for the most recent full fiscal year. Pull from NTD "
                "modes MB (motorbus) or FB (ferry) if the agency reports."),
        group="fixed_route",
    ),
    FieldSpec(
        name="operational.fixed_route.cost_per_vrh",
        label="Fixed Route cost per VRH",
        severity="critical",
        type="float",
        unit="USD/VRH",
        source_paths=[
            SourcePath("ntd", {"field": "operating_cost_per_vrh", "mode": "MB"}),
        ],
        appendix_text="Blended cost per vehicle revenue hour for fixed-route service.",
        prompt=("Ask the agency for their fully-loaded fixed-route cost per "
                "vehicle revenue hour (driver wages + benefits + fuel + "
                "maintenance allocation). Typical range is $110-$160 / VRH."),
        group="fixed_route",
    ),
    FieldSpec(
        name="operational.fixed_route.current_otp_pct",
        label="Fixed Route on-time performance",
        severity="important",
        type="float",
        unit="%",
        appendix_text="Published fixed-route OTP percentage.",
        prompt=("Ask the agency for their published fixed-route OTP "
                "percentage and the time window it's measured against "
                "(typical: -1 to 5 minutes)."),
        group="fixed_route",
    ),
    FieldSpec(
        name="operational.fixed_route.driver_count",
        label="Fixed Route driver count",
        severity="minor",
        type="int",
        unit="FTE",
        appendix_text="Headcount of fixed-route operators.",
        group="fixed_route",
    ),
    FieldSpec(
        name="operational.fixed_route.supervisor_count",
        label="Fixed Route supervisor count",
        severity="minor",
        type="int",
        unit="FTE",
        appendix_text="Headcount of dispatch and street supervisors.",
        group="fixed_route",
    ),

    # === CALL CENTER SCOPE (v1.1.0) ===
    FieldSpec(
        name="operational.call_center.scope",
        label="Call center scope",
        severity="important",
        type="str",
        appendix_text=("Is the agency's call center system-wide (handles "
                       "both FR and DR inbound) or DR-only? Drives whether "
                       "FR contributes to the AI Voice / self-serve pool."),
        prompt=("Ask the agency: does the call center field both fixed-"
                "route and paratransit inbound calls, or only paratransit? "
                "Set operational.call_center.scope to 'system_wide' or "
                "'dr_only'."),
        group="call_center",
    ),

    # === EAM (v1.1.0; only classified when in scope) ===
    FieldSpec(
        name="operational.eam.annual_maintenance_spend",
        label="Annual fleet maintenance spend",
        severity="critical",
        type="float",
        unit="USD/yr",
        source_paths=[
            SourcePath("ntd", {"field": "vehicle_maintenance_expense", "mode": "DR"}),
        ],
        appendix_text="Annual fleet maintenance spend (DR + FR combined when both in scope).",
        prompt=("Ask the agency for their total annual fleet maintenance "
                "spend (parts + labor + outsourced repairs). Anchor partially "
                "from NTD vehicle maintenance expense for DR; ask for FR "
                "maintenance separately when both modes are in scope."),
        group="eam",
    ),
    FieldSpec(
        name="operational.eam.fleet_size",
        label="Fleet size",
        severity="critical",
        type="int",
        unit="vehicles",
        appendix_text="Total fleet under maintenance (DR + FR combined).",
        prompt=("Ask the agency for their total fleet size under the "
                "maintenance program (DR + FR combined)."),
        group="eam",
    ),
    FieldSpec(
        name="operational.eam.incumbent_license_cost",
        label="Incumbent EAM license cost",
        severity="important",
        type="float",
        unit="USD/yr",
        appendix_text="Annual license cost for the incumbent EAM platform.",
        prompt=("Ask the agency for the annual license cost of their "
                "current EAM platform (RTA Fleet 360, Maximus, etc.). "
                "Folds into the platform-consolidation argument when Spare's "
                "EAM module replaces it."),
        group="eam",
    ),
]


# Index by dotted name for O(1) lookups
_BY_NAME: Dict[str, FieldSpec] = {f.name: f for f in REGISTRY}


def get(name: str) -> Optional[FieldSpec]:
    return _BY_NAME.get(name)


def all_fields() -> List[FieldSpec]:
    return list(REGISTRY)


def by_severity(severity: Severity) -> List[FieldSpec]:
    return [f for f in REGISTRY if f.severity == severity]


def by_group(group: str) -> List[FieldSpec]:
    return [f for f in REGISTRY if f.group == group]


# ---------------------------------------------------------------------------
# Profile-dict helpers (dotted-path read/write)
# ---------------------------------------------------------------------------


def read_path(profile: Dict[str, Any], dotted: str) -> Any:
    """Read profile['a']['b']['c'] given 'a.b.c'. Returns None if any
    intermediate is missing."""
    node: Any = profile
    for part in dotted.split("."):
        if not isinstance(node, dict):
            return None
        node = node.get(part)
        if node is None:
            return None
    return node


def write_path(profile: Dict[str, Any], dotted: str, value: Any) -> None:
    """Write into profile['a']['b']['c'] = value, creating intermediates."""
    parts = dotted.split(".")
    node = profile
    for part in parts[:-1]:
        existing = node.get(part)
        if not isinstance(existing, dict):
            existing = {}
            node[part] = existing
        node = existing
    node[parts[-1]] = value


def has_path(profile: Dict[str, Any], dotted: str) -> bool:
    """True if the dotted path resolves to a non-None value."""
    return read_path(profile, dotted) is not None
