// Wires the registry + index + execution context together.
// Shared by index.js (MCP server) and scripts/selftest.mjs.

import { loadRegistry, loadSpecs, resolvePluginDir } from "./specRegistry.js";
import { buildIndex } from "./operationIndex.js";

const DEFAULT_BASE_URL = "https://api.uat.sparelabs.com";

export function initEngine({ requireApiKey = true } = {}) {
  const pluginDir = resolvePluginDir();
  const registry = loadRegistry(pluginDir);

  const globalBaseUrl = (
    process.env.SPARE_API_BASE_URL ||
    registry.defaultBaseUrl ||
    DEFAULT_BASE_URL
  ).replace(/\/+$/, "");

  const apiKeyRaw = process.env.SPARE_API_KEY || "";
  const apiKey = apiKeyRaw.startsWith("Bearer ") ? apiKeyRaw.slice(7) : apiKeyRaw;
  if (requireApiKey && !apiKey) {
    throw new Error("SPARE_API_KEY environment variable is required");
  }

  const readOnly = String(process.env.SPARE_MCP_READONLY || "").toLowerCase() === "true";

  const loaded = loadSpecs(registry, pluginDir, globalBaseUrl);
  const index = buildIndex(loaded);

  return {
    index,
    registry,
    loadedSpecs: loaded,
    ctx: { apiKey, globalBaseUrl, readOnly },
  };
}
