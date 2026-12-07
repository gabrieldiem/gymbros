"""What an API key can do, once, for both ways in: the REST routes in routes/agent.py and the MCP
tools in routes/mcp.py. It maps agent-friendly requests onto the same services the app uses, so
an agent can't do anything the member couldn't do in the app, and points are always the server's."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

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
from models.climb_mappers import to_climb_response
from models.compete import MeStatsResponse, WorkoutDetailResponse
from models.compete_mappers import to_me_stats, to_workout_detail
from models.workout_mappers import to_finish_response, to_recent_workout
from models.workouts import FinishResponse, LineItemModel, RecentWorkoutModel
from services.api_keys import AgentAccess, ApiKeyService
from services.catalog import Catalog, Exercise
from services.climb_service import ClimbService
from services.me_stats_service import MeStatsService
from services.member import Member
from services.steps_service import StepsService
from services.training_rules import LoggedSet
from services.workout_finisher import WorkoutFinisher
from services.workout_remover import WorkoutRemover
from services.workout_service import WorkoutService
from services.workout_types import ExerciseEntry, LoggedOffline

_KINDS: dict[str, ExerciseKind] = {
    "w": "weights",
    "bw": "bodyweight",
    "h": "hold",
    "c": "cardio",
    "s": "stretch",
    "x": "custom",
}
_DEFAULT_MINUTES = 60
_NAMES = {"es": "Entreno"}


def _kind(exercise: Exercise) -> ExerciseKind:
    return "sport" if exercise.is_timed else _KINDS.get(exercise.type, "weights")


def _matches(exercise: Exercise, query: str) -> bool:
    words = (exercise.id, exercise.name, exercise.group, *exercise.aliases_es)
    return all(any(part in word.lower() for word in words) for part in query.lower().split())


@dataclass(frozen=True, slots=True)
class AgentServices:
    """The services an agent request reaches."""

    workouts: WorkoutService
    finisher: WorkoutFinisher
    remover: WorkoutRemover
    stats: MeStatsService
    climb: ClimbService
    steps: StepsService
    catalog: Catalog
    weekly_target: int


@dataclass(frozen=True, slots=True)
class AgentTools:
    """Everything an API key can do, for one request."""

    access: AgentAccess
    member: Member
    services: AgentServices
    now: datetime

    async def whoami(self) -> AgentWhoAmI:
        """Who the key acts as, today in their crew, and the days they can log for."""
        user, crew = self.member.user, self.member.crew
        today = self.now.astimezone(ZoneInfo(crew.time_zone)).date()
        past = await self.services.workouts.past_days(self.member)
        return AgentWhoAmI(
            display_name=user.display_name,
            crew=crew.name,
            time_zone=crew.time_zone,
            language=user.language,
            today=today,
            loggable_days=[today, *(day.day for day in past)],
            weekly_target=self.services.weekly_target,
            key_name=self.access.key.name,
            can_write=self.access.key.can_write,
        )

    def exercises(self, query: str | None = None, kind: str | None = None) -> list[AgentExercise]:
        """The catalog, optionally filtered by words in the name, id, group or Spanish alias."""
        return [
            AgentExercise(
                id=e.id,
                name=e.name,
                kind=_kind(e),
                group=e.group,
                barbell=e.barbell,
                aliases_es=list(e.aliases_es),
            )
            for e in self.services.catalog.exercises
            if (not query or _matches(e, query)) and (not kind or _kind(e) == kind)
        ]

    def routines(self) -> list[AgentRoutine]:
        """The built-in routines."""
        return [
            AgentRoutine(id=r.id, name=r.name, exercise_ids=list(r.exercise_ids))
            for r in self.services.catalog.routines
        ]

    async def stats(self) -> MeStatsResponse:
        """Totals, personal records, recent history and the member's place on the climb."""
        return to_me_stats(await self.services.stats.stats(self.member))

    async def climb(self, mode: Literal["all", "week"] = "all") -> ClimbResponse:
        """The crew's standings."""
        return to_climb_response(await self.services.climb.view(self.member, mode, self.now))

    async def recent(self) -> list[RecentWorkoutModel]:
        """The latest finished workouts, with their sets."""
        return [to_recent_workout(r) for r in await self.services.workouts.recent(self.member)]

    async def workout(self, workout_id: uuid.UUID) -> WorkoutDetailResponse:
        """One finished workout: what was done and what it paid."""
        detail = await self.services.stats.workout_detail(self.member, workout_id)
        return to_workout_detail(detail)

    async def preview(self, workout: AgentWorkout) -> AgentPreview:
        """What a workout would pay, without saving it. Needs no write access."""
        score = await self.services.workouts.preview(
            self.member, self._entries(workout), self._day(workout)
        )
        return AgentPreview(
            total=score.total,
            line_items=[
                LineItemModel(key=i.key, vars=dict(i.vars), points=i.points)
                for i in score.line_items
            ],
        )

    async def log_workout(self, workout: AgentWorkout) -> FinishResponse:
        """Save a workout that's already been done, scored like any other."""
        ApiKeyService.require_write(self.access)
        performed_on = self._day(workout)
        self.services.workouts.check_day(self.member, performed_on)
        minutes = workout.duration_minutes or _DEFAULT_MINUTES
        logged = LoggedOffline(
            workout_id=uuid.uuid4(),
            routine_id=workout.routine_id,
            name=workout.name or self._default_name(workout.routine_id),
            gym=workout.gym,
            performed_on=performed_on,
            started_at=self.now - timedelta(minutes=minutes),
            finished_at=self.now,
            entries=self._entries(workout),
        )
        finished = await self.services.finisher.sync(self.member, logged)
        return to_finish_response(finished, self.services.weekly_target)

    async def delete_workout(self, workout_id: uuid.UUID) -> AgentWorkoutDeleted:
        """Take back a workout logged by mistake, with its points, while it can still be edited."""
        ApiKeyService.require_write(self.access)
        await self.services.remover.delete(self.member, workout_id)
        return AgentWorkoutDeleted(workout_id=workout_id)

    async def log_steps(self, steps: AgentSteps) -> AgentStepsLogged:
        """Save steps for a day or a few days, scored like any other."""
        ApiKeyService.require_write(self.access)
        entry = await self.services.steps.log(
            self.member, steps.start_date, steps.end_date or steps.start_date, steps.steps
        )
        return AgentStepsLogged(
            id=entry.id,
            start_date=entry.start_date,
            end_date=entry.end_date,
            steps=entry.steps,
            points=entry.points,
        )

    def _day(self, workout: AgentWorkout) -> date | None:
        """None for today, the way the app stores a workout of today."""
        today = self.now.astimezone(ZoneInfo(self.member.crew.time_zone)).date()
        return None if workout.performed_on in (None, today) else workout.performed_on

    def _default_name(self, routine_id: str | None) -> str:
        routine = self.services.catalog.routine(routine_id) if routine_id else None
        return routine.name if routine else _NAMES.get(self.member.user.language, "Workout")

    @staticmethod
    def _entries(workout: AgentWorkout) -> tuple[ExerciseEntry, ...]:
        return tuple(
            ExerciseEntry(
                e.exercise_id,
                tuple(
                    LoggedSet(
                        load_kg=s.weight_kg,
                        reps=s.reps,
                        minutes=s.minutes,
                        km=s.km,
                        bar_kg=s.bar_kg,
                        done=True,
                    )
                    for s in e.sets
                ),
                e.custom_name if e.exercise_id == "custom" else None,
            )
            for e in workout.exercises
        )
