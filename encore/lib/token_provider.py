"""DS tool session-token provider for encore.

Single-token model (DS tool uses one session per user, not multi-scope like
Spare's SimCity API). Resolution order:

  1. ENCORE_DS_TOKEN env var
  2. In-memory cache
  3. OS keychain (encore / ds-session)
  4. File store at ~/.encore/tokens.json
  5. Fresh acquisition (paste flow via the auth skill)
"""
from __future__ import annotations

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

try:
    import keyring  # type: ignore
except ImportError:
    keyring = None  # type: ignore


KEYCHAIN_SERVICE = "encore"
KEYCHAIN_USER = "ds-session"
ENV_OVERRIDE = "ENCORE_DS_TOKEN"


class TokenProviderError(Exception):
    pass


class DSTokenProvider:
    def __init__(self) -> None:
        self._cached: Optional[str] = None

    def get_token(self) -> str:
        env = os.environ.get(ENV_OVERRIDE)
        if env:
            return env.strip()

        if self._cached:
            return self._cached

        # Keychain
        if keyring:
            try:
                stored = keyring.get_password(KEYCHAIN_SERVICE, KEYCHAIN_USER)
                if stored:
                    self._cached = stored
                    return stored
            except Exception as e:  # noqa: BLE001
                logger.debug("encore keychain read failed: %s", e)

        # File store fallback
        try:
            from token_store import load_bundle
            ds_token = (load_bundle() or {}).get("ds")
            if ds_token:
                self._cached = ds_token
                return ds_token
        except Exception as e:  # noqa: BLE001
            logger.debug("encore token_store read failed: %s", e)

        raise TokenProviderError(
            "No DS session token available. Run encore's auth skill to capture one."
        )

    def invalidate(self) -> None:
        self._cached = None
        if keyring:
            try:
                keyring.delete_password(KEYCHAIN_SERVICE, KEYCHAIN_USER)
            except Exception:
                pass
        try:
            from token_store import load_bundle, save_bundle
            bundle = load_bundle()
            bundle["ds"] = None
            save_bundle(bundle)
        except Exception:
            pass

    def save(self, token: str) -> None:
        self._cached = token
        if keyring:
            try:
                keyring.set_password(KEYCHAIN_SERVICE, KEYCHAIN_USER, token)
            except Exception as e:  # noqa: BLE001
                logger.debug("encore keychain write failed: %s", e)
        try:
            from token_store import merge_into_store
            merge_into_store({"ds": token})
        except Exception:
            pass


def default_provider() -> DSTokenProvider:
    return DSTokenProvider()
