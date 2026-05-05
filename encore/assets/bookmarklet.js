// Encore bookmarklet — clipboard-based DS tool token capture.
//
// Hooks fetch + XHR.setRequestHeader on ds-platform.int.sparelabs.ca, captures
// the next outgoing Authorization Bearer header, and writes it to the OS
// clipboard via navigator.clipboard.writeText(). The SE then switches to
// Cowork (or terminal claude) and pastes — encore's paste parser ingests the
// token.
//
// Why clipboard, not localhost POST: the localhost POST path doesn't bridge
// Cowork's sandbox network. Clipboard is the OS-level transport that works
// regardless of where the plugin runtime lives. Same pattern as showtime's
// v0.6+ bookmarklet.

(() => {
  let captured = false;
  const origFetch = window.fetch;
  const origSetRequestHeader = XMLHttpRequest.prototype.setRequestHeader;

  function restore() {
    window.fetch = origFetch;
    XMLHttpRequest.prototype.setRequestHeader = origSetRequestHeader;
  }

  function copyAndDone(token) {
    if (captured) return;
    captured = true;
    restore();

    const formatted = "Encore DS token: " + token;
    navigator.clipboard
      .writeText(formatted)
      .then(() => {
        alert(
          "Encore: token copied to clipboard. Switch to your encore chat and paste."
        );
      })
      .catch((e) => {
        alert(
          "Encore: clipboard write failed (" +
            e.message +
            "). Token: " +
            token.substring(0, 20) +
            "..."
        );
      });
  }

  function tryAuth(value) {
    if (typeof value !== "string" || !value.startsWith("Bearer ")) return;
    const token = value.substring(7);
    if (token.length < 30) return;
    copyAndDone(token);
  }

  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    if (!captured && name && name.toLowerCase() === "authorization") tryAuth(value);
    return origSetRequestHeader.apply(this, arguments);
  };

  window.fetch = function (input, init) {
    if (!captured) {
      let auth = null;
      const headers = (init && init.headers) || (input && input.headers);
      if (headers instanceof Headers) {
        auth = headers.get("authorization");
      } else if (headers && typeof headers === "object") {
        auth = headers.Authorization || headers.authorization;
      }
      if (auth) tryAuth(auth);
    }
    return origFetch.apply(this, arguments);
  };

  ["focus", "visibilitychange", "online"].forEach((evt) => {
    try {
      window.dispatchEvent(new Event(evt));
    } catch (e) {}
  });

  setTimeout(() => {
    if (!captured) {
      restore();
      alert(
        "Encore: no DS API request fired in 60 seconds. Click around on the page (run an ROI calculation, etc.) to trigger one, then click the bookmarklet again."
      );
    }
  }, 60000);
})();
