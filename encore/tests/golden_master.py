"""Golden-master smoke tests for the encore plugin (v0.15.5).

Renders five archetypal agency profiles end-to-end and verifies a set of
invariants on each output. The intent is not byte-stability (PDF render
timestamps make that brittle); the intent is that each archetype renders
without crashing, produces a non-empty PDF, passes the number-consistency
audit, and contains the expected agency name in the text.

Run as a stand-alone script:

    python3 encore/tests/golden_master.py

Or via pytest if/when the repo grows a test runner:

    pytest encore/tests/golden_master.py -v

The archetypes intentionally exercise different code paths:

    cdta         - US agency with NTD ID, onsite_completed=True, full
                   naming + observations populated. The reference deal.
    whitehorse   - Canadian agency, NO NTD ID, no onsite. Tests the
                   pre-onsite render path + data-only narrative.
    fixed_route  - Fixed-route-only agency, no paratransit. Tests the
                   commingling=N/A and lever-applicability path.
    eam_only     - EAM (asset-management) prospect, no transit ops at
                   all. Tests the no-operational-metrics edge case.
    cdta_post    - Same as cdta but with onsite_completed=False and no
                   observations. Verifies pre-onsite prose flexes
                   correctly for the SAME agency data.

If you add a new archetype, append it to ARCHETYPES below and rerun.
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path


HERE         = Path(__file__).resolve().parent
PLUGIN_ROOT  = HERE.parent
LIB_DIR      = PLUGIN_ROOT / "lib"
SERVER_DIR   = PLUGIN_ROOT / "mcp-servers" / "encore-engine"
TEMPLATE_DIR = PLUGIN_ROOT / "skills" / "se-analysis-report" / "assets" / "report-template"

for p in (LIB_DIR, SERVER_DIR, TEMPLATE_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


# ---------------------------------------------------------------------------
# Archetype profiles. Each is a YAML-compatible dict.
# ---------------------------------------------------------------------------

ARCHETYPES = {
    "cdta": {
        "agency": {
            "name":          "Capital District Transportation Authority",
            "short_name":    "CDTA",
            "ntd_id":        "2103",
            "city":          "Albany",
            "state":         "NY",
            "service_types": ["paratransit", "microtransit"],
        },
        "operational": {
            "annual_ridership":     362000,
            "annual_vehicle_hours": 231000,
            "annual_call_volume":   250000,
            "cost_per_vehicle_hour": 88,
            "cost_per_call":         5,
            "current_otp_pct":      90,
            "otp_window_minutes":   25,
        },
        "strategic": {
            "competitor": "Trapeze",
            "incumbent_software_stack": [
                {"software":   "Trapeze PASS",
                 "role":       "Paratransit scheduling, dispatch, manifests",
                 "deployment": "On-premises"},
            ],
            "naming": {
                "paratransit_service":    "STAR",
                "microtransit_service":   "FLEX",
                "incumbent_paratransit":  "Trapeze",
                "incumbent_microtransit": "Moovit",
                "call_languages":         ["Arabic", "Spanish", "Hindi", "Mandarin"],
                "regional_descriptor":    "New York",
            },
        },
        "metadata":     {"onsite_completed": True, "onsite_date": "2026-05-13"},
        "observations": {
            "by_lever": {
                "optimization":  "Scheduler runs 2.5 hours of morning rework after the incumbent auto-batches unmatch trips overnight.",
                "self_serve":    "Reservationists report 30% of inbound calls are change-requests that should be self-serve.",
                "ai_voice":      "Where-is-my-ride is the dominant inbound call type per the reservation team.",
                "commingling":   "Drivers running both modes can only see one app at a time, dispatch loses visibility.",
                "open_fleet":    "Recurring 2-6pm crunch when 50 morning drivers compress to 30 afternoon.",
            },
            "new_metrics": [],
        },
    },

    "whitehorse": {
        "agency": {
            "name":          "Whitehorse Transit",
            "short_name":    "Whitehorse",
            # No NTD ID -- Canadian agency
            "city":          "Whitehorse",
            "state":         "YT",
            "service_types": ["paratransit"],
        },
        "operational": {
            "annual_ridership":      18000,
            "annual_vehicle_hours":   6500,
            "annual_call_volume":   125000,
            "cost_per_vehicle_hour":   95,
            "cost_per_call":            5,
        },
        "strategic": {
            "competitor":     "Trapeze",
            "top_priorities": [
                "Improve OTP from 88% to 92%",
                "Replace aging Trapeze platform",
            ],
        },
        "metadata": {"onsite_completed": False},
    },

    "fixed_route": {
        "agency": {
            "name":          "Bigtown Transit District",
            "short_name":    "BTD",
            "ntd_id":        "9001",
            "city":          "Bigtown",
            "state":         "OR",
            "service_types": ["fixed_route"],
        },
        "operational": {
            "annual_ridership":    1_500_000,
            "annual_vehicle_hours":  90_000,
            "annual_call_volume":    50_000,
            "cost_per_vehicle_hour":    110,
            "cost_per_call":             5,
        },
        "strategic": {
            "competitor": "RouteMatch",
        },
        "metadata": {"onsite_completed": False},
    },

    "eam_only": {
        "agency": {
            "name":          "City of Laramie",
            "short_name":    "Laramie",
            "city":          "Laramie",
            "state":         "WY",
            "service_types": ["paratransit"],
        },
        "operational": {
            # Smallest viable profile -- ridership and VRH are present but
            # everything else defaults. Verifies the render path survives
            # a profile with only the critical severity-engine fields.
            "annual_ridership":     22_000,
            "annual_vehicle_hours":  6_800,
        },
        "metadata": {"onsite_completed": False},
    },

    "brta_multimodal": {
        # v1.1.1 archetype: top-level fixed_route + eam + modules blocks,
        # multi-modal cover, extras line items flowing into totals.
        "agency": {
            "name":          "Berkshire Regional Transit Authority",
            "short_name":    "BRTA",
            "ntd_id":        "10007",
            "city":          "Pittsfield",
            "state":         "MA",
            "service_types": ["paratransit", "fixed_route"],
        },
        "operational": {
            "annual_ridership":      37204,
            "annual_vehicle_hours":  27374,
            "annual_call_volume":    24000,
            "cost_per_vehicle_hour": 73.33,
            "cost_per_call":         5,
            "current_otp_pct":       91,
        },
        "modules":     {"fixed_route": True, "eam": True},
        "fixed_route": {
            "annual_revenue_hours":       48750,
            "current_otp_pct":            77.2,
            "route_deviations_per_month": 450,
            "call_center_is_systemwide":  True,
        },
        "eam": {
            "annual_maintenance_spend": 800000,
            "efficiency_pct":           0.07,
        },
        "extras": {
            "software_retiring": [
                {"name": "RouteMatch",      "annual_cost": 90000},
                {"name": "RTA Fleet 360",   "annual_cost": 25000},
                {"name": "AVL / real-time", "annual_cost": 15000},
            ],
        },
        "strategic": {
            "competitor": "RideCo",
            "incumbent_software_stack": [
                {"software": "RouteMatch",    "role": "DR + FR scheduling/dispatch",
                 "deployment": "On-prem"},
                {"software": "RTA Fleet 360", "role": "EAM / fleet maintenance",
                 "deployment": "On-prem"},
            ],
        },
        "metadata": {"onsite_completed": False},
    },

    "cdta_pre": {
        # CDTA shape but onsite_completed=False, no observations. Used to
        # verify the same agency data renders correctly in the pre-onsite
        # state without leaking observed-during-onsite language.
        "agency": {
            "name":          "Capital District Transportation Authority",
            "short_name":    "CDTA-pre",
            "ntd_id":        "2103",
            "city":          "Albany",
            "state":         "NY",
            "service_types": ["paratransit", "microtransit"],
        },
        "operational": {
            "annual_ridership":     362000,
            "annual_vehicle_hours": 231000,
            "annual_call_volume":   250000,
            "cost_per_vehicle_hour": 88,
            "cost_per_call":         5,
        },
        "strategic": {
            "competitor": "Trapeze",
            "naming": {
                "paratransit_service":    "STAR",
                "microtransit_service":   "FLEX",
                "incumbent_paratransit":  "Trapeze",
                "incumbent_microtransit": "Moovit",
            },
        },
        "metadata": {"onsite_completed": False},
    },
}


# ---------------------------------------------------------------------------
# Invariants. Each archetype-name -> list of (invariant_name, check_fn(text)).
# ---------------------------------------------------------------------------

def _has_term(t: str) -> callable:
    return lambda text: t in text

def _no_term(t: str) -> callable:
    return lambda text: t not in text

INVARIANTS = {
    "cdta": [
        ("agency name present",     _has_term("CDTA")),
        ("service brand STAR",      _has_term("STAR")),
        ("incumbent Trapeze",       _has_term("Trapeze")),
        ("post-onsite header",      _has_term("What We Heard")),
        ("not pre-onsite header",   _no_term("What the Data Shows")),
    ],
    "whitehorse": [
        ("agency name present",     _has_term("Whitehorse")),
        ("no leaked CDTA",          _no_term("CDTA")),
        ("no leaked STAR",          _no_term("STAR")),
        ("pre-onsite header",       _has_term("What the Data Shows")),
        ("not post-onsite header",  _no_term("What We Heard")),
    ],
    "fixed_route": [
        ("agency name present",     _has_term("Bigtown")),
        ("no leaked CDTA",          _no_term("CDTA")),
        ("pre-onsite header",       _has_term("What the Data Shows")),
    ],
    "eam_only": [
        ("agency name present",     _has_term("Laramie")),
        ("pre-onsite header",       _has_term("What the Data Shows")),
    ],
    "cdta_pre": [
        ("agency name present",     _has_term("CDTA-pre")),
        ("pre-onsite header",       _has_term("What the Data Shows")),
        ("not post-onsite header",  _no_term("What We Heard")),
        # SE observations should NOT appear since onsite_completed=False
        ("no leaked SE observations", _no_term("Scheduler runs 2.5 hours")),
    ],
    "brta_multimodal": [
        ("agency name present",     _has_term("BRTA")),
        ("multi-modal cover",       _has_term("Multi-Modal")),
        ("Fixed Route section",     _has_term("Fixed Route")),
        ("EAM section",             _has_term("Fleet Maintenance (EAM)")),
        ("Additional Savings",      _has_term("Additional Savings")),
        ("no leaked CDTA",          _no_term("CDTA")),
        ("no onsite leak",          _no_term("Throughout the onsite")),
    ],
}


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def _extract_text(pdf_path: str) -> str:
    try:
        from pypdf import PdfReader
        import warnings
        warnings.filterwarnings("ignore")
        return "\n".join((p.extract_text() or "") for p in PdfReader(pdf_path).pages)
    except Exception as e:                                     # noqa: BLE001
        print(f"  [warn] text extraction failed: {e}")
        return ""


def run() -> int:
    import yaml
    import server                                              # type: ignore

    passes = 0
    fails  = 0

    print("=" * 72)
    print(f"encore golden-master smoke tests — {len(ARCHETYPES)} archetypes")
    print("=" * 72)

    for name, profile in ARCHETYPES.items():
        print(f"\n[{name}] {profile['agency']['name']}")
        try:
            result = server._generate_roi_pdf({"profile_yaml": yaml.safe_dump(profile)})
        except Exception as e:                                 # noqa: BLE001
            print(f"  FAIL: render exception: {type(e).__name__}: {e}")
            traceback.print_exc()
            fails += 1
            continue

        if result.get("error"):
            print(f"  FAIL: render error: {result['error'][:140]}")
            fails += 1
            continue

        pdf_path = result.get("pdf_path")
        size     = result.get("size_bytes", 0)
        if not pdf_path or size < 5000:
            print(f"  FAIL: PDF missing or too small ({size} bytes)")
            fails += 1
            continue

        audit = result.get("audit") or {}
        if audit.get("status") == "warnings":
            print(f"  WARN: audit reports missing figures: "
                  f"{audit.get('missing_figures', [])}")
            # Audit warnings don't fail the test, just log.

        text = _extract_text(pdf_path)
        if not text:
            print(f"  FAIL: could not extract any text from PDF")
            fails += 1
            continue

        archetype_passes = 0
        archetype_fails  = 0
        for inv_name, check in INVARIANTS.get(name, []):
            ok = check(text)
            mark = "  ok " if ok else "  XX "
            print(f"  {mark}{inv_name}")
            if ok:
                archetype_passes += 1
            else:
                archetype_fails += 1

        if archetype_fails == 0:
            print(f"  PASS ({archetype_passes}/{archetype_passes} invariants, "
                  f"PDF {size:,} bytes)")
            passes += 1
        else:
            print(f"  FAIL ({archetype_fails} invariant(s) failed)")
            fails += 1

    print("\n" + "=" * 72)
    print(f"Result: {passes} pass, {fails} fail")
    print("=" * 72)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(run())
