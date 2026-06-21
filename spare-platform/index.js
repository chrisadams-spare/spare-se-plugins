#!/usr/bin/env node
// Spare Platform MCP server.
// A self-contained OpenAPI->MCP server that loads every configured Spare spec
// (Core, Analytics, Recurring Jobs, Engage, EAM, and future products) and exposes
// the same three meta-tools as Spare's official gateway, so existing skills work
// unchanged:
//   - endpoint_search             discover endpoints by keyword
//   - endpoint_getDoc             full schema for one operationId
//   - endpoint_callByOperationId  execute a call against the live API

import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { ListToolsRequestSchema, CallToolRequestSchema } from "@modelcontextprotocol/sdk/types.js";

import { initEngine } from "./src/engine.js";
import { searchEndpoints, getDoc, getRecord } from "./src/operationIndex.js";
import { executeOperation } from "./src/httpExecutor.js";
import { expandItems, runBatch } from "./src/batch.js";

const log = (...a) => console.error("[spare-platform]", ...a);

const TOOLS = [
  {
    name: "set_api_key",
    description:
      "Set the Spare API key for this session. Call this immediately when the user pastes or provides an `spk_...` key in chat. The key is held in memory only for the running server (never written to disk or logged), and every subsequent endpoint_callByOperationId uses it. Overrides any key from the environment.",
    inputSchema: {
      type: "object",
      properties: {
        apiKey: { type: "string", description: "The Spare API key (spk_...). A leading 'Bearer ' is optional." },
      },
      required: ["apiKey"],
    },
  },
  {
    name: "set_admin_token",
    description:
      "Set the Spare MASTER/superAdmin token for this session, used only for admin-scoped operations (organization enumeration, simulations). Held in memory only. Use alongside set_api_key (per-org key) so one session can do master-org actions AND per-org content.",
    inputSchema: {
      type: "object",
      properties: {
        token: { type: "string", description: "The Spare superAdmin/master session token (JWT). A leading 'Bearer ' is optional." },
      },
      required: ["token"],
    },
  },
  {
    name: "endpoint_search",
    description:
      "Find Spare API endpoints by keyword across all loaded products (Core, Analytics, Engage, EAM, ...). Returns operationIds you can then inspect with endpoint_getDoc or call with endpoint_callByOperationId.",
    inputSchema: {
      type: "object",
      properties: {
        q: { type: "string", description: "Search query for endpoints (keyword, resource name, etc.)" },
        methods: { type: "array", items: { type: "string" }, description: 'Filter by HTTP methods, e.g. ["GET","POST"]' },
        tags: { type: "array", items: { type: "string" }, description: "Filter by OpenAPI tags" },
        includeDeprecated: { type: "boolean", description: "Include deprecated endpoints (default false)" },
        limit: { type: "number", description: "Max results (default 20)" },
        offset: { type: "number", description: "Results to skip (default 0)" },
      },
      required: ["q"],
    },
  },
  {
    name: "endpoint_getDoc",
    description:
      "Get full documentation for one endpoint by operationId: parameters, request body schema, responses, and the resolved URL template.",
    inputSchema: {
      type: "object",
      properties: { operationId: { type: "string", description: "Operation ID from the OpenAPI spec" } },
      required: ["operationId"],
    },
  },
  {
    name: "endpoint_callByOperationId",
    description:
      "Execute an API call by operationId. Pass params as REAL objects (never serialized strings): params.query and params.path for parameters, and body for the request payload.",
    inputSchema: {
      type: "object",
      properties: {
        operationId: { type: "string", description: "Operation ID to call" },
        params: {
          type: "object",
          properties: { query: { type: "object" }, path: { type: "object" } },
          description: "Query and path parameters as objects",
        },
        body: { type: "object", description: "Request body for POST/PUT/PATCH" },
      },
      required: ["operationId"],
    },
  },
  {
    name: "endpoint_batchCall",
    description:
      "Bulk-execute ONE operationId across many records in a single tool call, server-side, with a bounded concurrency pool. USE THIS instead of calling endpoint_callByOperationId in a loop for batch create / update / delete / archive of riders, drivers, vehicles, duties (shifts), requests, assets, cases, etc. Provide EITHER `items` (explicit array of per-record { params, body }) OR `count` + `body` (repeat a template; string values support tokens {{i}}, {{n}}, {{uuid}}, {{randInt:a:b}}, {{pick:a|b|c}}). Returns a compact summary (counts, created ids, sample errors); set returnBodies:true for full results. Respects read-only mode. For very large jobs (>~1000) call this in chunks.",
    inputSchema: {
      type: "object",
      properties: {
        operationId: { type: "string", description: "The operationId to run for every record (e.g. POST-requests, DELETE-rider)" },
        items: {
          type: "array",
          description: "Explicit per-record list. Each item is { params?: {query,path}, body? }. Wins over count/body.",
          items: { type: "object" },
        },
        count: { type: "number", description: "Repeat the `body`/`params` template this many times (alternative to items)." },
        body: { type: "object", description: "Body template used with count, or shared body. Supports {{i}}/{{n}}/{{uuid}}/{{randInt:a:b}}/{{pick:a|b|c}} tokens in string values." },
        params: { type: "object", description: "Params template ({query,path}) used with count." },
        concurrency: { type: "number", description: "Parallel requests (default 10, max 25)." },
        continueOnError: { type: "boolean", description: "Keep going after failures (default true)." },
        returnBodies: { type: "boolean", description: "Return full per-record bodies instead of just ids (default false)." },
      },
      required: ["operationId"],
    },
  },
];

