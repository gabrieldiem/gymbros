"""An MCP server for AI agents (Claude, Codex, Gemini and others), at POST /api/mcp.

Streamable HTTP, stateless: each POST carries one JSON-RPC message and gets one JSON answer, so
there are no sessions or streams to keep in memory. The key goes in `Authorization: Bearer`, like
the REST agent API, and the tools are the same ones (routes/agent_tools.py).
"""

import json
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from dependencies import DB_SESSION, get_agent_tools, get_settings
from models.agent import AgentSteps, AgentWorkout, ExerciseKind
from routes.agent_tools import AgentTools
from routes.errors import error_code
from services.errors import DomainError
from settings import Settings

router = APIRouter(tags=["AI agents"])

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
INSTRUCTIONS = (
    "GYMBROS is a gym tracker where a crew of friends earns points for training. Call whoami "
    "first for today's date and the days a workout can be logged for. To log a workout described "
    "in words, find each exercise's id with search_exercises, show the member a preview_workout "
    "and log_workout once they confirm. Weights are total kg, bar included. Points are always "
    "worked out by the server."
)


class _Search(BaseModel):
    query: str | None = Field(
        default=None, max_length=60, description="Words to look for, e.g. 'bench' or 'sentadilla'."
    )
    kind: ExerciseKind | None = None


class _Climb(BaseModel):
    mode: Literal["all", "week"] = "all"


class _WorkoutId(BaseModel):
    workout_id: uuid.UUID = Field(description="An id from list_recent_workouts.")


class _Nothing(BaseModel):
    pass


Run = Callable[[AgentTools, Any], Awaitable[Any]]


async def _sync(value: Any) -> Any:
    return value


@dataclass(frozen=True, slots=True)
class Tool:
    """One MCP tool: its schema, whether it writes, and what it runs."""

    name: str
    description: str
    arguments: type[BaseModel]
    run: Run
    writes: bool = False
    destructive: bool = False


TOOLS = (
    Tool(
        "whoami",
        "Who this key acts as, their crew, today's date in the crew's time zone, the days a "
        "workout can be logged for, and whether this key can write.",
        _Nothing,
        lambda t, _: t.whoami(),
    ),
    Tool(
        "search_exercises",
        "Find exercises in the catalog by words in English or Spanish. Every exercise logged "
        "needs one of these ids, or 'custom' with a custom_name.",
        _Search,
        lambda t, a: _sync(t.exercises(a.query, a.kind)),
    ),
    Tool(
        "list_routines",
        "The built-in routines and their exercise ids.",
        _Nothing,
        lambda t, _: _sync(t.routines()),
    ),
    Tool(
        "get_stats",
        "The member's totals, personal records, recent workouts and place on the climb.",
        _Nothing,
        lambda t, _: t.stats(),
    ),
    Tool(
        "get_climb",
        "The crew's standings on ATUS Climb, all time or this week.",
        _Climb,
        lambda t, a: t.climb(a.mode),
    ),
    Tool(
        "list_recent_workouts",
        "The member's latest finished workouts, newest first, with every set.",
        _Nothing,
        lambda t, _: t.recent(),
    ),
    Tool(
        "get_workout",
        "One finished workout: its exercises, sets and the points it paid.",
        _WorkoutId,
        lambda t, a: t.workout(a.workout_id),
    ),
    Tool(
        "preview_workout",
        "What a workout would pay, without saving it (quests and badges it completes pay on "
        "top once logged). Show this to the member before logging.",
        AgentWorkout,
        lambda t, a: t.preview(a),
    ),
    Tool(
        "log_workout",
        "Save a workout the member has already done, for today or one of whoami's "
        "loggable_days. It's scored, posted to the crew's feed and counts for goals and quests "
        "like one logged in the app. Confirm with the member first: only delete_workout can take "
        "it back.",
        AgentWorkout,
        lambda t, a: t.log_workout(a),
        writes=True,
    ),
    Tool(
        "delete_workout",
        "Delete a workout logged by mistake, for up to 2 days after it was logged. Its points, "
        "feed post and PRs go, and quests or badges it earned go too if they're no longer "
        "reached. Confirm with the member first: it can't be undone.",
        _WorkoutId,
        lambda t, a: t.delete_workout(a.workout_id),
        writes=True,
        destructive=True,
    ),
    Tool(
        "log_steps",
        "Save the steps walked on a day, or in total over a few days. A day can only be "
        "logged once.",
        AgentSteps,
        lambda t, a: t.log_steps(a),
        writes=True,
    ),
)
_BY_NAME = {tool.name: tool for tool in TOOLS}


