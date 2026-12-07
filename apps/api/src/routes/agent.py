"""The agent API: plain HTTP for AI agents and scripts, with a personal API key as a Bearer
token. The same things are offered as MCP tools at /api/mcp."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status

from dependencies import get_agent_tools
from models.agent import (
    AgentExercise,
    AgentPreview,
    AgentRoutine,
    AgentSteps,
    AgentStepsLogged,
    AgentWhoAmI,
    AgentWorkout,
    AgentWorkoutDeleted,
    ExerciseKind,
)
from models.climb import ClimbResponse
from models.compete import MeStatsResponse, WorkoutDetailResponse
from models.errors import error_responses
from models.workouts import FinishResponse, RecentWorkoutModel
from routes.agent_tools import AgentTools

router = APIRouter(prefix="/agent", tags=["AI agents"])
_READ = error_responses(401, 403, 429)
_WRITE = error_responses(401, 403, 404, 409, 422, 429)


@router.get("/me", response_model=AgentWhoAmI, responses=_READ)
async def whoami(tools: AgentTools = Depends(get_agent_tools)) -> AgentWhoAmI:
    """Who the key acts as, today in their crew and the days a workout can be logged for."""
    return await tools.whoami()


@router.get("/exercises", response_model=list[AgentExercise], responses=_READ)
async def search_exercises(
    q: str | None = Query(None, max_length=60, description="Words to look for, any language."),
    kind: ExerciseKind | None = None,
    tools: AgentTools = Depends(get_agent_tools),
) -> list[AgentExercise]:
    """The exercise catalog. Log with these ids."""
    return tools.exercises(q, kind)


@router.get("/routines", response_model=list[AgentRoutine], responses=_READ)
async def list_routines(tools: AgentTools = Depends(get_agent_tools)) -> list[AgentRoutine]:
    """The built-in routines."""
    return tools.routines()


@router.get("/stats", response_model=MeStatsResponse, responses=_READ)
async def get_stats(tools: AgentTools = Depends(get_agent_tools)) -> MeStatsResponse:
    """Totals, personal records, recent history and the member's place on the climb."""
    return await tools.stats()


@router.get("/climb", response_model=ClimbResponse, responses=_READ)
async def get_climb(
    mode: Literal["all", "week"] = "all", tools: AgentTools = Depends(get_agent_tools)
) -> ClimbResponse:
    """The crew's standings, all time or this week."""
    return await tools.climb(mode)


@router.get("/workouts", response_model=list[RecentWorkoutModel], responses=_READ)
async def list_recent_workouts(
    tools: AgentTools = Depends(get_agent_tools),
) -> list[RecentWorkoutModel]:
    """The latest finished workouts, newest first, with their sets."""
    return await tools.recent()


@router.get("/workouts/{workout_id}", response_model=WorkoutDetailResponse, responses=_WRITE)
async def get_workout(
    workout_id: uuid.UUID, tools: AgentTools = Depends(get_agent_tools)
) -> WorkoutDetailResponse:
    """One finished workout: what was done and what it paid."""
    return await tools.workout(workout_id)


@router.post("/workouts/preview", response_model=AgentPreview, responses=_WRITE)
async def preview_workout(
    body: AgentWorkout, tools: AgentTools = Depends(get_agent_tools)
) -> AgentPreview:
    """What a workout would pay, without saving it. Works with a read-only key."""
    return await tools.preview(body)


@router.post(
    "/workouts",
    status_code=status.HTTP_201_CREATED,
    response_model=FinishResponse,
    responses=_WRITE,
)
async def log_workout(
    body: AgentWorkout, tools: AgentTools = Depends(get_agent_tools)
) -> FinishResponse:
    """Save a workout that's already been done. Needs a key that can write."""
    return await tools.log_workout(body)


@router.delete("/workouts/{workout_id}", response_model=AgentWorkoutDeleted, responses=_WRITE)
async def delete_workout(
    workout_id: uuid.UUID, tools: AgentTools = Depends(get_agent_tools)
) -> AgentWorkoutDeleted:
    """Take back a workout logged by mistake, with its points, for 2 days after it was logged.
    Needs a key that can write."""
    return await tools.delete_workout(workout_id)


@router.post(
    "/steps", status_code=status.HTTP_201_CREATED, response_model=AgentStepsLogged, responses=_WRITE
)
async def log_steps(
    body: AgentSteps, tools: AgentTools = Depends(get_agent_tools)
) -> AgentStepsLogged:
    """Save steps for a day or a few days. Needs a key that can write."""
    return await tools.log_steps(body)
