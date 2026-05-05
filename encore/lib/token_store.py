"""Token persistence + paste-based ingest for encore (DS tool).

Mirrors showtime's token_store but with encore-namespaced storage:

  - Default file path: ~/.encore/tokens.json
  - Override via ENCORE_TOKEN_PATH env var

DS tool uses a single-token model (one session token per logged-in user),
unlike showtime which juggles superAdmin + per-org user tokens. So the bundle
shape is simpler:

    {"ds": "eyJ..." | None}

The paste parser still finds JWT-shaped substrings in any text blob and
classifies them; for DS tokens we don't decode `type` or `organizationId`
since DS uses opaque session tokens (which may or may not be JWTs).
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# JWT shape; DS tool tokens may not be JWTs (could be opaque session strings),
# so we also accept anything that looks like a long base64-ish string.
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
OPAQUE_RE = re.compile(r"\b[A-Za-z0-9_-]{40,}\b")  # long base64-ish string


def store_path() -> Path:
    override = os.environ.get("ENCORE_TOKEN_PATH")
    if override:
        return Path(override)
    return Path.home() / ".encore" / "tokens.json"


def load_bundle() -> Dict[str, Any]:
    p = store_path()
    if not p.exists():
        return {"ds": None}
    try:
        data = json.loads(p.read_text())
        if "ds" not in data:
            data["ds"] = None
        return data
    except Exception as e:  # noqa: BLE001
        logger.warning("encore token_store: unreadable file at %s: %s", p, e)
        return {"ds": None}


def save_bundle(bundle: Dict[str, Any]) -> None:
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(bundle, indent=2))
    try:
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        pass


def merge_into_store(bundle: Dict[str, Any]) -> Dict[str, Any]:
    existing = load_bundle()
    if bundle.get("ds"):
        existing["ds"] = bundle["ds"]
    save_bundle(existing)
    return existing


def decode_jwt_payload(token: str) -> Optional[Dict[str, Any]]:
    """Decode JWT payload (best-effort — DS may not use JWTs)."""
    try:
        payload_b64 = token.split(".")[1]
        padded = payload_b64.replace("-", "+").replace("_", "/")
        padded += "=" * ((4 - len(padded) % 4) % 4)
        return json.loads(base64.b64decode(padded))
    except Exception:
        return None


def extract_tokens_from_paste(blob: str) -> List[str]:
    """Find every plausible session-token substring in a paste blob."""
    tokens: List[str] = []
    seen = set()

    # First, JWT-shaped (preferred)
    for m in JWT_RE.findall(blob):
        if m not in seen:
            tokens.append(m)
            seen.add(m)

    # If none found, fall back to long opaque strings (DS may use those)
    if not tokens:
        for m in OPAQUE_RE.findall(blob):
            # Skip URLs, common patterns
            if m.startswith(("http", "https", "Bearer")):
                continue
            if m not in seen and len(m) >= 40:
                tokens.append(m)
                seen.add(m)
                if len(tokens) >= 3:
                    break  # don't grab more than a few candidates

    return tokens


def ingest_paste(blob: str) -> Dict[str, Any]:
    """Parse a paste blob, take the first plausible token as the DS session
    token, persist to ~/.encore/tokens.json. Returns:

        {"added": bool, "store": <bundle>, "candidates": <list of tokens found>}
    """
    candidates = extract_tokens_from_paste(blob)
    if not candidates:
        return {"added": False, "store": load_bundle(), "candidates": []}

    # Take the first JWT-shaped one if present, else the first opaque one
    token = candidates[0]
    final = merge_into_store({"ds": token})
    return {
        "added": True,
        "store": final,
        "candidates": candidates,
        "decoded": decode_jwt_payload(token) if token.count(".") == 2 else None,
    }
