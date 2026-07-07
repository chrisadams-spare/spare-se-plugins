"""Bookmarklet → localhost auth bridge — v0.4 (multi-token, per-run secret).

Spins up an ephemeral HTTP server bound to 127.0.0.1, opens a generated
install/instructions page in the SE's default browser, and waits for the
bookmarklet (or an agent-driven JS injection) to POST captured tokens.

This is the EXPLICIT OPT-IN path (BookmarkletTokenProvider /
SHOWTIME_INTERACTIVE_AUTH=1). The default auth path is the auth skill's
paste-from-devtools flow — see skills/auth/SKILL.md.

Handshake security:

  - The server binds to 127.0.0.1 only.
  - Each run generates a random one-time secret that is embedded into the
    bookmarklet URL on the rendered install page. The POST endpoint is
    /auth/<secret>; requests to any other path get a 404. A page that merely
    knows "showtime listens on localhost" cannot deliver tokens (or junk)
    without the secret from this run's install page.
  - CORS allows only the Spare platform origin (not *), since the
    bookmarklet runs in the platform.sparelabs.com page context.

v0.3+ capture model:

  POST /auth/<secret>  Content-Type: application/json
    body: {"token": "...", "type": "superAdmin"|"user", "organizationId": "..."|null, "expires": int|null}

The SPA uses two token types simultaneously — superAdmin for cross-org
admin endpoints (/v1/simcity/*, /v1/global/*) and user-typed tokens scoped
to specific orgs for normal /v1/* resource endpoints. The handshake
collects whatever tokens fly past during the capture window.

Returns a structured TokenBundle to the caller:
  {
    "superadmin": "eyJ..." | None,
    "users": {
      "orgId1": "eyJ...",
      "orgId2": "eyJ...",
    }
  }

The caller (TokenProvider) then routes simcity calls to the superadmin
token and org calls to the per-org user tokens.
"""
from __future__ import annotations

import http.server
import json
import logging
import secrets
import socket
import socketserver
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

ALLOWED_ORIGIN = "https://platform.sparelabs.com"


def run_auth_bridge(timeout_seconds: int = 90) -> Dict[str, Any]:
    """Run the bookmarklet handshake and return the captured tokens.

    Waits the full timeout window — the SPA fires both token types within
    seconds of each other under normal use. Returns whatever was captured.
    The caller decides whether the bundle is "complete" enough to proceed.

    Returns:
        {
            "superadmin": str | None,
            "users": {orgId: token, ...}
        }

    Raises TimeoutError if no tokens whatsoever are captured within timeout.
    """
    port = _find_free_port()
    handshake_secret = secrets.token_urlsafe(16)
    bundle: Dict[str, Any] = {"superadmin": None, "users": {}}
    capture_count = {"n": 0}

    handler_cls = _make_handler(bundle, capture_count, handshake_secret)
    server = socketserver.TCPServer(("127.0.0.1", port), handler_cls)
    server.allow_reuse_address = True

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    install_page = _write_install_page(port, handshake_secret)
    _print_instructions(install_page, port)

    try:
        webbrowser.open(install_page.as_uri())
    except Exception as e:
        logger.warning("could not auto-open install page: %s", e)

    try:
        deadline = time.time() + timeout_seconds
        last_capture_at = 0.0
        while time.time() < deadline:
            time.sleep(0.5)
            # Stop early if we have BOTH a superadmin token AND at least one user token
            # AND a 2-second grace period passed since last capture
            if bundle["superadmin"] and bundle["users"]:
                if last_capture_at and time.time() - last_capture_at > 2:
                    break
                if capture_count["n"] > 0 and last_capture_at == 0:
                    last_capture_at = time.time()
            elif capture_count["n"] > 0 and last_capture_at == 0:
                last_capture_at = time.time()
    finally:
        server.shutdown()
        server.server_close()

    if capture_count["n"] == 0:
        raise TimeoutError(
            f"No tokens captured within {timeout_seconds}s. "
            f"Re-run showtime auth and try again."
        )

    return bundle


