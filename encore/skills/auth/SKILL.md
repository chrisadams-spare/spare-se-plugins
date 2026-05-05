---
name: auth
description: Bootstrap or refresh authentication for the encore plugin (DS tool session token). Use when the user says "auth encore", "log in to encore", "refresh DS token", or when any other encore skill fails because the token is missing or expired. Captures the DS tool session bearer via paste-from-devtools (default) or the clipboard-bookmarklet alternative. Stores in OS keychain or ~/.encore/tokens.json.
---

# Encore Auth

Capture a DS tool session token. DS tool gates `/api/v1/*` endpoints with a session bearer issued after the user's Google OAuth login. We extract that bearer from the user's already-authenticated browser session.

## When to invoke

- First-ever run of any encore skill — no token cached.
- After a 401 from any DS endpoint — token expired.
- The SE explicitly says "auth encore", "log in", "refresh tokens".

## The default path: paste from devtools

Same architecture as showtime's auth, just for a different host.

1. **Tell the user what to do**:

   > "Encore needs your DS tool session token. Open `https://ds-platform.int.sparelabs.ca` in your browser, then:
   >
   > 1. Open DevTools (Cmd+Opt+I) -> **Network** tab -> filter Fetch/XHR -> click any request to `/api/v1/`
   > 2. **Headers** panel -> **Request Headers** -> find `authorization: Bearer ...` -> copy the entire bearer string after `Bearer `
   > 3. Paste it into chat"

2. **Use AskUserQuestion to collect the paste:**

   ```
   Question: "Paste your DS tool bearer token (the value after 'Bearer ' in any /api/v1/ request's Authorization header)."
   ```

3. **Run the parser**:

   ```python
   import sys
   sys.path.insert(0, '<plugin_root>/lib')
   from token_store import ingest_paste
   from token_provider import default_provider

   blob = "<whatever the user pasted>"
   result = ingest_paste(blob)
   if result["added"]:
       provider = default_provider()
       provider.save(result["store"]["ds"])
   ```

4. **Confirm to the user:**

   > "Got the DS tool token. Stored in `~/.encore/tokens.json`. Subsequent encore invocations will use it until DS expires it."

## Storage

- **Env override**: `ENCORE_DS_TOKEN`
- **Keychain**: `encore / ds-session`
- **File**: `~/.encore/tokens.json` with mode 0600

## Optional alternative: clipboard-bookmarklet

For SEs who prefer one click over devtools navigation: same approach as showtime — a bookmarklet on `ds-platform.int.sparelabs.ca` that captures the next outgoing `/api/v1/` Authorization header, decodes if it's a JWT, writes to clipboard, alerts user. SE switches to chat, hits Cmd+V. The bookmarklet asset is `assets/bookmarklet.js` and the install page generator is `assets/auth_setup.html`.

This isn't the v0.1 default — paste from devtools is. The bookmarklet is documented for SEs who want the polish; build it on demand.

## Errors and recovery

- **No token captured from paste** — the regex didn't find a JWT or long opaque string. Ask the SE to re-grab from devtools.
- **Token works for some endpoints but not others** — DS tool may use different auth scopes for different routes; treat that as a real bug and surface the specific 401 to the SE.
- **Token expired (401 from any /api/v1/ call)** — DSClient catches the 401, invalidates the cache, the next call re-prompts via this skill.

## What this skill does NOT do

- Drive the Google OAuth login flow itself. If the SE's session has expired in the browser, they need to log into ds-platform.int.sparelabs.ca themselves first, then re-paste.
- Validate the token. We trust the paste at face value; the API validates on first use.
