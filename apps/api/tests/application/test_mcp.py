"""The MCP server at /api/mcp: JSON-RPC over HTTP with an API key, the same tools as the agent API."""

from routes.mcp import TOOLS
from tests.application.agent_helpers import BENCH, accept_terms, bearer, make_key


async def agent_key(client, **overrides) -> dict[str, str]:
    await accept_terms(client)
    return bearer((await make_key(client, **overrides))["token"])


async def rpc(client, headers, method, params=None, message_id=1):
    body = {"jsonrpc": "2.0", "id": message_id, "method": method, "params": params or {}}
    response = await client.post("/api/mcp", json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def call(client, headers, name, arguments=None):
    reply = await rpc(client, headers, "tools/call", {"name": name, "arguments": arguments or {}})
    return reply["result"]


async def test_it_needs_a_key(client, member):
    await accept_terms(client)
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
    assert (await client.post("/api/mcp", json=body)).status_code == 401


async def test_initialize_agrees_a_protocol_version(client, member):
    headers = await agent_key(client)
    asked = {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t"}}
    result = (await rpc(client, headers, "initialize", asked))["result"]
    assert result["protocolVersion"] == "2025-03-26"
    assert result["serverInfo"]["name"] == "gymbros"
    assert "tools" in result["capabilities"]
    unknown = await rpc(client, headers, "initialize", {"protocolVersion": "1999-01-01"})
    assert unknown["result"]["protocolVersion"] == "2025-06-18"


async def test_notifications_get_no_answer(client, member):
    headers = await agent_key(client)
    body = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    response = await client.post("/api/mcp", json=body, headers=headers)
    assert response.status_code == 202
    assert response.content == b""


async def test_tools_are_listed_with_self_contained_schemas(client, member):
    headers = await agent_key(client)
    tools = (await rpc(client, headers, "tools/list"))["result"]["tools"]
    assert [t["name"] for t in tools] == [t.name for t in TOOLS]
    log = next(t for t in tools if t["name"] == "log_workout")
    assert log["annotations"]["readOnlyHint"] is False
    assert "$ref" not in str(log["inputSchema"]) and "$defs" not in log["inputSchema"]
    assert "exercises" in log["inputSchema"]["required"]
    delete = next(t for t in tools if t["name"] == "delete_workout")
    assert delete["annotations"]["destructiveHint"] is True
    assert log["annotations"]["destructiveHint"] is False


async def test_a_workout_is_previewed_then_logged(client, member):
    headers = await agent_key(client)
    found = await call(client, headers, "search_exercises", {"query": "bench"})
    assert "bench" in [e["id"] for e in found["structuredContent"]["items"]]
    preview = await call(client, headers, "preview_workout", {"exercises": [BENCH]})
    assert preview["isError"] is False and preview["structuredContent"]["total"] > 0
    logged = await call(client, headers, "log_workout", {"exercises": [BENCH]})
    assert logged["isError"] is False
    assert logged["content"][0]["type"] == "text"
    recent = await call(client, headers, "list_recent_workouts")
    workout_id = recent["structuredContent"]["items"][0]["id"]
    detail = await call(client, headers, "get_workout", {"workout_id": workout_id})
    assert detail["isError"] is False


async def test_a_read_only_key_gets_a_tool_error_and_nothing_is_saved(client, member):
    headers = await agent_key(client, can_write=False)
    result = await call(client, headers, "log_workout", {"exercises": [BENCH]})
    assert result["isError"] is True
    assert result["structuredContent"] == {"error": "api_key_read_only"}
    recent = await call(client, headers, "list_recent_workouts")
    assert recent["structuredContent"]["items"] == []


async def test_bad_arguments_are_a_tool_error_the_agent_can_fix(client, member):
    headers = await agent_key(client)
    result = await call(client, headers, "log_workout", {"exercises": []})
    assert result["isError"] is True
    assert result["structuredContent"]["error"] == "invalid_arguments"


async def test_reads_work_through_tools(client, member):
    headers = await agent_key(client)
    for name, arguments in (
        ("whoami", {}),
        ("list_routines", {}),
        ("get_stats", {}),
        ("get_climb", {"mode": "week"}),
    ):
        result = await call(client, headers, name, arguments)
        assert result["isError"] is False, name


async def test_protocol_errors(client, member):
    headers = await agent_key(client)
    assert (await rpc(client, headers, "resources/list"))["error"]["code"] == -32601
    unknown = await rpc(client, headers, "tools/call", {"name": "drop_tables"})
    assert unknown["error"]["code"] == -32602
    bad = await client.post("/api/mcp", content=b"{not json", headers=headers)
    assert bad.json()["error"]["code"] == -32700
    batch = await client.post("/api/mcp", json=[{"jsonrpc": "2.0"}], headers=headers)
    assert batch.json()["error"]["code"] == -32600
    assert (await rpc(client, headers, "ping"))["result"] == {}


async def test_a_page_from_another_site_is_refused(client, member):
    headers = {**await agent_key(client), "Origin": "https://evil.example"}
    body = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    assert (await client.post("/api/mcp", json=body, headers=headers)).status_code == 403


async def test_there_is_no_stream_to_open(client, member):
    headers = await agent_key(client)
    assert (await client.get("/api/mcp", headers=headers)).status_code == 405
