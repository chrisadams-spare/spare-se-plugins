// Loads the spec registry (specs.config.json) and the OpenAPI documents it points at.
// Each "spec" entry maps a Spare product (Core, Analytics, Engage, ...) to an OpenAPI file.
// Adding a new product later = add one entry here, drop its spec in specs/, set enabled:true.

import { readFileSync, existsSync } from "node:fs";
import { dirname, isAbsolute, join } from "node:path";
import { fileURLToPath } from "node:url";

const log = (...a) => console.error("[spare-platform:registry]", ...a);

/** Normalize a base path: trailing slashes removed; a bare "/" or empty becomes "". */
function normBasePath(p) {
  if (!p || p === "/") return "";
  return p.replace(/\/+$/, "");
}

/**
 * Derive the path prefix shared by a spec's operations from its server URL.
 * Some specs use a server like ".../v1" with paths like "/riders" (basePath "/v1");
 * others use a bare origin with paths that already embed "/v1/eam/..." (basePath "").
 * We honor whatever the spec's server URL says so both join correctly.
 */
function deriveBasePath(entry, doc) {
  if (entry.basePath !== undefined) return normBasePath(entry.basePath);
  const url = doc?.servers?.[0]?.url;
  if (url) {
    try {
      return normBasePath(new URL(url).pathname);
    } catch {
      if (url.startsWith("/")) return normBasePath(url); // bare path like "/v1"
    }
  }
  return "/v1";
}

export function resolvePluginDir() {
  return dirname(dirname(fileURLToPath(import.meta.url)));
}

export function loadRegistry(pluginDir) {
  const configPath = join(pluginDir, "specs.config.json");
  if (!existsSync(configPath)) {
    throw new Error(`Missing specs.config.json at ${configPath}`);
  }
  const registry = JSON.parse(readFileSync(configPath, "utf-8"));
  registry.specs = Array.isArray(registry.specs) ? registry.specs : [];
  return registry;
}

/**
 * Load every enabled spec. Missing files are warned-and-skipped so the server
 * always boots (e.g. before `npm run fetch-specs` has populated specs/).
 * Returns: [{ name, title, doc, basePath, baseUrl }]
 */
export function loadSpecs(registry, pluginDir, globalBaseUrl) {
  const loaded = [];
  for (const entry of registry.specs) {
    if (entry.enabled === false) {
      log(`skip "${entry.name}" (disabled)`);
      continue;
    }
    const candidates = [entry.file, entry.fallbackFile].filter(Boolean);
    let docPath = null;
    for (const c of candidates) {
      const abs = isAbsolute(c) ? c : join(pluginDir, c);
      if (existsSync(abs)) {
        docPath = abs;
        break;
      }
    }
    if (!docPath) {
      log(
        `WARN "${entry.name}" enabled but no spec file found (looked for: ${candidates.join(
          ", "
        )}). Run "npm run fetch-specs" or drop the file in specs/. Skipping.`
      );
      continue;
    }
    let doc;
    try {
      doc = JSON.parse(readFileSync(docPath, "utf-8"));
    } catch (e) {
      log(`WARN failed to parse ${docPath}: ${e.message}. Skipping "${entry.name}".`);
      continue;
    }
    loaded.push({
      name: entry.name,
      title: entry.title || entry.name,
      doc,
      basePath: deriveBasePath(entry, doc),
      // Per-spec origin override (e.g. a product on another host); else the global origin.
      baseUrl: (entry.baseUrl || globalBaseUrl).replace(/\/+$/, ""),
      // Which credential authenticates this spec: "admin" (master/superAdmin token) for
      // master-org actions (org enumeration, simulations), else "org" (per-org API key).
      auth: entry.auth || "org",
    });
    log(`loaded "${entry.name}" from ${docPath}`);
  }
  return loaded;
}
