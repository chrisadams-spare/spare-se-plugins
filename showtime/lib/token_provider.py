"""Token-acquisition abstraction for the Spare API surfaces — v0.4 (non-interactive default).

The Spare SPA uses two simultaneous session tokens:

  - superAdmin token: cross-org admin scope. Used for /v1/simcity/* and /v1/global/*.
  - user token: scoped to one organization. Used for standard /v1/* org-resource
    endpoints in that org. Each org needs its own user token.

Showtime's plugin needs both. simcity_client uses the superAdmin token,
org_client uses the user token scoped to the target org.

TokenProvider abstracts the source of these tokens. Resolution order per slot:

  1. Env-var override
  2. In-memory cache
  3. OS keychain (macOS Keychain / Linux Secret Service / Windows DPAPI),
     falling back to ~/.showtime/tokens.json
  4. Provider-specific acquisition:
       - NonInteractiveTokenProvider (DEFAULT): raises TokenProviderError
         directing the SE to the auth skill's paste-from-devtools flow.
         Never opens a browser or blocks on a handshake — safe in Cowork,
         CI, and any headless runtime.
       - BookmarkletTokenProvider (explicit opt-in): launches the localhost
         bookmarklet handshake. Opt in via SHOWTIME_INTERACTIVE_AUTH=1 or by
         constructing it directly.

Cached tokens carry an `expires` claim in their JWT payload; before returning
a cached token we check expiry with a small skew and treat expired tokens as
a cache miss (dropping them from the store).

Env-var slots (any may be set):
  - SPARE_SUPERADMIN_TOKEN — superAdmin scope
  - SPARE_USER_TOKEN_<orgId> — user scope for that specific org (orgId in env-safe form: dashes preserved, hex chars only)
  - SPARE_USER_TOKEN — fallback user token (used when orgId-specific isn't set)

Keychain slots:
  - showtime / superadmin
  - showtime / user-<orgId>
"""
from __future__ import annotations

import logging
import os
import re
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

try:
    import keyring  # type: ignore
except ImportError:  # pragma: no cover
    keyring = None  # type: ignore


KEYCHAIN_SERVICE = "showtime"
ENV_SUPERADMIN = "SPARE_SUPERADMIN_TOKEN"
ENV_USER_FALLBACK = "SPARE_USER_TOKEN"
# Legacy / single-token compatibility
ENV_LEGACY_SESSION = "SPARE_SESSION_TOKEN"
# Explicit opt-in for the interactive bookmarklet handshake
ENV_INTERACTIVE_AUTH = "SHOWTIME_INTERACTIVE_AUTH"

# Treat tokens expiring within this many seconds as already expired.
TOKEN_EXPIRY_SKEW_SECONDS = 60


