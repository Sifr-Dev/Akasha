"""A dependency-free MCP server over stdio JSON-RPC 2.0.

Implements just the surface needed for a knowledge server: ``initialize``,
``tools/list``, and ``tools/call`` for ``akasha_search``, ``akasha_read``, and
``akasha_answer``. Newline-delimited JSON on stdin/stdout, no SDK required.
"""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from .answer import DEFAULT_SUPPORT_THRESHOLD, answer_question
from .store import MODES, AkashaIndex
from .types import Filters

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "akasha"
SERVER_VERSION = "0.1.0"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

_FILTER_SCHEMA = {
    "type": "object",
    "properties": {
        "source": {"type": "string", "description": "Exact path or shell glob"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "date_from": {"type": "string", "description": "Inclusive YYYY-MM-DD"},
        "date_to": {"type": "string", "description": "Inclusive YYYY-MM-DD"},
    },
    "additionalProperties": False,
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "akasha_search",
        "description": (
            "Hybrid BM25 + hashed-dense chunk retrieval with reciprocal rank fusion. "
            "Returns ranked chunks with stable ids and exact character offsets."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1},
                "top_k": {"type": "integer", "minimum": 1, "maximum": 50, "default": 5},
                "mode": {"type": "string", "enum": list(MODES), "default": "hybrid"},
                "filters": _FILTER_SCHEMA,
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "akasha_read",
        "description": (
            "Read a chunk by chunk_id or a document body by doc_id. Character "
            "offsets match citations exactly."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "chunk_id": {"type": "string"},
                "doc_id": {"type": "string"},
                "start": {"type": "integer", "minimum": 0, "default": 0},
                "end": {"type": "integer", "minimum": 0},
                "max_chars": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 50000,
                    "default": 8000,
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "akasha_answer",
        "description": (
            "Extractive answer assembly with verbatim citations and a support "
            "score. Refuses with a machine-readable reason when support is "
            "insufficient."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "minLength": 1},
                "top_k": {"type": "integer", "minimum": 1, "maximum": 50, "default": 5},
                "threshold": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": DEFAULT_SUPPORT_THRESHOLD,
                },
                "mode": {"type": "string", "enum": list(MODES), "default": "hybrid"},
                "filters": _FILTER_SCHEMA,
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
]


class ToolError(ValueError):
    pass


def _text_result(payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return {
        "content": [{"type": "text", "text": text}],
        "structuredContent": payload,
        "isError": is_error,
    }


def _error_result(message: str) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": message}],
        "isError": True,
    }


def _require_query(arguments: dict[str, Any]) -> str:
    query = arguments.get("query")
    if not isinstance(query, str) or not query.strip():
        raise ToolError("query must be a non-empty string")
    return query


def _optional_int(
    arguments: dict[str, Any], name: str, default: int, minimum: int, maximum: int
) -> int:
    value = arguments.get(name, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError(f"{name} must be an integer")
    if not minimum <= value <= maximum:
        raise ToolError(f"{name} must be in [{minimum}, {maximum}]")
    return value


def _optional_mode(arguments: dict[str, Any]) -> str:
    mode = arguments.get("mode", "hybrid")
    if mode not in MODES:
        raise ToolError(f"mode must be one of {list(MODES)}")
    return mode


def _filters(arguments: dict[str, Any]) -> Filters:
    value = arguments.get("filters")
    if value is None:
        return Filters()
    if not isinstance(value, dict):
        raise ToolError("filters must be an object")
    try:
        return Filters.from_dict(value)
    except (TypeError, ValueError) as exc:
        raise ToolError(f"invalid filters: {exc}") from exc


def _call_search(index: AkashaIndex, arguments: dict[str, Any]) -> dict[str, Any]:
    query = _require_query(arguments)
    top_k = _optional_int(arguments, "top_k", 5, 1, 50)
    mode = _optional_mode(arguments)
    filters = _filters(arguments)
    hits = index.search(query, mode=mode, top_k=top_k, filters=filters)  # type: ignore[arg-type]
    return {
        "query": query,
        "mode": mode,
        "count": len(hits),
        "results": [hit.to_dict() for hit in hits],
    }


def _call_read(index: AkashaIndex, arguments: dict[str, Any]) -> dict[str, Any]:
    chunk_id = arguments.get("chunk_id")
    doc_id = arguments.get("doc_id")
    if bool(chunk_id) == bool(doc_id):
        raise ToolError("provide exactly one of chunk_id or doc_id")
    if chunk_id is not None:
        if not isinstance(chunk_id, str):
            raise ToolError("chunk_id must be a string")
        if set(arguments) - {"chunk_id"}:
            raise ToolError("chunk reads accept only chunk_id")
        return index.read_chunk(chunk_id)
    if not isinstance(doc_id, str):
        raise ToolError("doc_id must be a string")
    start = _optional_int(arguments, "start", 0, 0, 2**63 - 1)
    max_chars = _optional_int(arguments, "max_chars", 8000, 1, 50000)
    end = arguments.get("end")
    if end is not None and (isinstance(end, bool) or not isinstance(end, int)):
        raise ToolError("end must be an integer")
    return index.read_document(doc_id, start=start, end=end, max_chars=max_chars)


def _call_answer(index: AkashaIndex, arguments: dict[str, Any]) -> dict[str, Any]:
    query = _require_query(arguments)
    top_k = _optional_int(arguments, "top_k", 5, 1, 50)
    mode = _optional_mode(arguments)
    threshold = arguments.get("threshold", DEFAULT_SUPPORT_THRESHOLD)
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        raise ToolError("threshold must be a number")
    if not 0 <= float(threshold) <= 1:
        raise ToolError("threshold must be in [0, 1]")
    filters = _filters(arguments)
    result = answer_question(
        index,
        query,
        mode=mode,  # type: ignore[arg-type]
        top_k=top_k,
        threshold=float(threshold),
        filters=filters,
    )
    return result.to_dict()


def call_tool(index: AkashaIndex, name: str, arguments: Any) -> dict[str, Any]:
    if name not in {tool["name"] for tool in TOOLS}:
        raise KeyError(name)
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return _error_result("arguments must be an object")
    try:
        if name == "akasha_search":
            payload = _call_search(index, arguments)
        elif name == "akasha_read":
            payload = _call_read(index, arguments)
        else:
            payload = _call_answer(index, arguments)
    except KeyError as exc:
        return _error_result(str(exc))
    except (ToolError, ValueError) as exc:
        return _error_result(str(exc))
    return _text_result(payload)


class MCPServer:
    def __init__(self, index: AkashaIndex) -> None:
        self.index = index

    def handle(self, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return _rpc_error(None, INVALID_REQUEST, "request must be an object")
        request_id = message.get("id")
        is_notification = "id" not in message
        if message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            return (
                None
                if is_notification
                else _rpc_error(request_id, INVALID_REQUEST, "expected JSON-RPC 2.0 request")
            )
        method = message["method"]
        params = message.get("params") or {}

        if is_notification:
            return None
        if method == "initialize":
            return _rpc_result(
                request_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            )
        if method == "ping":
            return _rpc_result(request_id, {})
        if method == "tools/list":
            return _rpc_result(request_id, {"tools": TOOLS})
        if method == "tools/call":
            if not isinstance(params, dict):
                return _rpc_error(request_id, INVALID_PARAMS, "params must be an object")
            name = params.get("name")
            if not isinstance(name, str):
                return _rpc_error(request_id, INVALID_PARAMS, "tool name is required")
            try:
                result = call_tool(self.index, name, params.get("arguments"))
            except KeyError:
                return _rpc_error(request_id, INVALID_PARAMS, f"unknown tool: {name}")
            return _rpc_result(request_id, result)
        return _rpc_error(request_id, METHOD_NOT_FOUND, f"method not found: {method}")

    def handle_line(self, line: str) -> str | None:
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            return json.dumps(
                _rpc_error(None, PARSE_ERROR, f"parse error: {exc.msg}"),
                sort_keys=True,
            )
        response = self.handle(message)
        if response is None:
            return None
        return json.dumps(response, ensure_ascii=False, sort_keys=True)

    def serve(self, source: TextIO, sink: TextIO) -> None:
        for line in source:
            if not line.strip():
                continue
            response = self.handle_line(line)
            if response is not None:
                sink.write(response + "\n")
                sink.flush()


def _rpc_result(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _rpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def serve_stdio(index: AkashaIndex, source: TextIO | None = None) -> None:
    MCPServer(index).serve(source or sys.stdin, sys.stdout)
