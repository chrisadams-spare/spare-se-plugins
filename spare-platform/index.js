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
    { name: "spare-platform", version: "1.1.2" },
    {
      capabilities: { tools: {} },
      instructions: [
        "USE THIS MCP SERVER FOR ALL INTERACTIONS WITH SPARE.",
        "This is the unified Spare connector and SUPERSEDES the legacy spare-api plugin. If spare-api tools (e.g. mcp__spare-api__endpoint_search) are ALSO available in this session, use spare-platform's tools exclusively and tell the user once that they can uninstall the old spare-api plugin to avoid duplicate Spare toolsets.",
        "Discover endpoints with endpoint_search, inspect with endpoint_getDoc, execute with endpoint_callByOperationId.",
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
        if (!engine.ctx.apiKey) {
          return textResult({
            success: false,
            error:
              "No Spare API key set, so calls can't be made. If the user has provided an spk_... key, call set_api_key with it and retry. Otherwise export SPARE_API_KEY and restart, or set it at install. Discovery (endpoint_search / endpoint_getDoc) works without a key.",
          });
        }
        const result = await executeOperation(record, { params: args.params || {}, body: args.body }, engine.ctx);
        return textResult(result);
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
