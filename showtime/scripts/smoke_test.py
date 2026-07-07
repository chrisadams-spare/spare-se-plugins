"""Smoke test for the showtime plugin.

Verifies that:
  - All lib modules import without errors
  - The config schema builders produce valid simulation objects
  - The validator catches obvious mistakes
  - The audit_checks orchestrator runs without crashing
  - TokenProvider can be instantiated, and the default is non-interactive
  - SimcityClient can be instantiated against a stub provider

Does NOT make any real network calls. Run this whenever you change anything
in lib/ to catch regressions before they hit a live demo.

Usage:
    cd showtime/
    python3 scripts/smoke_test.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Add lib/ to path so we can import the modules
PLUGIN_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "lib"))

PASS = "  PASS"
FAIL = "  FAIL"
WARN = "  WARN"

failures = 0
warnings = 0


def check(name: str, fn) -> None:
    global failures, warnings
    try:
        result = fn()
        if result == "warn":
            warnings += 1
            print(f"{WARN}  {name}")
        else:
            print(f"{PASS}  {name}")
    except Exception as e:  # noqa: BLE001 - catch-all is what smoke tests want
        failures += 1
        print(f"{FAIL}  {name}")
        print(f"        {type(e).__name__}: {e}")


print("=" * 60)
print("Showtime plugin smoke test")
print("=" * 60)

# ---------------------------------------------------------------- imports
print("\nModule imports:")

check("import sim_config_schema", lambda: __import__("sim_config_schema"))
check("import audit_checks", lambda: __import__("audit_checks"))
check("import token_provider", lambda: __import__("token_provider"))
check("import auth_bridge", lambda: __import__("auth_bridge"))
check("import simcity_client", lambda: __import__("simcity_client"))
check("import org_client", lambda: __import__("org_client"))
check("import analytics_metrics", lambda: __import__("analytics_metrics"))
check("import research", lambda: __import__("research"))

import sim_config_schema  # noqa: E402
import audit_checks  # noqa: E402
import token_provider  # noqa: E402
import auth_bridge  # noqa: E402
import simcity_client  # noqa: E402

# ---------------------------------------------------------------- builders
print("\nSchema builders:")


def build_valid_sim():
    sim = sim_config_schema.build_simulation(
        organization_id="1e0da556-fc8f-426d-bc6b-8716347a750a",
        simulation_type="demo",
        service_simulations=[
            sim_config_schema.build_service_simulation_manual(
                simulation_service_id="4d73a6d1-129f-4ac8-b35b-47bed0c7c952",
                next_available_per_day=38,
                leave_at_per_day=90,
                arrive_by_per_day=23,
            )
        ],
        fleet_simulations=[
            sim_config_schema.build_fleet_simulation_manual(
                simulation_fleet_id="9b42ed3b-3731-49cb-819a-10b83d779c6a",
                duties_per_day=30,
                duty_duration_seconds=36000,
                depot_lat_lng=(48.787831, -122.4485498),
            )
        ],
    )
    sim_config_schema.validate_or_raise(sim)
    return sim


check("build_simulation + validate (manual mode)", build_valid_sim)


def build_copyday_sim():
    sim = sim_config_schema.build_simulation(
        organization_id="1c197203-b809-44fd-bd7e-940c5da4611e",
        simulation_type="loadTest",
        service_simulations=[
            sim_config_schema.build_service_simulation_copyday(
                simulation_service_id="992e26b2-d96f-4691-9a94-90f6b3a379a4",
                production_organization_id="7d7b4d94-0b05-4143-a03f-44a090c838ee",
                production_service_id="d5a59996-5016-4f10-ad75-e4f9926de64f",
                date_to_copy="2026-04-15",
                date_to_start_scheduling="2026-04-22",
            )
        ],
        fleet_simulations=[
            sim_config_schema.build_fleet_simulation_copyday(
                simulation_fleet_id="13026d5d-3be8-49a2-b468-b73c11cf838a",
                production_organization_id="25db04d8-4c1b-424d-9e27-5df51573c587",
                production_fleet_id="3ff0b5a0-2fe3-4e2b-ae98-e2215bbc967c",
                date_to_copy="2026-04-06",
                date_to_start_scheduling="2026-04-22",
            )
        ],
    )
    sim_config_schema.validate_or_raise(sim)
    return sim


check("build_simulation + validate (copyDay mode)", build_copyday_sim)


def validator_catches_bad_distribution():
    bad = sim_config_schema.build_simulation(
        organization_id="any-uuid",
        simulation_type="demo",
        service_simulations=[
            sim_config_schema.build_service_simulation_manual(
                simulation_service_id="svc",
                requests_distribution=[1.0] * 24,  # sums to 24, not 100
            )
        ],
    )
    errors = sim_config_schema.validate(bad)
    assert any("requestsDistribution" in e and "sum" in e for e in errors), \
        f"validator should catch sum mismatch, got: {errors}"


check("validator catches bad distribution", validator_catches_bad_distribution)


def validator_catches_missing_field():
    bad = {"organizationId": "x", "simulationType": "weirdtype"}
    errors = sim_config_schema.validate(bad)
    assert len(errors) > 0, "validator should reject totally invalid object"


check("validator catches missing fields", validator_catches_missing_field)

# ---------------------------------------------------------------- audit
print("\nAudit checks:")


def audit_runs_clean_on_well_configured_sim():
    sim = build_valid_sim()
    fleet_id = sim["fleetSimulations"][0]["simulationFleetId"]
    service_id = sim["serviceSimulations"][0]["simulationServiceId"]
    org = {
        "vehicles": [{"id": "v1", "fleetId": fleet_id}, {"id": "v2", "fleetId": fleet_id}],
        "services": [{"id": service_id, "zoneIds": ["z1"]}],
        "drivers": [{"id": "d1"}],
        "zones": [{
            "id": "z1",
            "geography": {
                "type": "Polygon",
                "coordinates": [[[-123, 48], [-122, 48], [-122, 49], [-123, 49], [-123, 48]]],
            },
        }],
    }
    findings = audit_checks.run_all_checks(sim=sim, org=org, generated={})
    crits = [f for f in findings if f.severity == audit_checks.SEVERITY_CRITICAL]
    assert len(crits) == 0, f"unexpected criticals on a well-configured sim: {[f.message for f in crits]}"


check("audit clean on well-configured sim+org", audit_runs_clean_on_well_configured_sim)


def audit_catches_demo_without_live_messages():
    sim = build_valid_sim()
    sim["fleetSimulations"][0]["simulateLiveMessages"] = False
    findings = audit_checks.run_all_checks(sim=sim, org={}, generated={})
    flagged = [f for f in findings if f.check_name == "live_messages_for_demo"]
    assert len(flagged) == 1, f"expected 1 live_messages flag, got {len(flagged)}"
    assert flagged[0].severity == audit_checks.SEVERITY_CRITICAL


check("audit flags demo+simulateLiveMessages=False", audit_catches_demo_without_live_messages)


def audit_catches_fleet_without_vehicles():
    sim = build_valid_sim()
    org = {"vehicles": [], "services": [], "drivers": [], "zones": []}
    findings = audit_checks.run_all_checks(sim=sim, org=org, generated={})
    flagged = [f for f in findings if f.check_name == "fleet_has_vehicles"]
    assert len(flagged) == 1, f"expected fleet_has_vehicles flag, got {len(flagged)}"


check("audit flags fleet without vehicles", audit_catches_fleet_without_vehicles)


def audit_catches_service_without_zone():
    sim = build_valid_sim()
    fleet_id = sim["fleetSimulations"][0]["simulationFleetId"]
    service_id = sim["serviceSimulations"][0]["simulationServiceId"]
    org = {
        "vehicles": [{"id": "v1", "fleetId": fleet_id}],
        "services": [{"id": service_id, "zoneIds": []}],  # no zones
        "drivers": [{"id": "d1"}],
        "zones": [],
    }
    findings = audit_checks.run_all_checks(sim=sim, org=org, generated={})
    flagged = [f for f in findings if f.check_name == "service_has_zone"]
    assert len(flagged) == 1, f"expected service_has_zone flag, got {len(flagged)}"


check("audit flags service without zones", audit_catches_service_without_zone)

# ---------------------------------------------------------------- providers
print("\nAuth + client instantiation:")


def token_provider_instantiates():
    p = token_provider.BookmarkletTokenProvider()
    assert hasattr(p, "get_superadmin_token")
    assert hasattr(p, "get_user_token")
    assert hasattr(p, "invalidate")


check("BookmarkletTokenProvider instantiates", token_provider_instantiates)


def default_provider_is_non_interactive():
    import os
    os.environ.pop("SHOWTIME_INTERACTIVE_AUTH", None)
    p = token_provider.default_provider()
    assert isinstance(p, token_provider.NonInteractiveTokenProvider), \
        f"default_provider() should be non-interactive, got {type(p).__name__}"
    # Explicit opt-in returns the bookmarklet provider
    p2 = token_provider.default_provider(interactive=True)
    assert isinstance(p2, token_provider.BookmarkletTokenProvider)


check("default_provider() is non-interactive (bookmarklet is opt-in)", default_provider_is_non_interactive)


def non_interactive_raises_on_miss():
    """With no env vars and an empty store, the non-interactive provider must
    raise TokenProviderError (directing to the auth skill) — never launch a
    browser or block on a handshake."""
    import os, tempfile
    saved = {k: os.environ.pop(k, None) for k in
             ("SPARE_SUPERADMIN_TOKEN", "SPARE_SESSION_TOKEN", "SPARE_USER_TOKEN")}
    tmp = tempfile.mkdtemp()
    os.environ["SHOWTIME_TOKEN_PATH"] = str(Path(tmp) / "tokens.json")
    try:
        p = token_provider.NonInteractiveTokenProvider()
        # Force a cache/keychain miss path: keychain may exist on dev machines,
        # so accept either a token being found (dev machine) or the error.
        try:
            p.get_superadmin_token()
            return "warn"  # a real cached token existed; can't exercise the miss path
        except token_provider.TokenProviderError as e:
            assert "auth" in str(e).lower(), f"error should direct to the auth skill: {e}"
    finally:
        os.environ.pop("SHOWTIME_TOKEN_PATH", None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v


check("NonInteractiveTokenProvider raises TokenProviderError on miss", non_interactive_raises_on_miss)


def env_var_overrides_work():
    """Setting SPARE_SUPERADMIN_TOKEN should bypass keychain/acquire."""
    import os
    os.environ["SPARE_SUPERADMIN_TOKEN"] = "eyJ.fake.superadmin"
    try:
        p = token_provider.default_provider()
        assert p.get_superadmin_token() == "eyJ.fake.superadmin"
    finally:
        del os.environ["SPARE_SUPERADMIN_TOKEN"]


check("env var override (SPARE_SUPERADMIN_TOKEN) works", env_var_overrides_work)


def per_org_env_var_works():
    import os
    org_id = "1e0da556-fc8f-426d-bc6b-8716347a750a"
    safe_key = f"SPARE_USER_TOKEN_{org_id.replace('-', '-')}"  # dashes preserved
    os.environ[safe_key] = "eyJ.fake.user"
    try:
        p = token_provider.default_provider()
        assert p.get_user_token(org_id) == "eyJ.fake.user"
    finally:
        del os.environ[safe_key]


check("per-org env var (SPARE_USER_TOKEN_<orgId>) works", per_org_env_var_works)


def legacy_session_token_falls_back_to_superadmin():
    """For backward compat with v0.1/0.2 envs that set SPARE_SESSION_TOKEN."""
    import os
    os.environ["SPARE_SESSION_TOKEN"] = "eyJ.fake.legacy"
    try:
        p = token_provider.default_provider()
        assert p.get_superadmin_token() == "eyJ.fake.legacy"
    finally:
        del os.environ["SPARE_SESSION_TOKEN"]


check("legacy SPARE_SESSION_TOKEN → superadmin slot", legacy_session_token_falls_back_to_superadmin)


def chrome_provider_raises_not_implemented():
    p = token_provider.ChromeStorageTokenProvider()
    try:
        p.get_superadmin_token()  # should raise NotImplementedError via _acquire_bundle
    except (NotImplementedError, token_provider.TokenProviderError):
        return
    raise AssertionError("ChromeStorageTokenProvider should raise NotImplementedError")


check("ChromeStorageTokenProvider stub raises", chrome_provider_raises_not_implemented)


class _StubProvider(token_provider.TokenProvider):
    def get_superadmin_token(self) -> str:
        return "stub-superadmin"

    def get_user_token(self, organization_id: str) -> str:
        return f"stub-user-{organization_id}"

    def invalidate(self, scope=None) -> None:
        pass


def simcity_client_uses_superadmin_token():
    client = simcity_client.SimcityClient(_StubProvider())
    h = client._headers()
    assert h["Authorization"] == "Bearer stub-superadmin", \
        f"simcity_client should use superadmin token, got {h['Authorization']!r}"


check("SimcityClient routes to superadmin token", simcity_client_uses_superadmin_token)


def org_client_uses_per_org_user_token():
    import org_client as oc
    client = oc.OrgClient(_StubProvider())
    h = client._headers_for("test-org-id")
    assert h["Authorization"] == "Bearer stub-user-test-org-id", \
        f"org_client should use per-org user token, got {h['Authorization']!r}"

    # Cross-org calls (org_id=None) should use superadmin
    h2 = client._headers_for(None)
    assert h2["Authorization"] == "Bearer stub-superadmin", \
        f"org_client cross-org calls should use superadmin, got {h2['Authorization']!r}"


check("OrgClient routes per-org user / superadmin correctly", org_client_uses_per_org_user_token)


def write_guard_refuses_non_uat_host():
    import os
    os.environ.pop("SHOWTIME_ALLOW_PROD", None)
    # UAT host: writes allowed (no exception)
    simcity_client.assert_write_allowed("https://api.uat.sparelabs.com", "POST")
    # Reads always allowed
    simcity_client.assert_write_allowed("https://api.sparelabs.com", "GET")
    # Non-UAT writes refused
    try:
        simcity_client.assert_write_allowed("https://api.sparelabs.com", "POST")
    except simcity_client.ProductionWriteRefused:
        pass
    else:
        raise AssertionError("write to non-UAT host should be refused without SHOWTIME_ALLOW_PROD=1")
    # Explicit override
    os.environ["SHOWTIME_ALLOW_PROD"] = "1"
    try:
        simcity_client.assert_write_allowed("https://api.sparelabs.com", "POST")
    finally:
        del os.environ["SHOWTIME_ALLOW_PROD"]


check("UAT-host write guard (SHOWTIME_ALLOW_PROD rail)", write_guard_refuses_non_uat_host)

# ---------------------------------------------------------------- summary
print("\n" + "=" * 60)
if failures == 0 and warnings == 0:
    print(f"All checks passed. Plugin is ready for use.")
else:
    print(f"{failures} failure(s), {warnings} warning(s)")
print("=" * 60)

sys.exit(1 if failures > 0 else 0)
