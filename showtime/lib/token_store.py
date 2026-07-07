"""Token persistence + paste-based ingest.

Why this module exists: the OS keychain path is great when it works (terminal
Claude on macOS), but unreliable in Cowork's sandbox where keyring backends
aren't always available. This file store is the fallback used only when the
keychain is unavailable or a keychain write fails — tokens are never
duplicated into plaintext alongside a successful keychain write.

Universal fallback: a flat JSON file at ~/.showtime/tokens.json, created
atomically with 0600 permissions from the start (temp file opened with
O_CREAT|O_WRONLY and mode 0o600, then os.replace into place — the file is
never world-readable, even transiently). Works in any environment that has
filesystem access — terminal, Cowork sandbox, CI, anything. Tokens persist
across plugin invocations within the same machine/sandbox.

Plus a paste parser: takes a blob of text the user pastes (single token,
multiple tokens, JWT mixed with surrounding noise from devtools, etc.) and
extracts every JWT-shaped substring, decodes its payload, classifies as
superAdmin or user-by-org.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# JWT shape: three base64url segments separated by dots, header starts with "eyJ"
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")


def store_path() -> Path:
    """Where the token file lives. Override via SHOWTIME_TOKEN_PATH env var."""
    override = os.environ.get("SHOWTIME_TOKEN_PATH")
    if override:
        return Path(override)
    return Path.home() / ".showtime" / "tokens.json"


def load_bundle() -> Dict[str, Any]:
    """Read the token file. Returns the canonical bundle shape:
        {"superadmin": "..." | None, "users": {orgId: token, ...}}
    Returns an empty bundle if the file doesn't exist or is corrupt.
    """
    p = store_path()
    if not p.exists():
        return {"superadmin": None, "users": {}}
    try:
        data = json.loads(p.read_text())
        if "superadmin" not in data:
            data["superadmin"] = None
        if "users" not in data:
            data["users"] = {}
        return data
    except Exception as e:  # noqa: BLE001
        logger.warning("token_store: unreadable file at %s: %s", p, e)
        return {"superadmin": None, "users": {}}


def save_bundle(bundle: Dict[str, Any]) -> None:
    """Write the token bundle atomically with restrictive perms (0600).

    The temp file is created with mode 0o600 from the start (os.open with
    O_CREAT|O_WRONLY|O_EXCL), so the token data is never readable by other
    users, even for an instant. os.replace makes the swap atomic on POSIX.
    """
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.parent / f".{p.name}.{os.getpid()}.tmp"
    fd = os.open(str(tmp), os.O_CREAT | os.O_WRONLY | os.O_TRUNC | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(bundle, indent=2))
        os.replace(str(tmp), str(p))
    except Exception:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise
    # Belt-and-braces: ensure final perms are 0600 even if the file pre-existed
    # with looser perms before the replace (replace keeps the temp's mode).
    try:
        os.chmod(str(p), 0o600)
    except Exception:
        pass


def merge_into_store(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Merge a fresh bundle into whatever's already on disk and persist."""
    existing = load_bundle()
    if bundle.get("superadmin"):
        existing["superadmin"] = bundle["superadmin"]
    for org_id, token in (bundle.get("users") or {}).items():
        existing["users"][org_id] = token
    save_bundle(existing)
    return existing


# -- JWT decoding -------------------------------------------------------------


def decode_jwt_payload(token: str) -> Optional[Dict[str, Any]]:
    """Decode a JWT's payload (middle segment) without verifying signature."""
    try:
        payload_b64 = token.split(".")[1]
        # Base64-url to standard base64 + padding
        padded = payload_b64.replace("-", "+").replace("_", "/")
        padded += "=" * ((4 - len(padded) % 4) % 4)
        return json.loads(base64.b64decode(padded))
    except Exception:
        return None


def classify_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode a JWT and return {token, type, organizationId, expires} or None."""
    payload = decode_jwt_payload(token)
    if not payload:
        return None
    return {
        "token": token,
        "type": payload.get("type"),
        "organizationId": payload.get("organizationId"),
        "expires": payload.get("expires"),
        "id": payload.get("id"),
    }


# -- Paste parser -------------------------------------------------------------


def extract_tokens_from_paste(blob: str) -> List[Dict[str, Any]]:
    """Find every JWT-shaped substring in a blob of text and classify each.

    The blob can be anything: a single token, multiple tokens, a Bearer header
    line copied from devtools, a curl command, a JSON snippet — anything.
    We just want the JWTs and their decoded metadata.

    Returns a list of {token, type, organizationId, expires, id} dicts.
    Duplicates (same token string) are deduped.
    """
    matches = JWT_RE.findall(blob)
    seen: Dict[str, Dict[str, Any]] = {}
    for tok in matches:
        if tok in seen:
            continue
        info = classify_token(tok)
        if info is None:
            continue
        # Only keep tokens we recognize as Spare session tokens
        if info["type"] not in ("superAdmin", "user"):
            continue
        seen[tok] = info
    return list(seen.values())


def ingest_paste(blob: str) -> Dict[str, Any]:
    """Parse a paste blob and merge any found tokens into the store.

    Returns a summary dict:
        {
            "added": [{type, organizationId, expires}, ...],
            "skipped": int,           # JWTs we found but couldn't classify
            "store": <current bundle> # post-merge state
        }
    """
    tokens = extract_tokens_from_paste(blob)
    bundle: Dict[str, Any] = {"superadmin": None, "users": {}}
    added = []

    for info in tokens:
        if info["type"] == "superAdmin":
            bundle["superadmin"] = info["token"]
            added.append({"type": "superAdmin", "organizationId": None, "expires": info["expires"]})
        elif info["type"] == "user" and info["organizationId"]:
            bundle["users"][info["organizationId"]] = info["token"]
            added.append({
                "type": "user",
                "organizationId": info["organizationId"],
                "expires": info["expires"],
            })

    final = merge_into_store(bundle)

    raw_count = len(JWT_RE.findall(blob))
    return {
        "added": added,
        "skipped": raw_count - len(tokens),
        "store": final,
    }