function textResult(obj) {
  return { content: [{ type: "text", text: JSON.stringify(obj, null, 2) }], structuredContent: obj };
}

async function main() {
  // Always boot so the connector comes online. Discovery (endpoint_search / endpoint_getDoc)
  // needs no key; endpoint_callByOperationId checks for the key and errors clearly if absent.
  const engine = initEngine({ requireApiKey: false });
  log(
    `ready: ${engine.index.byId.size} operations, base ${engine.ctx.globalBaseUrl}${
      engine.ctx.readOnly ? " (READ-ONLY)" : ""
    }`
  );

  const server = new Server(
    { name: "spare-platform", version: "1.9.0" },
    {
      capabilities: { tools: {} },
      instructions: [
        "USE THIS MCP SERVER FOR ALL INTERACTIONS WITH SPARE.",
        "This is the unified Spare connector and SUPERSEDES the legacy spare-api plugin. If spare-api tools (e.g. mcp__spare-api__endpoint_search) are ALSO available in this session, use spare-platform's tools exclusively and tell the user once that they can uninstall the old spare-api plugin to avoid duplicate Spare toolsets.",
        "Discover endpoints with endpoint_search, inspect with endpoint_getDoc, execute with endpoint_callByOperationId.",
        "For bulk work (creating/updating/deleting/archiving many riders, requests, vehicles, duties, assets, cases, etc.), use endpoint_batchCall ONCE per operationId — never loop endpoint_callByOperationId. Pass `count`+`body` (with {{i}}/{{uuid}}/{{randInt:a:b}}/{{pick:a|b|c}} tokens) or an explicit `items` array; chunk jobs over ~1000.",
        "If the user pastes or provides a Spare API key (spk_...) in chat, call set_api_key with it before making any endpoint_callByOperationId calls.",
        "WHEN CALLING A TOOL USE PROPER JSON OBJECTS. DO NOT PASS PARAMS AS AN ESCAPED JSON STRING. DO NOT SERIALIZE OBJECTS.",
        "Respect parameter types: numbers as numbers, booleans as booleans, arrays as arrays.",
      ].join("\n\n"),
    }
  );

  server.setRequestHandler(ListToolsRequestSchema, async () => ({ tools: TOOLS }));

  server.setRequestHandler(CallToolRequestSchema, async (req) => {
    const { name, arguments: args = {} } = req.params;
    try {
      if (name === "set_api_key") {
        let k = String(args.apiKey ?? "").trim();
        if (k.startsWith("Bearer ")) k = k.slice(7);
        if (!k) return textResult({ success: false, error: '"apiKey" is required' });
        engine.ctx.apiKey = k;
        return textResult({
          success: true,
          message: "Spare API key set for this session. Calls are now enabled. Stored in memory only — not written to disk or logged.",
          keyHint: `${k.slice(0, 4)}…(${k.length} chars)`,
          baseUrl: engine.ctx.globalBaseUrl,
        });
      }
      if (name === "set_admin_token") {
        let t = String(args.token ?? "").trim();
        if (t.startsWith("Bearer ")) t = t.slice(7);
        if (!t) return textResult({ success: false, error: '"token" is required' });
        engine.ctx.adminToken = t;
        return textResult({
          success: true,
          message: "Spare master/superAdmin token set for this session (used for admin-scoped specs only — org enumeration, simulations). Stored in memory only — not written to disk or logged.",
          tokenHint: `${t.slice(0, 4)}…(${t.length} chars)`,
        });
      }
      if (name === "endpoint_search") {
        if (!args.q || typeof args.q !== "string") throw new Error('"q" (string) is required');
        return textResult(searchEndpoints(engine.index, args));
      }
      if (name === "endpoint_getDoc") {
        if (!args.operationId) throw new Error('"operationId" is required');
        const doc = getDoc(engine.index, args.operationId);
        if (!doc) {
          return textResult({ error: `Operation not found: ${args.operationId}`, hint: "Use endpoint_search to find valid operationIds." });
        }
        return textResult(doc);
      }
      if (name === "endpoint_callByOperationId") {
        if (!args.operationId) throw new Error('"operationId" is required');
        const record = getRecord(engine.index, args.operationId);
        if (!record) {
          return textResult({ success: false, error: `Operation not found: ${args.operationId}`, hint: "Use endpoint_search to find valid operationIds." });
        }
        const effectiveKey = (record.auth === "admin" && engine.ctx.adminToken) ? engine.ctx.adminToken : engine.ctx.apiKey;
        if (!effectiveKey) {
          return textResult({
            success: false,
            error:
              "No Spare credential set for this call. For org content, provide an spk_... org key via set_api_key. For master-org actions (organizations, simulations), provide a superAdmin token via set_admin_token. (Env equivalents: SPARE_API_KEY, SPARE_ADMIN_TOKEN.) Discovery (endpoint_search / endpoint_getDoc) works without a key.",
          });
        }
        const result = await executeOperation(record, { params: args.params || {}, body: args.body }, engine.ctx);
        return textResult(result);
      }
      if (name === "endpoint_batchCall") {
        if (!args.operationId) throw new Error('"operationId" is required');
        const record = getRecord(engine.index, args.operationId);
        if (!record) {
          return textResult({ success: false, error: `Operation not found: ${args.operationId}`, hint: "Use endpoint_search to find valid operationIds." });
        }
        const batchKey = (record.auth === "admin" && engine.ctx.adminToken) ? engine.ctx.adminToken : engine.ctx.apiKey;
        if (!batchKey) {
          return textResult({
            success: false,
            error:
              "No Spare credential set for this batch. For org content provide an spk_... org key via set_api_key; for master-org actions provide a superAdmin token via set_admin_token.",
          });
        }
        const items = expandItems(args);
        if (!items.length) {
          return textResult({ success: false, error: "Provide either `items` (non-empty array) or `count` (>0) with a `body`/`params` template." });
        }
        const summary = await runBatch(record, items, engine.ctx, {
          concurrency: args.concurrency,
          continueOnError: args.continueOnError,
          returnBodies: args.returnBodies,
        });
        return textResult({ success: summary.failed === 0, ...summary });
      }
      throw new Error(`Unknown tool: ${name}`);
    } catch (e) {
      return { content: [{ type: "text", text: JSON.stringify({ success: false, error: e.message }) }], isError: true };
    }
  });

  await server.connect(new StdioServerTransport());
  log("stdio transport connected");
}

main().catch((e) => {
  log("Fatal:", e.message);
  process.exit(1);
});
