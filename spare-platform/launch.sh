#!/bin/sh
# spare-platform launcher.
#
# GUI apps (Cowork / Claude Desktop) spawn MCP servers with a minimal PATH that
# often omits Homebrew, nvm, fnm, volta, asdf, etc. A bare `node` command can then
# fail to resolve even when Node is installed — the server never starts and the app
# reports "can't find the connector" with no logs. This script finds a Node runtime
# across the usual locations and execs the server with it, so launch no longer
# depends on the spawner's PATH.

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

find_node() {
  # 1) Whatever is on PATH (covers the Cowork VM and well-configured shells).
  if command -v node >/dev/null 2>&1; then command -v node; return; fi
  # 2) Common fixed install locations.
  for n in /opt/homebrew/bin/node /usr/local/bin/node /usr/bin/node "$HOME/.volta/bin/node"; do
    [ -x "$n" ] && { printf '%s\n' "$n"; return; }
  done
  # 3) Version-managed installs (last match wins → newest).
  _found=""
  for d in "$HOME"/.nvm/versions/node/*/bin \
           "$HOME"/.asdf/installs/nodejs/*/bin \
           "$HOME"/.local/state/fnm_multishells/*/bin; do
    [ -x "$d/node" ] && _found="$d/node"
  done
  [ -n "$_found" ] && printf '%s\n' "$_found"
}

NODE="$(find_node)"
if [ -z "$NODE" ]; then
  echo "spare-platform: could not locate a Node.js runtime (>=18). Install Node — the official macOS .pkg from nodejs.org puts it where the app can find it — then reopen the plugin." >&2
  exit 1
fi

exec "$NODE" "$ROOT/index.js"
