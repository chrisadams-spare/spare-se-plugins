// Wires the registry + index + execution context together.
// Shared by index.js (MCP server) and scripts/selftest.mjs.

import { loadRegistry, loadSpecs, resolvePluginDir } from "./specRegistry.js";
import { buildIndex } from "./operationIndex.js";

const DEFAULT_BASE_URL = "https://api.uat.sparelabs.com";

export function initEngine({ requireApiKey = true } = {}) {
  const pluginDir = resolvePluginDir();
  const registry = loadRegistry(pluginDir);

  // Sanitize env values: treat blank OR an unexpanded "${VAR}" placeholder as unset.
  // (Some harnesses pass "${SPARE_API_BASE_URL}" literally when the var isn't defined.)
  const clean = (v) => {
    const s = String(v ?? "").trim();
    return !s || s.includes("${") ? "" : s;
  };

  let base = clean(process.env.SPARE_API_BASE_URL);
  if (base && !/^https?:\/\//i.test(base)) base = ""; // not a real URL → fall back
  const globalBaseUrl = (base || registry.defaultBaseUrl || DEFAULT_BASE_URL).replace(/\/+$/, "");

  const apiKeyRaw = clean(process.env.SPARE_API_KEY);
  const apiKey = apiKeyRaw.startsWith("Bearer ") ? apiKeyRaw.slice(7) : apiKeyRaw;

  // Optional master/superAdmin token, used only by admin-scoped specs (org enumeration,
  // simulations). Lets one session hold both a master credential and a per-org API key.
  const adminRaw = clean(process.env.SPARE_ADMIN_TOKEN);
  const adminToken = adminRaw.startsWith("Bearer ") ? adminRaw.slice(7) : adminRaw;
  if (requireApiKey && !apiKey) {
    throw new Error(
      "SPARE_API_KEY is not set. Export it in your environment (e.g. `export SPARE_API_KEY=spk_...`) and restart, " +
        "or set it in the plugin's MCP config. The key is read from the host environment.",
    );
  }

  const readOnly = clean(process.env.SPARE_MCP_READONLY).toLowerCase() === "true";

  const loaded = loadSpecs(registry, pluginDir, globalBaseUrl);
  const index = buildIndex(loaded);

  return {
    index,
    registry,
    loadedSpecs: loaded,
    ctx: { apiKey, adminToken, globalBaseUrl, readOnly },
  };
}
