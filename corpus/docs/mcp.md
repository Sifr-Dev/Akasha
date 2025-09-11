---
title: MCP Server
tags: mcp, protocol, json-rpc
date: 2025-01-06
---

# MCP Server

`akasha mcp` serves the Model Context Protocol over stdin and stdout using
newline-delimited JSON-RPC 2.0. It implements `initialize`, `tools/list`, and
`tools/call`, plus a `ping` method for health checks. No MCP SDK is required.

The MCP server exposes three tools. `akasha_search` returns ranked chunks with
offsets and metadata. `akasha_read` returns a chunk by chunk id or a document
slice by document id. `akasha_answer` returns a cited answer or a refusal with a
reason.

Protocol errors use standard JSON-RPC codes: -32700 for parse errors, -32601 for
unknown methods, and -32602 for invalid parameters or unknown tools. Tool-level
failures, such as an unknown chunk id or a malformed filter, are returned as a
normal result with `isError` set to true.

Logs must go to stderr, never stdout. Anything written to stdout that is not a
JSON-RPC response corrupts the transport. The server reads until end of input
and keeps no state between requests other than the loaded index.

The transport is line-oriented: one complete JSON object per line, in both
directions. A client should send `initialize`, then the initialized
notification, then any number of tool calls. Notifications never receive a
response, even when the method is unknown.
