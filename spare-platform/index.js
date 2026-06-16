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
  const engine = initEngine({ requireApiKey: true });
  log(
    `ready: ${engine.index.byId.size} operations, base ${engine.ctx.globalBaseUrl}${
      engine.ctx.readOnly ? " (READ-ONLY)" : ""
    }`
  );

  const server = new Server(
    { name: "spare-platform", version: "1.0.0" },
    {
      capabilities: { tools: {} },
      instructions: [
        "USE THIS MCP SERVER FOR ALL INTERACTIONS WITH SPARE.",
        "Discover endpoints with endpoint_search, inspect with endpoint_getDoc, execute with endpoint_callByOperationId.",
        "WHEN CALLING A TOOL USE PROPER JSON OBJECTS. DO NOT PASS PARAMS AS AN ESCAPED JSON STRING. DO NOT SERIALIZE OBJECTS.",
        "Respect parameter types: numbers as numbers, booleans as booleans, arrays as arrays.",
      ].join("\n\n"),
    }
  );

  server.setRequestHandler(ListToolsRequestSchema, async () => ({ tools: TOOLS }));

  server.setRequestHandler(CallToolRequestSchema, async (req) => {
    const { name, arguments: args = {} } = req.params;
    try {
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
