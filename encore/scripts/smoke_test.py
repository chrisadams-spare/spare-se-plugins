"""Smoke test for the encore plugin.

Verifies imports, token-store paste parsing, and DSClient instantiation.
Doesn't make real network calls.

Usage:
    cd encore/
    python3 scripts/smoke_test.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "lib"))

failures = 0


def check(name, fn):
    global failures
    try:
        fn()
        print(f"  PASS  {name}")
    except Exception as e:  # noqa: BLE001
        failures += 1
        print(f"  FAIL  {name}")
        print(f"        {type(e).__name__}: {e}")


print("=" * 60)
print("Encore plugin smoke test")
print("=" * 60)

print("\nModule imports:")
check("import token_store", lambda: __import__("token_store"))
check("import token_provider", lambda: __import__("token_provider"))
check("import ds_client", lambda: __import__("ds_client"))
check("import lever_schema", lambda: __import__("lever_schema"))
check("import ntd", lambda: __import__("ntd"))


import token_store  # noqa: E402
import token_provider  # noqa: E402
import ds_client  # noqa: E402
import lever_schema  # noqa: E402

# Use a temp store path so we don't pollute anything real
os.environ["ENCORE_TOKEN_PATH"] = "/tmp/encore-smoke-tokens.json"


def paste_parser_extracts_jwt():
    import base64, json
    h = base64.urlsafe_b64encode(b'{"typ":"JWT","alg":"HS512"}').decode().rstrip("=")
    p = base64.urlsafe_b64encode(json.dumps({"id":"u1","sub":"oskar"}).encode()).decode().rstrip("=")
    fake_jwt = f"{h}.{p}.signaturestubABC_xyz123XX"

    blob = f"""curl -i \\
  -H 'Authorization: Bearer {fake_jwt}' \\
  https://ds-platform.int.sparelabs.ca/api/v1/levers/calculate
"""
    result = token_store.ingest_paste(blob)
    assert result["added"], f"expected added=True, got {result}"
    assert result["store"]["ds"] == fake_jwt, "JWT not stored correctly"


print("\nPaste parser:")
check("paste parser extracts JWT from blob", paste_parser_extracts_jwt)


def opaque_token_fallback():
    # Token isn't a JWT — should fall back to opaque-string detection
    blob = "DS session token: ABCdefGHIjklMNOpqrSTUvwxYZ012345678901234567abc"
    result = token_store.ingest_paste(blob)
    assert result["added"], f"expected added=True for opaque, got {result}"


check("paste parser handles opaque session strings", opaque_token_fallback)


def provider_reads_env_var():
    os.environ["ENCORE_DS_TOKEN"] = "env-override-token"
    try:
        p = token_provider.DSTokenProvider()
        assert p.get_token() == "env-override-token"
    finally:
        del os.environ["ENCORE_DS_TOKEN"]


check("env var override (ENCORE_DS_TOKEN)", provider_reads_env_var)


def provider_raises_when_no_token():
    # Clear the file store first
    bundle_path = "/tmp/encore-smoke-tokens.json"
    if os.path.exists(bundle_path):
        os.remove(bundle_path)
    p = token_provider.DSTokenProvider()
    p.invalidate()  # also clears in-memory + keychain
    raised = False
    try:
        p.get_token()
    except token_provider.TokenProviderError:
        raised = True
    assert raised, "expected TokenProviderError when no token available"


check("provider raises when no token", provider_raises_when_no_token)


class _StubProvider:
    def get_token(self): return "stub-ds-token"
    def invalidate(self): pass
    def save(self, t): pass


def ds_client_builds_headers():
    c = ds_client.DSClient(_StubProvider())
    h = c._headers()
    assert h["Authorization"] == "Bearer stub-ds-token", h
    assert c.base_url == "https://ds-platform.int.sparelabs.ca"


check("DSClient instantiates + headers correct", ds_client_builds_headers)


def lever_schema_helpers_work():
    fake_schema = {
        "categories": [
            {
                "id": "opt",
                "name": "Optimization",
                "levers": [
                    {"id": "productivity", "default": 0.10, "min": 0, "max": 1},
                ],
            }
        ]
    }
    flat = lever_schema.flatten_schema(fake_schema)
    assert "productivity" in flat
    base = lever_schema.defaults_for_scenario(fake_schema, "midpoint")
    assert base["productivity"] == 0.10
    merged = lever_schema.merge_overrides(base, {"productivity": 0.15}, fake_schema)
    assert merged["productivity"] == 0.15
    raised = False
    try:
        lever_schema.merge_overrides(base, {"productivity": 2.0}, fake_schema)  # over max
    except ValueError:
        raised = True
    assert raised, "expected ValueError for out-of-range lever"


check("lever_schema helpers (flatten / defaults / merge / validate)", lever_schema_helpers_work)


# Cleanup
if os.path.exists("/tmp/encore-smoke-tokens.json"):
    os.remove("/tmp/encore-smoke-tokens.json")

print("\n" + "=" * 60)
if failures == 0:
    print("All checks passed. Encore plugin scaffold is healthy.")
else:
    print(f"{failures} failure(s)")
print("=" * 60)

sys.exit(1 if failures > 0 else 0)