def _env_user_key(org_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", org_id)
    return f"SPARE_USER_TOKEN_{safe}"


def _keychain_user_key(org_id: str) -> str:
    return f"user-{org_id}"


def _token_expired(token: str, skew_seconds: int = TOKEN_EXPIRY_SKEW_SECONDS) -> bool:
    """Best-effort expiry check on a cached JWT.

    Reads the `expires` claim Spare tokens carry (falling back to standard
    `exp`). Accepts unix seconds, unix milliseconds, or an ISO-8601 string.
    Unparseable or absent expiry means "not expired" — the API's 401 handling
    is the backstop.
    """
    try:
        from token_store import decode_jwt_payload
        payload = decode_jwt_payload(token)
    except Exception:  # noqa: BLE001
        return False
    if not payload:
        return False
    expires = payload.get("expires")
    if expires is None:
        expires = payload.get("exp")
    if expires is None:
        return False

    ts: Optional[float] = None
    if isinstance(expires, (int, float)):
        ts = float(expires)
        # Heuristic: values this large are milliseconds
        if ts > 1e12:
            ts = ts / 1000.0
    elif isinstance(expires, str):
        try:
            from datetime import datetime
            ts = datetime.fromisoformat(expires.replace("Z", "+00:00")).timestamp()
        except Exception:  # noqa: BLE001
            return False
    if ts is None:
        return False
    return time.time() >= ts - skew_seconds


class TokenProvider(ABC):
    """Provides scope-appropriate Spare bearer tokens."""

    @abstractmethod
    def get_superadmin_token(self) -> str:
        """Return a superAdmin-scope JWT for simcity / cross-org admin endpoints."""

    @abstractmethod
    def get_user_token(self, organization_id: str) -> str:
        """Return a user-scope JWT bound to the given organization."""

    @abstractmethod
    def invalidate(self, scope: Optional[str] = None) -> None:
        """Drop cached token(s).

        scope=None drops everything. scope='superadmin' drops just the
        superadmin slot. scope='user-<orgId>' drops one user-token slot.
        """


class _BaseProvider(TokenProvider):
    """Shared logic: env-var override, in-memory cache, keychain persistence.

    Concrete providers implement _acquire_bundle() to fetch fresh tokens
    when no cached version is available.
    """

    def __init__(self) -> None:
        self._cache: Dict[str, str] = {}
        # We only run the acquire flow once per process, then drop into cache.
        self._acquire_attempted: bool = False

    def get_superadmin_token(self) -> str:
        return self._get_token("superadmin")

    def get_user_token(self, organization_id: str) -> str:
        if not organization_id:
            raise ValueError("organization_id required for user-scope token")
        return self._get_token(f"user-{organization_id}")

    def invalidate(self, scope: Optional[str] = None) -> None:
        if scope is None:
            self._cache.clear()
            self._delete_all_keychain()
        else:
            self._cache.pop(scope, None)
            self._delete_keychain(scope)

    # --- core ---

    def _get_token(self, scope: str) -> str:
        # 1. Env var (explicit override — trusted as-is)
        env_val = self._read_env(scope)
        if env_val:
            return env_val

        # 2. Cache — expired tokens are a miss
        if scope in self._cache:
            cached = self._cache[scope]
            if _token_expired(cached):
                logger.info("cached token for %s is expired — treating as miss", scope)
                self.invalidate(scope)
            else:
                return cached

        # 3. Keychain / file store — expired tokens are a miss
        stored = self._read_keychain(scope)
        if stored:
            if _token_expired(stored):
                logger.info("stored token for %s is expired — treating as miss", scope)
                self._delete_keychain(scope)
            else:
                self._cache[scope] = stored
                return stored

        # 4. Acquire — only once per process
        if not self._acquire_attempted:
            self._acquire_attempted = True
            bundle = self._acquire_bundle()
            self._save_bundle(bundle)
            if scope in self._cache:
                return self._cache[scope]

        raise TokenProviderError(
            f"No token available for scope '{scope}'. "
            f"Set {self._env_var_for(scope)} or run the showtime auth skill "
            f"(paste-from-devtools) to capture fresh tokens."
        )

    def _read_env(self, scope: str) -> Optional[str]:
        if scope == "superadmin":
            return (os.environ.get(ENV_SUPERADMIN) or os.environ.get(ENV_LEGACY_SESSION) or "").strip() or None
        if scope.startswith("user-"):
            org_id = scope[5:]
            specific = os.environ.get(_env_user_key(org_id))
            if specific:
                return specific.strip()
            return (os.environ.get(ENV_USER_FALLBACK) or "").strip() or None
        return None

    def _env_var_for(self, scope: str) -> str:
        if scope == "superadmin":
            return ENV_SUPERADMIN
        if scope.startswith("user-"):
            return _env_user_key(scope[5:])
        return scope

    def _read_keychain(self, scope: str) -> Optional[str]:
        # Try keychain first, fall back to file store (works in Cowork sandbox
        # where keychain backends are unavailable).
        if keyring:
            try:
                val = keyring.get_password(KEYCHAIN_SERVICE, scope)
                if val:
                    return val
            except Exception as e:  # noqa: BLE001
                logger.debug("keychain read failed for %s: %s", scope, e)

        # File store fallback
        try:
            from token_store import load_bundle
            bundle = load_bundle()
            if scope == "superadmin":
                return bundle.get("superadmin")
            if scope.startswith("user-"):
                return (bundle.get("users") or {}).get(scope[5:])
        except Exception as e:  # noqa: BLE001
            logger.debug("token_store read failed for %s: %s", scope, e)
        return None

    def _write_keychain(self, scope: str, token: str) -> None:
        # Prefer the OS keychain. Only fall back to the plaintext file store
        # when the keychain is unavailable or the write fails — never keep a
        # duplicate plaintext copy alongside a successful keychain write.
        if keyring:
            try:
                keyring.set_password(KEYCHAIN_SERVICE, scope, token)
                return
            except Exception as e:  # noqa: BLE001
                logger.debug("keychain write failed for %s: %s", scope, e)

        try:
            from token_store import load_bundle, save_bundle
            bundle = load_bundle()
            if scope == "superadmin":
                bundle["superadmin"] = token
            elif scope.startswith("user-"):
                bundle.setdefault("users", {})[scope[5:]] = token
            save_bundle(bundle)
        except Exception as e:  # noqa: BLE001
            logger.debug("token_store write failed for %s: %s", scope, e)
            logger.warning("no working storage backend; token won't persist for %s", scope)

    def _delete_keychain(self, scope: str) -> None:
        if keyring:
            try:
                keyring.delete_password(KEYCHAIN_SERVICE, scope)
            except Exception:
                pass
        try:
            from token_store import load_bundle, save_bundle
            bundle = load_bundle()
            if scope == "superadmin":
                bundle["superadmin"] = None
            elif scope.startswith("user-"):
                (bundle.get("users") or {}).pop(scope[5:], None)
            save_bundle(bundle)
        except Exception:
            pass

    def _delete_all_keychain(self) -> None:
        # We don't enumerate keychain entries (most backends don't expose listing
        # cleanly). Caller should clear specific scopes when needed.
        for scope in list(self._cache.keys()):
            self._delete_keychain(scope)

    def _save_bundle(self, bundle: Dict[str, Any]) -> None:
        """Save what the acquire flow captured into cache + keychain."""
        sa = bundle.get("superadmin")
        if sa:
            self._cache["superadmin"] = sa
            self._write_keychain("superadmin", sa)

        for org_id, token in (bundle.get("users") or {}).items():
            scope = f"user-{org_id}"
            self._cache[scope] = token
            self._write_keychain(scope, token)

    # --- subclass hook ---

    @abstractmethod
    def _acquire_bundle(self) -> Dict[str, Any]:
        """Acquire a fresh token bundle. Returns:
            {"superadmin": str|None, "users": {orgId: token, ...}}
        """


class TokenProviderError(Exception):
    pass


class NonInteractiveTokenProvider(_BaseProvider):
    """DEFAULT provider: never launches a browser or blocks on a handshake.

    On cache miss (or after a 401 invalidates the cached token), raises
    TokenProviderError telling the SE to run the showtime auth skill's
    paste-from-devtools flow. This matches the auth SKILL.md doctrine
    (paste-first; bookmarklet is an explicit opt-in alternative) and is
    safe in Cowork's sandbox, CI, and headless runtimes where the
    bookmarklet's localhost handshake would hang for 90s and fail.
    """

    def _acquire_bundle(self) -> Dict[str, Any]:
        raise TokenProviderError(
            "No cached Spare tokens available. Run the showtime auth skill's "
            "paste-from-devtools flow: open https://platform.sparelabs.com, "
            "copy the Bearer token(s) from DevTools (Network tab > any /v1/ "
            "request > Authorization header) for both the Superadmin context "
            "and the target org, then paste them so token_store.ingest_paste() "
            "can persist them. (To opt in to the interactive bookmarklet "
            "handshake instead, set SHOWTIME_INTERACTIVE_AUTH=1 or construct "
            "BookmarkletTokenProvider directly.)"
        )


class BookmarkletTokenProvider(_BaseProvider):
    """Explicit OPT-IN provider: acquire tokens via the bookmarklet handshake.

    First call kicks off the auth bridge (browser opens install page, SE
    clicks bookmarklet on platform.sparelabs.com, bridge captures whatever
    tokens fly past during the 60s window). Result gets cached so subsequent
    runs skip the handshake entirely.

    NOT the default: the handshake auto-launches a browser and blocks on
    localhost networking, which fails in Cowork's sandbox and other headless
    environments. Opt in via SHOWTIME_INTERACTIVE_AUTH=1 or construct this
    class directly.
    """

    def _acquire_bundle(self) -> Dict[str, Any]:
        from auth_bridge import run_auth_bridge

        return run_auth_bridge()


class ChromeStorageTokenProvider(_BaseProvider):
    """Placeholder: read tokens directly from Chrome's local data store.

    Not implemented. The paste-from-devtools flow (default) and the
    bookmarklet handshake (opt-in) cover practical needs.
    """

    def _acquire_bundle(self) -> Dict[str, Any]:
        raise NotImplementedError(
            "ChromeStorageTokenProvider is a placeholder. "
            "Use the auth skill's paste flow or BookmarkletTokenProvider."
        )


def default_provider(interactive: Optional[bool] = None) -> TokenProvider:
    """Return the recommended provider.

    Default: NonInteractiveTokenProvider — reads env vars / keychain / file
    store, and on a miss raises TokenProviderError directing the SE to the
    auth skill's paste-from-devtools flow.

    Pass interactive=True (or set SHOWTIME_INTERACTIVE_AUTH=1) to opt in to
    the BookmarkletTokenProvider's localhost handshake instead.
    """
    if interactive is None:
        interactive = os.environ.get(ENV_INTERACTIVE_AUTH, "").strip() == "1"
    if interactive:
        return BookmarkletTokenProvider()
    return NonInteractiveTokenProvider()