def _inline(schema: dict[str, Any]) -> dict[str, Any]:
    """The schema with every $ref replaced by its definition: some clients don't follow refs."""
    defs = schema.pop("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(defs[node["$ref"].split("/")[-1]])
            return {key: walk(value) for key, value in node.items()}
        if isinstance(node, list):
            return [walk(item) for item in node]
        return node

    return walk(schema)


def _describe(tool: Tool) -> dict[str, Any]:
    return {
        "name": tool.name,
        "description": tool.description,
        "inputSchema": _inline(tool.arguments.model_json_schema()),
        "annotations": {
            "readOnlyHint": not tool.writes,
            "destructiveHint": tool.destructive,
            "idempotentHint": not tool.writes,
            "openWorldHint": False,
        },
    }


def _plain(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def _result(value: Any, is_error: bool = False) -> dict[str, Any]:
    plain = _plain(value)
    structured = plain if isinstance(plain, dict) else {"items": plain}
    return {
        "content": [{"type": "text", "text": json.dumps(plain, ensure_ascii=False)}],
        "structuredContent": structured,
        "isError": is_error,
    }


async def _call(tools: AgentTools, session: AsyncSession, params: dict[str, Any]) -> dict:
    tool = _BY_NAME.get(str(params.get("name")))
    if tool is None:
        raise _RpcError(-32602, f"Unknown tool: {params.get('name')}")
    try:
        arguments = tool.arguments.model_validate(params.get("arguments") or {})
        return _result(await tool.run(tools, arguments))
    except ValidationError as error:
        return _result(
            {"error": "invalid_arguments", "details": error.errors(include_url=False)}, True
        )
    except DomainError as error:
        await session.rollback()
        code = error_code(error)
        if code is None:
            raise
        return _result({"error": code}, True)


class _RpcError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _initialize(params: dict[str, Any]) -> dict[str, Any]:
    asked = params.get("protocolVersion")
    return {
        "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": "gymbros", "title": "GYMBROS", "version": "1"},
        "instructions": INSTRUCTIONS,
    }


async def _answer(
    method: str, params: dict[str, Any], tools: AgentTools, session: AsyncSession
) -> dict[str, Any]:
    if method == "initialize":
        return _initialize(params)
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [_describe(tool) for tool in TOOLS]}
    if method == "tools/call":
        return await _call(tools, session, params)
    raise _RpcError(-32601, f"Method not found: {method}")


def _rpc_error(message_id: Any, code: int, text: str) -> JSONResponse:
    return JSONResponse(
        {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": text}}
    )


def _foreign_origin(request: Request, settings: Settings) -> bool:
    """A browser page from another site (DNS rebinding): agents send no Origin at all."""
    origin = request.headers.get("origin")
    if origin is None:
        return False
    own = urlsplit(settings.public_url)
    return origin.rstrip("/") != f"{own.scheme}://{own.netloc}"


@router.post("/mcp", responses={401: {}, 403: {}, 429: {}})
async def mcp(
    request: Request,
    tools: AgentTools = Depends(get_agent_tools),
    session: AsyncSession = DB_SESSION,
    settings: Settings = Depends(get_settings),
) -> Response:
    """MCP over Streamable HTTP (stateless, JSON answers). Add it to an agent with this URL and
    the header `Authorization: Bearer <your API key>`."""
    if _foreign_origin(request, settings):
        return JSONResponse({"detail": {"code": "forbidden_origin"}}, status.HTTP_403_FORBIDDEN)
    try:
        message = json.loads(await request.body())
    except ValueError:
        return _rpc_error(None, -32700, "Parse error")
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _rpc_error(None, -32600, "Send one JSON-RPC 2.0 message")
    if "id" not in message:  # A notification or a response: nothing to answer.
        return Response(status_code=status.HTTP_202_ACCEPTED)
    try:
        params = message.get("params") or {}
        result = await _answer(str(message.get("method")), params, tools, session)
    except _RpcError as error:
        return _rpc_error(message["id"], error.code, error.message)
    return JSONResponse({"jsonrpc": "2.0", "id": message["id"], "result": result})


@router.get("/mcp", include_in_schema=False)
async def mcp_stream() -> Response:
    """No server-sent stream: this server only answers what it's asked."""
    return Response(status_code=status.HTTP_405_METHOD_NOT_ALLOWED, headers={"Allow": "POST"})
