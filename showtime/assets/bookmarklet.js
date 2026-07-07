// Bookmarklet source — v0.4 (multi-token capture, per-run handshake secret).
//
// The auth_setup.html template inlines a minified version of this with
// {{PORT}} and {{SECRET}} replaced at runtime. Keep this file as the
// readable reference.
//
// Why multi-token capture exists:
//
//   The Spare SPA uses two different session tokens simultaneously:
//
//   1. superAdmin token (no organizationId in payload, expires=null)
//      Used for cross-org admin endpoints: /v1/simcity/*, /v1/global/*
//
//   2. user token (organizationId set, real expiry)
//      Used for org-scoped endpoints: /v1/fleets, /v1/services, /v1/zones, etc.
//
//   The SPA's HTTP client picks the right token per endpoint. Showtime's
//   plugin needs both — simcity_client uses the superAdmin token,
//   org_client uses the user token scoped to the target org.
//
//   Earlier bookmarklet versions captured "a token" and the plugin used it
//   for everything — which produced 403s on org-scoped reads when the
//   captured token was superAdmin-typed (or vice versa).
//
// Strategy:
//
//   1. Hook fetch + XHR.setRequestHeader to see all outbound Authorization
//      headers
//   2. For each captured Bearer header, decode the JWT payload to read
//      `type` and `organizationId`
//   3. POST a structured JSON body to localhost: {token, type, organizationId, expires}
//      at /auth/<SECRET> — the per-run secret embedded in the bookmarklet URL
//   4. Keep capturing across the 60-second window — the SPA fires both
//      token types within seconds of each other under normal use
//   5. The plugin's auth_bridge collects them into a structured dict
//
// Safety:
//   - Captures only Authorization Bearer values matching strict JWT regex
//   - Posts only to 127.0.0.1, and only with this run's one-time secret;
//     the bridge rejects POSTs to any other path and only allows the
//     platform.sparelabs.com origin (no wildcard CORS)
//   - JWT decode is purely local (atob), nothing transmitted to remote
//   - Originals restored after timeout
//   - One-time use per click; close tab if not in use

(() => {
  const PORT = 0; // {{PORT}} replaced at runtime by auth_bridge
  const SECRET = ""; // {{SECRET}} replaced at runtime by auth_bridge — one-time handshake secret

  const seen = new Set();   // tokens we've already POSTed
  let captureCount = 0;
  let timeoutHandle = null;

  const origFetch = window.fetch;
  const origSetRequestHeader = XMLHttpRequest.prototype.setRequestHeader;

  const JWT_RE = /^eyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;

  function restore() {
    window.fetch = origFetch;
    XMLHttpRequest.prototype.setRequestHeader = origSetRequestHeader;
  }

  function decodeJWT(token) {
    try {
      const payloadB64 = token.split(".")[1];
      // JWT uses URL-safe base64 (- and _ instead of + and /)
      const padded = payloadB64.replace(/-/g, "+").replace(/_/g, "/");
      return JSON.parse(atob(padded));
    } catch (e) {
      return null;
    }
  }

  function send(token) {
    if (seen.has(token)) return;
    seen.add(token);

    const decoded = decodeJWT(token);
    if (!decoded) return;

    captureCount += 1;

    fetch("http://127.0.0.1:" + PORT + "/auth/" + SECRET, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: token,
        type: decoded.type,
        organizationId: decoded.organizationId || null,
        expires: decoded.expires || null,
      }),
    }).catch(() => {
      // Localhost unreachable — plugin probably stopped listening.
      // Surface this in the final summary.
    });
  }

  function tryAuth(value) {
    if (typeof value !== "string" || !value.startsWith("Bearer ")) return;
    const token = value.substring(7);
    if (JWT_RE.test(token)) send(token);
  }

  // Hook XHR — covers axios and other XHR-based clients
  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    if (name && name.toLowerCase() === "authorization") tryAuth(value);
    return origSetRequestHeader.apply(this, arguments);
  };

  // Hook fetch — covers native fetch and fetch-based clients
  window.fetch = function (input, init) {
    let auth = null;
    const headers = (init && init.headers) || (input && input.headers);
    if (headers instanceof Headers) {
      auth = headers.get("authorization");
    } else if (headers && typeof headers === "object") {
      auth = headers.Authorization || headers.authorization;
    }
    if (auth) tryAuth(auth);
    return origFetch.apply(this, arguments);
  };

  // Try to wake the SPA so it fires API requests soon
  ["focus", "visibilitychange", "online"].forEach((evt) => {
    try {
      window.dispatchEvent(new Event(evt));
    } catch (e) {}
  });

  // 60-second capture window — long enough that the SPA's polling and
  // refresh cycles fire both token types
  timeoutHandle = setTimeout(() => {
    restore();
    if (captureCount === 0) {
      alert(
        "Showtime: no auth headers captured in 60 seconds.\n\n" +
          "If the page is idle, click somewhere to trigger an API call, " +
          "then click the bookmarklet again."
      );
    } else {
      alert(
        "Showtime: captured " +
          captureCount +
          " token(s). Return to your terminal — the plugin handled the rest."
      );
    }
  }, 60000);
})();
