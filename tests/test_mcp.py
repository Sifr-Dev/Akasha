from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from akasha.mcp import (
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    PARSE_ERROR,
    PROTOCOL_VERSION,
    MCPServer,
)
from akasha.store import AkashaIndex


def request(server: MCPServer, method: str, params=None, request_id=1):
    payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        payload["params"] = params
    return server.handle(payload)


def test_initialize_returns_protocol_and_capabilities(mini_index: AkashaIndex) -> None:
    response = request(MCPServer(mini_index), "initialize", {"protocolVersion": PROTOCOL_VERSION})
    assert response["jsonrpc"] == "2.0"
    result = response["result"]
    assert result["protocolVersion"] == PROTOCOL_VERSION
    assert result["capabilities"]["tools"]["listChanged"] is False
    assert result["serverInfo"]["name"] == "akasha"


def test_notifications_get_no_response(mini_index: AkashaIndex) -> None:
    server = MCPServer(mini_index)
    assert server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert server.handle({"jsonrpc": "2.0", "method": "unknown/notification"}) is None


def test_tools_list_exposes_three_tools(mini_index: AkashaIndex) -> None:
    response = request(MCPServer(mini_index), "tools/list")
    tools = response["result"]["tools"]
    assert [tool["name"] for tool in tools] == [
        "akasha_search",
        "akasha_read",
        "akasha_answer",
    ]
    for tool in tools:
        assert tool["inputSchema"]["type"] == "object"
        assert "description" in tool


def test_search_tool_call(mini_index: AkashaIndex) -> None:
    response = request(
        MCPServer(mini_index),
        "tools/call",
        {"name": "akasha_search", "arguments": {"query": "blue key", "top_k": 2}},
    )
    result = response["result"]
    assert result["isError"] is False
    payload = result["structuredContent"]
    assert payload["count"] == 2
    assert payload["results"][0]["doc_id"] == "alpha"
    assert json.loads(result["content"][0]["text"]) == payload


def test_read_tool_call_by_chunk_id(mini_index: AkashaIndex) -> None:
    server = MCPServer(mini_index)
    search = request(
        server,
        "tools/call",
        {"name": "akasha_search", "arguments": {"query": "blue key"}},
    )
    chunk_id = search["result"]["structuredContent"]["results"][0]["chunk_id"]
    response = request(
        server,
        "tools/call",
        {"name": "akasha_read", "arguments": {"chunk_id": chunk_id}},
    )
    payload = response["result"]["structuredContent"]
    assert payload["chunk_id"] == chunk_id
    assert "blue key" in payload["text"]


def test_read_tool_call_by_doc_id_slice(mini_index: AkashaIndex) -> None:
    response = request(
        MCPServer(mini_index),
        "tools/call",
        {"name": "akasha_read", "arguments": {"doc_id": "alpha", "start": 0, "end": 9}},
    )
    payload = response["result"]["structuredContent"]
    assert payload["text"] == mini_index.documents["alpha"].text[0:9]
    assert payload["char_end"] == 9


def test_answer_tool_call_returns_citation(mini_index: AkashaIndex) -> None:
    response = request(
        MCPServer(mini_index),
        "tools/call",
        {"name": "akasha_answer", "arguments": {"query": "What key does alpha use?"}},
    )
    payload = response["result"]["structuredContent"]
    assert payload["status"] == "answered"
    assert payload["citations"][0]["quote"] == payload["answer"]


def test_answer_tool_refusal_is_a_normal_result(mini_index: AkashaIndex) -> None:
    response = request(
        MCPServer(mini_index),
        "tools/call",
        {"name": "akasha_answer", "arguments": {"query": "quantum flux capacitor"}},
    )
    assert "error" not in response
    payload = response["result"]["structuredContent"]
    assert payload["status"] == "refused"
    assert payload["reason"]


def test_tool_errors_are_is_error_results(mini_index: AkashaIndex) -> None:
    server = MCPServer(mini_index)
    for arguments in (
        {"query": ""},
        {"query": "key", "top_k": 0},
        {"query": "key", "mode": "semantic"},
        {"query": "key", "filters": {"date_from": "nope"}},
    ):
        response = request(server, "tools/call", {"name": "akasha_answer", "arguments": arguments})
        assert response["result"]["isError"] is True


def test_unknown_chunk_is_is_error(mini_index: AkashaIndex) -> None:
    response = request(
        MCPServer(mini_index),
        "tools/call",
        {"name": "akasha_read", "arguments": {"chunk_id": "missing"}},
    )
    assert response["result"]["isError"] is True


def test_read_requires_exactly_one_identifier(mini_index: AkashaIndex) -> None:
    server = MCPServer(mini_index)
    for arguments in ({}, {"chunk_id": "a", "doc_id": "b"}):
        response = request(server, "tools/call", {"name": "akasha_read", "arguments": arguments})
        assert response["result"]["isError"] is True


def test_unknown_method_error(mini_index: AkashaIndex) -> None:
    response = request(MCPServer(mini_index), "resources/list")
    assert response["error"]["code"] == METHOD_NOT_FOUND


def test_unknown_tool_error(mini_index: AkashaIndex) -> None:
    response = request(MCPServer(mini_index), "tools/call", {"name": "nope", "arguments": {}})
    assert response["error"]["code"] == INVALID_PARAMS


def test_invalid_request_error(mini_index: AkashaIndex) -> None:
    response = MCPServer(mini_index).handle({"id": 1, "method": "ping"})
    assert response["error"]["code"] == INVALID_REQUEST


def test_parse_error(mini_index: AkashaIndex) -> None:
    line = MCPServer(mini_index).handle_line("{not json")
    payload = json.loads(line)
    assert payload["error"]["code"] == PARSE_ERROR
    assert payload["id"] is None


def test_ping(mini_index: AkashaIndex) -> None:
    assert request(MCPServer(mini_index), "ping")["result"] == {}


def test_stdio_roundtrip_over_a_subprocess(
    mini_index: AkashaIndex, tmp_path: Path, repo_root: Path
) -> None:
    index_path = tmp_path / "index.json"
    mini_index.save(index_path)
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "akasha_search", "arguments": {"query": "blue key"}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "akasha_answer", "arguments": {"query": "blue key"}},
        },
    ]
    payload = "\n".join(json.dumps(message) for message in messages) + "\n"
    environment = os.environ | {"PYTHONPATH": str(repo_root / "src")}
    completed = subprocess.run(
        [sys.executable, "-m", "akasha", "mcp", "--index", str(index_path)],
        input=payload,
        capture_output=True,
        text=True,
        timeout=60,
        env=environment,
        cwd=repo_root,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    assert len(lines) == 4
    responses = [json.loads(line) for line in lines]
    assert [response["id"] for response in responses] == [1, 2, 3, 4]
    assert responses[0]["result"]["serverInfo"]["name"] == "akasha"
    assert responses[2]["result"]["structuredContent"]["results"][0]["doc_id"] == "alpha"
    assert responses[3]["result"]["structuredContent"]["status"] == "answered"