def _make_handler(bundle: Dict[str, Any], capture_count: Dict[str, int], handshake_secret: str):
    expected_path = f"/auth/{handshake_secret}"

    class _AuthHandler(http.server.BaseHTTPRequestHandler):
        def do_OPTIONS(self) -> None:  # noqa: N802 - http.server convention
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_POST(self) -> None:  # noqa: N802 - http.server convention
            # One-time handshake secret check: the path token was generated
            # for this run and embedded in the bookmarklet URL on the install
            # page. Anything else is rejected without reading the body.
            if self.path != expected_path:
                self.send_response(404)
                self.end_headers()
                return

            try:
                length = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(length).decode("utf-8")
                payload = json.loads(raw)
            except Exception as e:
                logger.warning("auth bridge: bad JSON body: %s", e)
                self.send_response(400)
                self._cors()
                self.end_headers()
                return

            token = (payload or {}).get("token")
            ttype = (payload or {}).get("type")
            org_id = (payload or {}).get("organizationId")

            # Sanity: looks like a JWT
            if not isinstance(token, str) or not token.startswith("eyJ") or token.count(".") != 2:
                self.send_response(400)
                self._cors()
                self.end_headers()
                self.wfile.write(b"not a JWT")
                return

            # Route by type
            if ttype == "superAdmin":
                bundle["superadmin"] = token
            elif ttype == "user" and org_id:
                bundle["users"][org_id] = token
            else:
                # Unknown type — log and ignore
                logger.info("auth bridge: ignoring token with type=%r org=%r", ttype, org_id)
                self.send_response(204)
                self._cors()
                self.end_headers()
                return

            capture_count["n"] += 1
            logger.info(
                "auth bridge captured token: type=%s org=%s (total captures: %d)",
                ttype, org_id, capture_count["n"],
            )

            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "captures": capture_count["n"]}).encode())

        def _cors(self) -> None:
            # Only the Spare platform origin may POST — the bookmarklet runs
            # in that page's context. No wildcard.
            self.send_header("Access-Control-Allow-Origin", ALLOWED_ORIGIN)
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            # Chrome Private Network Access — required for cross-origin requests
            # from public origins (platform.sparelabs.com) to private IPs (127.0.0.1).
            # Without this, modern Chrome blocks the bookmarklet's POST silently.
            self.send_header("Access-Control-Allow-Private-Network", "true")

        def log_message(self, *args, **kwargs) -> None:  # noqa: ARG002
            return

    return _AuthHandler


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _write_install_page(port: int, handshake_secret: str) -> Path:
    template_path = Path(__file__).parent.parent / "assets" / "auth_setup.html"
    if not template_path.exists():
        raise FileNotFoundError(f"auth_setup.html template not found at {template_path}")

    template = template_path.read_text()
    rendered = template.replace("{{PORT}}", str(port)).replace("{{SECRET}}", handshake_secret)

    out_dir = Path.home() / ".showtime"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "auth_setup.html"
    out_path.write_text(rendered)
    return out_path


def _print_instructions(install_page: Path, port: int) -> None:
    print("\n" + "─" * 60)
    print("Showtime auth handshake (opt-in bookmarklet path)")
    print("─" * 60)
    print(f"\n  Install page (opening in browser): {install_page.as_uri()}")
    print(f"  Listening on:                       http://127.0.0.1:{port}/auth/<one-time secret>")
    print()
    print("  Steps:")
    print("    1. Drag the 'Send Token to Showtime' button into your bookmark bar.")
    print("       (Re-drag it each run — the URL embeds a one-time secret.)")
    print("    2. Open https://platform.sparelabs.com and switch to the TARGET")
    print("       test-only org (the one you'll spin up a sim in) via the org")
    print("       switcher dropdown.")
    print("    3. Click the bookmarklet. It captures both the superAdmin and")
    print("       user-context tokens during a 60-second window.")
    print()
    print("  Waiting for tokens (up to 90s)...")
    print("─" * 60 + "\n")
