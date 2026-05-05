---
name: auth
description: Bootstrap or refresh authentication for the showtime plugin. Use when the user says "auth showtime", "log in to showtime", "refresh tokens", or when any other showtime skill fails because tokens are missing. Captures both Spare token types (superAdmin + per-org user) — by default via paste from browser devtools, since this works in any environment (terminal, Cowork). Bookmarklet handshake and Claude-in-Chrome agent capture are documented as optional alternatives.
---

# Showtime Auth

Capture both Spare session tokens the plugin needs:

- **superAdmin token** — used by `simcity_client` for `/v1/simcity/*` and `/v1/global/*`. Scoped to the SE's user across all orgs. JWT payload has `type: "superAdmin"`, no `organizationId`, never expires.
- **user token (per org)** — used by `org_client` for standard `/v1/*` resource endpoints (fleets, services, zones, etc.). Scoped to one specific org. JWT payload has `type: "user"` and `organizationId: "<that org's UUID>"`.

The Spare SPA holds and uses both simultaneously. Showtime needs both to operate.

## The default path: paste from devtools

This is the path that works **deterministically in every environment** — terminal Claude Code, Cowork, anywhere. No bookmarklet, no Claude-in-Chrome integration, no localhost networking. The user pastes one or two strings into chat; the plugin parses, classifies, and persists them.

### Step-by-step

1. **Tell the user what to do** in plain language:

   > "Showtime needs your Spare session tokens — one for cross-org admin and one for the target test-only org. Open `https://platform.sparelabs.com` in your browser, then:
   >
   > 1. Open DevTools (Cmd+Opt+I) → **Network** tab → filter Fetch/XHR → click any request to `api.uat.sparelabs.com`
   > 2. **Headers** panel → **Request Headers** → find `authorization: Bearer eyJ...` → copy the entire bearer string after `Bearer `
   > 3. Repeat for the OTHER context — switch to your target org via the org switcher dropdown, then grab a fresh bearer the same way
   > 4. Paste both into chat (one message, both tokens together is fine — I'll figure out which is which from the JWT payload)"

2. **Use AskUserQuestion to collect the paste.** A single question is enough since the parser handles both tokens in one blob:

   ```
   Question: "Paste your Spare bearer tokens — one for Spare Superadmin context, one for the target test-only org. Paste both at once if convenient."
   ```

3. **Run the parser** on whatever they pasted:

   ```python
   import sys
   sys.path.insert(0, '<plugin_root>/lib')
   from token_store import ingest_paste

   blob = "<whatever the user pasted>"
   result = ingest_paste(blob)
   #   result["added"]: list of {type, organizationId, expires} for each accepted token
   #   result["skipped"]: count of JWT-shaped strings that didn't classify (wrong type, etc.)
   #   result["store"]: full bundle now persisted to ~/.showtime/tokens.json
   ```

4. **Verify what got captured.** Tell the user clearly:

   > "Captured:
   > - superAdmin token (no expiry)
   > - user token for org `8b712919-81dc-4d6b-80bf-31049b7ef87f` (expires in 6 months)
   >
   > Tokens stored in `~/.showtime/tokens.json` (chmod 0600). Subsequent showtime invocations will use them automatically until they expire."

5. **If something's missing**, prompt for the specific gap. E.g., if only superAdmin came through:

   > "Got the superAdmin token. Still need a user-context token for the target org. Switch to it in your browser and paste a fresh bearer."

### Why this is the default

- **Universal**: works in terminal, Cowork, CI, any environment that has filesystem access for `~/.showtime/tokens.json`.
- **Deterministic**: no bookmarklet timeout race, no localhost networking that may or may not work between sandbox and host browser, no Claude-in-Chrome dependency.
- **Single-paste**: the parser handles one token, two tokens, or both inside a curl command / JSON snippet / surrounding noise. JWT regex finds them, payload decode classifies them.
- **Persistent enough**: tokens live until they expire (hours to months), then user pastes fresh ones. No per-invocation friction.

## Storage

Resolution order in `TokenProvider`:

1. **Env var override** (`SPARE_SUPERADMIN_TOKEN`, `SPARE_USER_TOKEN_<orgId>`, or legacy `SPARE_SESSION_TOKEN` → superadmin slot).
2. **In-memory cache** (within a single plugin invocation).
3. **OS keychain** (`showtime / superadmin`, `showtime / user-<orgId>`) — used in environments that have a working keyring backend (typically terminal Claude Code on macOS/Linux/Windows).
4. **File store** at `~/.showtime/tokens.json` (chmod 0600). Used as fallback when keychain is unavailable, e.g. in Cowork's sandbox.
5. **Fresh acquisition** — this skill kicks in via the paste flow above.

Writes go to both keychain (best-effort) and file (always-on), so any backend that reads the slot finds it.

## Optional alternative paths

If for some reason the paste flow doesn't work for a particular SE — or they specifically prefer a more automated experience — two alternatives exist:

### Bookmarklet handshake

The plugin generates a one-time install page (`~/.showtime/auth_setup.html`), opens it in the SE's browser, the SE drags the bookmarklet into their bookmark bar, then clicks it on `platform.sparelabs.com`. The bookmarklet captures both tokens via fetch/XHR interceptors and POSTs them to a localhost listener.

Caveats:
- Requires localhost networking between browser and plugin runtime. Works in terminal Claude Code; may not work in Cowork's sandbox.
- 60-second timeout race — if no API request fires during the capture window, the SE has to click again.

Run via:
```python
import sys
sys.path.insert(0, '<plugin_root>/lib')
from auth_bridge import run_auth_bridge
from token_store import merge_into_store
bundle = run_auth_bridge()  # blocks while bookmarklet handshake completes
merge_into_store(bundle)
```

### Agent-driven (Claude in Chrome)

When `mcp__Claude_in_Chrome__*` tools are available, the agent can drive the browser itself: navigate to platform, inject the same fetch/XHR interceptor JS, capture both tokens automatically. Same auth_bridge listener; just a different trigger.

Caveats:
- Requires Claude in Chrome integration to be set up and connected.
- Same localhost networking requirement as the bookmarklet path.

When `mcp__Claude_in_Chrome__*` tools are not available, **don't silently fall back to the bookmarklet** — fall back to the paste flow (the universally-working default).

## Errors and recovery

- **No tokens captured from paste** — check the JWT shape regex matched anything. If the user pasted something that doesn't contain `eyJ.*\.eyJ.*\..*`, ask them to re-grab from devtools.
- **Only superAdmin captured, no user token** — prompt for a user-context token specifically.
- **Token expired (401 from API)** — `SimcityClient`/`OrgClient` auto-invalidate the affected scope on 401. The next call hits this skill, which re-prompts for a fresh paste.
- **`~/.showtime/tokens.json` not writable** — file system or perms issue. The plugin still works in-memory for the current invocation but nothing persists. Tell the user.

## What this skill does NOT do

- Drive the SE's password/SSO login. If their session has expired in the browser, they need to log into platform.sparelabs.com themselves first, then re-paste.
- Validate token signatures. We trust JWT payloads enough to read `type` and `organizationId`; the API does the actual auth check on first use.
- Auto-refresh expired tokens. When a 401 comes back, we invalidate and re-prompt.
