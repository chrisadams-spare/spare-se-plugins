---
name: using-spare-mcp
description: Use this skill whenever interacting with Spare. Covers how to use the Spare Platform MCP connector, proper tool calling conventions, and critical rules for parameter formatting. Works across all Spare products (Core, Analytics, Engage, EAM, ...).
---

# Interacting with Spare via the MCP Connector

All interactions with Spare **must** go through the MCP connector (the Spare Platform MCP server). Do not call Spare APIs directly via HTTP, curl, or any other method. The MCP connector is the single interface for reading, creating, updating, and deleting Spare resources across every product (Core operations, Analytics, Engage eligibility, EAM, and more).

## Core Rules

### 1. Always Use the MCP

Every Spare operation — listing data, creating resources, updating configuration — goes through MCP tool calls. The three primary tools are:

| Tool | Purpose |
|------|---------|
| `endpoint_search` | Find available endpoints by keyword (across all products) |
| `endpoint_getDoc` | Get full documentation for a specific endpoint |
| `endpoint_callByOperationId` | Execute an API call against a specific endpoint |

### 2. Never Serialize JSON — Pass Real Objects

This is the single most important rule. When calling MCP tools, all parameters must be **actual JSON objects**, never stringified/serialized JSON.

**Correct** — `params` is a real object:
```
endpoint_callByOperationId with operationId: "LIST-riders"
params: { "query": { "limit": 5, "skip": 0 }, "path": {} }
```

**Wrong** — `params` is a serialized string:
```
endpoint_callByOperationId with operationId: "LIST-riders"
params: "{\"query\":{\"limit\":5,\"skip\":0},\"path\":{}}"
```

This applies at **every level**. If a property expects an object value, pass the object directly — do not stringify it (e.g. a GeoJSON `requestedPickupLocation` must be a real object, not a string).

### 3. Respect Parameter Types

Pass values using their **actual type**: numbers as numbers (`5`, not `"5"`), booleans as booleans (`true`, not `"true"`), arrays as arrays (`["GET","POST"]`, not `"GET,POST"`). Check the schema type for every parameter with `endpoint_getDoc`.

### 4. Recognize the Serialization Error

If you receive `No such tool available: ...`, you almost certainly serialized a JSON object into a string. Re-examine the call and make sure every parameter is a proper object.

## How to Use the MCP

### Finding Endpoints

```
endpoint_search with q: "riders"
```

`endpoint_search` schema:

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `q` | string | Yes | — | Search query |
| `methods` | string[] | No | — | Filter by HTTP methods, e.g. `["GET","POST"]` |
| `tags` | string[] | No | — | Filter by OpenAPI tags |
| `includeDeprecated` | boolean | No | false | Include deprecated endpoints |
| `limit` | number | No | 20 | Max results |
| `offset` | number | No | 0 | Results to skip |

Results include a `product` field (`core`, `analytics`, `engage`, ...) so you can tell which Spare product an endpoint belongs to.

### Reading Endpoint Documentation

```
endpoint_getDoc with operationId: "LIST-riders"
```

Returns parameters, body schema, responses, and the resolved URL template.

### Calling Endpoints

```
endpoint_callByOperationId with operationId: "<OPERATION-ID>"
params: { "query": { ... }, "path": { ... } }
body: { ... }
```

- `params` is an object with `query` and/or `path` sub-objects.
- `body` is the request payload for write operations.
- Both must be real objects, never serialized strings.

## Quick Reference

| Do | Don't |
|----|-------|
| Pass objects directly | Stringify/serialize objects |
| Numbers as numbers, booleans as booleans, arrays as arrays | Everything as strings |
| Use `endpoint_search` with `q:` | Guess parameter names |
| Use `endpoint_getDoc` before calling | Assume shapes/types |
| Use the MCP for all Spare interactions | Call APIs via curl/fetch directly |
