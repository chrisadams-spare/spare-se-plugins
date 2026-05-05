"""Token-acquisition abstraction for the Spare API surfaces — v0.3 (multi-token).

The Spare SPA uses two simultaneous session tokens:

  - superAdmin token: cross-org admin scope. Used for /v1/simcity/* and /v1/global/*.
  - user token: scoped to one organization. Used for standard /v1/* org-resource
    endpoints in that org. Each org needs its own user token.

Showtime's plugin needs both. simcity_client uses the superAdmin token,
org_client uses the user token scoped to the target org.

TokenProvider abstracts the source of these tokens. Resolution order per slot:

  1. Env-var override
  2. In-memory cache
  3. OS keychain (macOS Keychain / Linux Secret Service / Windows DPAPI)
  4. Provider-specific acquisition (bookmarklet handshake, future: agent-driven)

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


def _env_user_key(org_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", org_id)
    return f"SPARE_USER_TOKEN_{safe}"


def _keychain_user_key(org_id: str) -> str:
    return f"user-{org_id}"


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
        # 1. Env var
        env_val = self._read_env(scope)
        if env_val:
            return env_val

        # 2. Cache
        if scope in self._cache:
            return self._cache[scope]

        # 3. Keychain
        stored = self._read_keychain(scope)
        if stored:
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
            f"Set {self._env_var_for(scope)} or run showtime auth."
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
        # Try keychain (best storage); also write to file store as a safety net
        # so subsequent runs find the token regardless of which backend works.
        wrote_anywhere = False
        if keyring:
            try:
                keyring.set_password(KEYCHAIN_SERVICE, scope, token)
                wrote_anywhere = True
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
            wrote_anywhere = True
        except Exception as e:  # noqa: BLE001
            logger.debug("token_store write failed for %s: %s", scope, e)

        if not wrote_anywhere:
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
        """Save what the bridge captured into cache + keychain."""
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


class BookmarkletTokenProvider(_BaseProvider):
    """v0.3 default: acquire tokens via the bookmarklet handshake.

    First call kicks off the auth bridge (browser opens install page, SE
    clicks bookmarklet on platform.sparelabs.com, bridge captures whatever
    tokens fly past during the 60s window). Result gets cached in keychain
    so subsequent runs skip the handshake entirely.
    """

    def _acquire_bundle(self) -> Dict[str, Any]:
        from auth_bridge import run_auth_bridge

        return run_auth_bridge()


class ChromeStorageTokenProvider(_BaseProvider):
    """v0.5 placeholder: read tokens directly from Chrome's local data store.

    Not implemented yet. The bookmarklet handshake (v0.3) and the agent-
    driven capture (v0.4 — auth skill orchestrates Claude in Chrome) cover
    practical needs.
    """

    def _acquire_bundle(self) -> Dict[str, Any]:
        raise NotImplementedError(
            "ChromeStorageTokenProvider is a placeholder. "
            "Use BookmarkletTokenProvider or run the auth skill."
        )


def default_provider() -> TokenProvider:
    """Return the recommended provider. Today: bookmarklet handshake."""
    return BookmarkletTokenProvider()
