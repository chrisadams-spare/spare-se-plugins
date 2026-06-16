#!/usr/bin/env node
// Populate specs/ from the sources declared in specs.config.json.
//
// Supported source types:
//   { "type": "github", "repo": "sparelabs/spare", "ref": "master", "path": "lib/.../X.oas.json" }
//       -> fetched via the GitHub Contents API. Private repos need a token in
//          GITHUB_TOKEN (or GH_TOKEN). Create one with `repo` (read) scope.
//   { "type": "url", "url": "https://.../X.oas.json" }
//       -> fetched directly.
//   { "type": "file", "path": "/abs/path/X.oas.json" }
//       -> copied from a local path.
//
// Usage:  GITHUB_TOKEN=ghp_xxx node scripts/fetch-specs.mjs [productName ...]
//         (no args = every enabled product that has a source)

import { readFileSync, writeFileSync, mkdirSync, copyFileSync } from "node:fs";
import { dirname, isAbsolute, join } from "node:path";
import { fileURLToPath } from "node:url";

const pluginDir = dirname(dirname(fileURLToPath(import.meta.url)));
const registry = JSON.parse(readFileSync(join(pluginDir, "specs.config.json"), "utf-8"));
const token = process.env.GITHUB_TOKEN || process.env.GH_TOKEN || "";
const only = process.argv.slice(2);

function abs(p) {
  return isAbsolute(p) ? p : join(pluginDir, p);
}

async function fetchGithub(src) {
  const base = `https://api.github.com/repos/${src.repo}`;
  const ref = encodeURIComponent(src.ref || "master");
  const headers = { Accept: "application/vnd.github+json", "User-Agent": "spare-platform-fetch-specs" };
  if (token) headers.Authorization = `Bearer ${token}`;

  // Step 1: contents metadata (includes sha; inlines content only when <= 1MB).
  const metaRes = await fetch(`${base}/contents/${src.path}?ref=${ref}`, { headers });
  if (!metaRes.ok) {
    const hint = metaRes.status === 404 && !token ? " (private repo? set GITHUB_TOKEN)" : "";
    throw new Error(`GitHub ${metaRes.status} for ${src.repo}/${src.path}${hint}`);
  }
  const meta = await metaRes.json();
  if (meta.content && meta.encoding === "base64") {
    return Buffer.from(meta.content, "base64").toString("utf-8");
  }

  // Step 2: large file (>1MB) — Contents API omits content, so use the Blobs API by sha.
  if (!meta.sha) throw new Error(`No content or sha returned for ${src.path}`);
  const blobRes = await fetch(`${base}/git/blobs/${meta.sha}`, { headers });
  if (!blobRes.ok) throw new Error(`GitHub blobs ${blobRes.status} for ${src.path}`);
  const blob = await blobRes.json();
  if (blob.encoding === "base64") return Buffer.from(blob.content, "base64").toString("utf-8");
  return blob.content;
}

async function fetchUrl(src) {
  const res = await fetch(src.url);
  if (!res.ok) throw new Error(`URL ${res.status} for ${src.url}`);
  return res.text();
}

async function getContent(src) {
  if (!src || !src.type) return null;
  if (src.type === "github") return fetchGithub(src);
  if (src.type === "url") return src.url ? fetchUrl(src) : null;
  if (src.type === "file") return src.path ? readFileSync(abs(src.path), "utf-8") : null;
  throw new Error(`Unknown source type: ${src.type}`);
}

let ok = 0;
let skipped = 0;
let failed = 0;

for (const entry of registry.specs) {
  if (only.length && !only.includes(entry.name)) continue;
  if (!only.length && entry.enabled === false) continue;

  const src = entry.source;
  if (!src || (src.type === "url" && !src.url)) {
    console.log(`- ${entry.name}: no source configured, skipping`);
    skipped++;
    continue;
  }

  try {
    const content = await getContent(src);
    if (content == null) {
      console.log(`- ${entry.name}: no source configured, skipping`);
      skipped++;
      continue;
    }
    // Validate + normalize JSON before writing.
    const parsed = JSON.parse(content);
    const out = abs(entry.file);
    mkdirSync(dirname(out), { recursive: true });
    writeFileSync(out, JSON.stringify(parsed));
    const paths = parsed.paths ? Object.keys(parsed.paths).length : 0;
    console.log(`✓ ${entry.name}: wrote ${entry.file} (${paths} paths)`);
    ok++;
  } catch (e) {
    console.error(`✗ ${entry.name}: ${e.message}`);
    failed++;
  }
}

console.log(`\nDone. ${ok} written, ${skipped} skipped, ${failed} failed.`);
process.exit(failed ? 1 : 0);
