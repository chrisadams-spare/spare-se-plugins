"""Health-check rules for audit-simulation.

Each check is a small function that takes the simulation object plus org and
generated-output context, and returns a list of Findings.

A Finding is just a dict with severity ("critical" | "warning" | "info"),
a message, and optionally a suggested fix. The audit-simulation skill collects
findings from all checks and groups them in the report.

Note: not every check described in the audit-simulation SKILL.md is automated
here yet — see ALL_CHECKS for what actually runs. The SKILL.md lists which
checks remain manual.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


SEVERITY_CRITICAL = "critical"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"


@dataclass
class Finding:
    severity: str
    check_name: str
    message: str
    suggested_fix: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


# -- Simulation-level checks --------------------------------------------------


def check_status_sanity(sim: Dict[str, Any], **_) -> List[Finding]:
    findings: List[Finding] = []
    import time
    now = int(time.time())
    if sim["status"] == "enabled" and sim.get("enabledUntil", 0) <= now:
        findings.append(Finding(
            severity=SEVERITY_WARNING,
            check_name="status_sanity",
            message="Sim status is 'enabled' but enabledUntil is in the past. The API will auto-disable shortly.",
            suggested_fix="Extend enabledUntil via edit-simulation, or accept the auto-disable.",
        ))
    if sim["simulationType"] == "demo" and sim["status"] == "disabled":
        findings.append(Finding(
            severity=SEVERITY_INFO,
            check_name="status_sanity",
            message="Demo sim is currently disabled. Vehicles will not appear on the live map until enabled.",
        ))
    return findings


def check_live_messages_for_demo(sim: Dict[str, Any], **_) -> List[Finding]:
    if sim["simulationType"] != "demo":
        return []
    findings: List[Finding] = []
    for i, fleet_sim in enumerate(sim.get("fleetSimulations", [])):
        if not fleet_sim.get("simulateLiveMessages", False):
            findings.append(Finding(
                severity=SEVERITY_CRITICAL,
                check_name="live_messages_for_demo",
                message=f"fleetSimulations[{i}] has simulateLiveMessages=false on a demo-type sim. Vehicles won't render on the map.",
                suggested_fix="Edit the fleet simulation to set simulateLiveMessages: true.",
                metadata={"fleet_simulation_index": i},
            ))
    return findings


def check_distribution_sums(sim: Dict[str, Any], **_) -> List[Finding]:
    findings: List[Finding] = []

    def _check_distribution(dist: List[float], where: str, target: float = 100.0) -> None:
        if not dist:
            return  # caught by validate, not by audit
        s = sum(dist)
        if abs(s - target) > 0.5:
            findings.append(Finding(
                severity=SEVERITY_WARNING,
                check_name="distribution_sums",
                message=f"{where} distribution sums to {s:.2f} (expected ~{target:.0f}). Trip/duty counts will be off.",
                suggested_fix=f"Edit the distribution so it sums to {target:.0f}.",
            ))

    for i, svc in enumerate(sim.get("serviceSimulations", [])):
        if svc.get("mode") == "manual":
            _check_distribution(svc.get("requestsDistribution", []), f"serviceSimulations[{i}].requestsDistribution")
    for i, fleet in enumerate(sim.get("fleetSimulations", [])):
        if fleet.get("mode") == "manual":
            _check_distribution(fleet.get("dutiesDistribution", []), f"fleetSimulations[{i}].dutiesDistribution")

    return findings


def check_depot_in_zone(sim: Dict[str, Any], org: Dict[str, Any], **_) -> List[Finding]:
    """Verify each manual fleet sim's depot is inside at least one of the org's zones.

    Uses a simple bounding-box test as a fast first pass — full point-in-polygon
    via shapely if available. The bounding-box pass is good enough for catching
    'depot in a totally different city' mistakes.
    """
    findings: List[Finding] = []
    zones = org.get("zones", [])
    if not zones:
        return findings  # zone-absence is caught by check_service_has_zone

    for i, fleet in enumerate(sim.get("fleetSimulations", [])):
        if fleet.get("mode") != "manual":
            continue
        depot = fleet.get("dutiesDepotLocation", {})
        coords = depot.get("coordinates", [])
        if len(coords) != 2:
            continue
        lng, lat = coords
        if not _depot_in_any_zone(lng, lat, zones):
            findings.append(Finding(
                severity=SEVERITY_WARNING,
                check_name="depot_in_zone",
                message=f"fleetSimulations[{i}] depot ({lat:.4f}, {lng:.4f}) is outside every zone in the org. Routing will produce zero-length trips.",
                suggested_fix="Pick a depot inside one of the org's zones, or import zones that cover the depot.",
                metadata={"fleet_simulation_index": i, "depot_lat": lat, "depot_lng": lng},
            ))
    return findings


# -- Org-level checks ---------------------------------------------------------


def check_fleet_has_vehicles(sim: Dict[str, Any], org: Dict[str, Any], **_) -> List[Finding]:
    findings: List[Finding] = []
    vehicles_by_fleet: Dict[str, int] = {}
    for v in org.get("vehicles", []):
        fleet_id = v.get("fleetId")
        if fleet_id:
            vehicles_by_fleet[fleet_id] = vehicles_by_fleet.get(fleet_id, 0) + 1

    for i, fleet_sim in enumerate(sim.get("fleetSimulations", [])):
        fleet_id = fleet_sim.get("simulationFleetId")
        if vehicles_by_fleet.get(fleet_id, 0) == 0:
            findings.append(Finding(
                severity=SEVERITY_CRITICAL,
                check_name="fleet_has_vehicles",
                message=f"Fleet {fleet_id} has no active vehicles. Sim will produce 0 duties regardless of dutiesPerDay={fleet_sim.get('dutiesPerDay', 0)}.",
                suggested_fix="Add vehicles via showtime create-simulation's inline org-prep (org_client.create_vehicle), the spare-platform plugin's setup-demand-response skill, or the platform UI.",
                metadata={"fleet_id": fleet_id, "fleet_simulation_index": i},
            ))
    return findings


def check_service_has_zone(sim: Dict[str, Any], org: Dict[str, Any], **_) -> List[Finding]:
    findings: List[Finding] = []
    zones_by_service: Dict[str, int] = {}
    for s in org.get("services", []):
        sid = s.get("id")
        zone_count = len(s.get("zoneIds", []) or [])
        zones_by_service[sid] = zone_count

    for i, svc_sim in enumerate(sim.get("serviceSimulations", [])):
        service_id = svc_sim.get("simulationServiceId")
        if zones_by_service.get(service_id, 0) == 0:
            findings.append(Finding(
                severity=SEVERITY_CRITICAL,
                check_name="service_has_zone",
                message=f"Service {service_id} has no zones. All requests against this service will fail at booking.",
                suggested_fix="Add a zone via showtime create-simulation's inline org-prep (org_client.create_zone), the spare-platform plugin's setup-demand-response skill, or the platform UI.",
                metadata={"service_id": service_id, "service_simulation_index": i},
            ))
    return findings


def check_drivers_exist(sim: Dict[str, Any], org: Dict[str, Any], **_) -> List[Finding]:
    if len(org.get("drivers", [])) == 0:
        return [Finding(
            severity=SEVERITY_WARNING,
            check_name="drivers_exist",
            message="Org has zero drivers. Duties will be created but cannot be assigned.",
            suggested_fix="Seed drivers via the platform UI or wait — sim engine will auto-create demo drivers in some configurations.",
        )]
    return []


# -- Generated-output checks (only when sim is enabled) -----------------------


def check_requests_have_addresses(sim: Dict[str, Any], generated: Dict[str, Any], **_) -> List[Finding]:
    if sim.get("status") != "enabled":
        return []
    findings: List[Finding] = []
    bad = []
    for r in generated.get("requests", []):
        pickup = (r.get("requestedPickupLocation") or {}).get("coordinates")
        dropoff = (r.get("requestedDropoffLocation") or {}).get("coordinates")
        if not pickup or not dropoff or len(pickup) != 2 or len(dropoff) != 2:
            bad.append(r.get("id"))
    if bad:
        findings.append(Finding(
            severity=SEVERITY_WARNING,
            check_name="requests_have_addresses",
            message=f"{len(bad)} requests missing pickup or dropoff coordinates. Sample IDs: {bad[:3]}",
            suggested_fix="Reset requests via showtime reset-requests; if persistent, the underlying service config is missing favorite locations.",
            metadata={"bad_request_ids": bad[:20], "total_bad": len(bad)},
        ))
    return findings


def check_duty_vehicle_conflicts(sim: Dict[str, Any], generated: Dict[str, Any], **_) -> List[Finding]:
    if sim.get("status") != "enabled":
        return []

    duties = generated.get("duties", [])

    # Group duties by vehicle, then look for time-window overlaps within each vehicle's duties.
    by_vehicle: Dict[str, list] = {}
    for d in duties:
        vid = d.get("vehicleId")
        if vid:
            by_vehicle.setdefault(vid, []).append(d)

    conflicts = []
    for vid, vd in by_vehicle.items():
        if len(vd) < 2:
            continue
        sorted_duties = sorted(vd, key=lambda d: d.get("startTimestamp", 0))
        for a, b in zip(sorted_duties, sorted_duties[1:]):
            if a.get("endTimestamp", 0) > b.get("startTimestamp", 0):
                conflicts.append({"vehicleId": vid, "duty_a": a.get("id"), "duty_b": b.get("id")})

    if conflicts:
        return [Finding(
            severity=SEVERITY_CRITICAL,
            check_name="duty_vehicle_conflicts",
            message=f"{len(conflicts)} vehicle conflict(s) — same vehicle assigned to overlapping duties.",
            suggested_fix="Reset duties via showtime reset-duties; if it recurs, check the fleet's vehicle counts vs. dutiesPerDay.",
            metadata={"conflicts": conflicts[:10], "total_conflicts": len(conflicts)},
        )]
    return []


def check_duties_have_vehicles(sim: Dict[str, Any], generated: Dict[str, Any], **_) -> List[Finding]:
    if sim.get("status") != "enabled":
        return []
    duties = generated.get("duties", [])
    unassigned = [d for d in duties if not d.get("vehicleId")]
    if unassigned:
        return [Finding(
            severity=SEVERITY_WARNING,
            check_name="duties_have_vehicles",
            message=f"{len(unassigned)} duties scheduled without a vehicle. They won't move on the live map.",
            suggested_fix="Confirm the underlying fleet has enough vehicles for dutiesPerDay; reset duties if you've added vehicles since.",
            metadata={"sample_duty_ids": [d.get("id") for d in unassigned[:5]]},
        )]
    return []


# -- Orchestrator -------------------------------------------------------------


ALL_CHECKS: List[Callable[..., List[Finding]]] = [
    check_status_sanity,
    check_live_messages_for_demo,
    check_distribution_sums,
    check_depot_in_zone,
    check_fleet_has_vehicles,
    check_service_has_zone,
    check_drivers_exist,
    check_requests_have_addresses,
    check_duty_vehicle_conflicts,
    check_duties_have_vehicles,
]


def run_all_checks(
    sim: Dict[str, Any],
    org: Optional[Dict[str, Any]] = None,
    generated: Optional[Dict[str, Any]] = None,
) -> List[Finding]:
    org = org or {}
    generated = generated or {}
    findings: List[Finding] = []
    for check in ALL_CHECKS:
        try:
            findings.extend(check(sim=sim, org=org, generated=generated))
        except Exception as e:  # noqa: BLE001 - one bad check shouldn't kill the audit
            findings.append(Finding(
                severity=SEVERITY_WARNING,
                check_name=check.__name__,
                message=f"check raised: {type(e).__name__}: {e}",
            ))
    return findings


def group_by_severity(findings: List[Finding]) -> Dict[str, List[Finding]]:
    out = {SEVERITY_CRITICAL: [], SEVERITY_WARNING: [], SEVERITY_INFO: []}
    for f in findings:
        out.setdefault(f.severity, []).append(f)
    return out


# -- Helpers ------------------------------------------------------------------


def _depot_in_any_zone(lng: float, lat: float, zones: List[Dict[str, Any]]) -> bool:
    """Bounding-box test (fast, conservative). Use shapely for precision if needed."""
    for z in zones:
        geo = z.get("geography") or z.get("polygon") or {}
        coords = geo.get("coordinates") or []
        # Polygon coords are [[[lng, lat], ...]]; MultiPolygon is one level deeper.
        flat = _flatten_to_pairs(coords)
        if not flat:
            continue
        lngs = [p[0] for p in flat]
        lats = [p[1] for p in flat]
        if min(lngs) <= lng <= max(lngs) and min(lats) <= lat <= max(lats):
            return True
    return False


def _flatten_to_pairs(coords: Any) -> List[List[float]]:
    """Walk arbitrary GeoJSON coordinates and return all leaf [lng, lat] pairs."""
    if not coords:
        return []
    if isinstance(coords, list) and len(coords) == 2 and all(isinstance(x, (int, float)) for x in coords):
        return [coords]
    out: List[List[float]] = []
    if isinstance(coords, list):
        for item in coords:
            out.extend(_flatten_to_pairs(item))
    return out
