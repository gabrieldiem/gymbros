"""In-progress workouts: start (with overload pre-fill), save the logger state, discard, view."""

import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from db.repositories.gym_repository import GymRepository
from db.repositories.workout_repository import WorkoutRepository
from db.tables.workout import Workout
from services.activity_service import ActivityService
from services.catalog import Catalog, Exercise
from services.errors import (
    UnknownExercise,
    UnknownRoutine,
    WorkoutAlreadyActive,
    WorkoutAlreadyFinished,
    WorkoutDateOutOfRange,
    WorkoutNotFound,
)
from services.member import Member
from services.repeat_workout import recent_workouts, repeated_entries
from services.scoring_service import score_workout
from services.scoring_context import ScoringContextBuilder
from services.scoring_types import ScoreResult, ScoringRules
from services.weekly_events import WeeklyEvent
from services.training_rules import (
    DEFAULT_IDLE_AFTER,
    LoggedSet,
    is_idle,
    local_noon,
    overload,
    past_days,
    performed_at,
)
from services.workout_mapping import to_entries, to_logged_set, to_rows, to_workout_log
from services.workout_types import (
    ExerciseEntry,
    ExerciseView,
    PastDay,
    RecentWorkout,
    WorkoutStateChanges,
    WorkoutTemplateView,
    WorkoutView,
)

DEFAULT_SETS = 3
RECENT_LIMIT = 4
# How many finished workouts to look through for that many different ones.
RECENT_WINDOW = 5
STRETCH_ROUTINE = "stretch"


class WorkoutService:
    """Owns the lifecycle of a workout before it is finished."""

    def __init__(
        self,
        workouts: WorkoutRepository,
        context: ScoringContextBuilder,
        catalog: Catalog,
        rules: ScoringRules,
        now: Callable[[], datetime],
        activity: ActivityService | None = None,
        past_workout_days: int = 7,
        gyms: GymRepository | None = None,
        idle_after: timedelta = DEFAULT_IDLE_AFTER,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._workouts = workouts
        self._context = context
        self._catalog = catalog
        self._rules = rules
        self._now = now
        self._activity = activity
        self._past_workout_days = past_workout_days
        self._gyms = gyms
        self._idle_after = idle_after

    async def start(
        self,
        member: Member,
        routine_id: str | None,
        name: str | None,
        performed_on: date | None = None,
        gym: str | None = None,
        repeat_from: uuid.UUID | None = None,
    ) -> WorkoutView:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        """Start a workout from a routine (pre-filled to beat last time), from one of your finished
        workouts (`repeat_from`, its sets as they were, already logged), or empty.

        With `performed_on`, this logs a past day instead: nothing is happening now, so the crew
        isn't told and the routine is pre-filled with what you did last time, as it was.
        """
        self._check_past_day(member, performed_on)
        if await self._workouts.get_active(member.user.id) is not None:
            raise WorkoutAlreadyActive(str(member.user.id))
        if repeat_from is not None:
            source = await self._finished(member, repeat_from)
            routine_id, name = source.routine_id, name or source.name
            entries = repeated_entries(source, self._exercise)
        else:
            exercise_ids = self._routine_exercises(routine_id)
            entries = await self._prefilled(member, exercise_ids, performed_on)
        workout = Workout(
            user_id=member.user.id,
            crew_id=member.crew.id,
            routine_id=routine_id,
            name=(name or self._routine_name(routine_id)).strip(),
            performed_on=performed_on,
            started_at=self._now(),
            last_active_at=self._now(),
            sets=to_rows(entries),
        )
        await self.set_gym(member, workout, gym)
        view = await self.view(member, await self._workouts.add(workout))
        if self._activity is not None and performed_on is None and routine_id != STRETCH_ROUTINE:
            await self._activity.workout_started(member)
        return view

    async def recent(self, member: Member, limit: int = RECENT_LIMIT) -> tuple[RecentWorkout, ...]:
        """Your latest workouts to repeat, one per set of exercises, newest first."""
        window = await self._workouts.recent_finished(member.user.id, limit * RECENT_WINDOW)
        return tuple(
            replace(recent, repeat=repeated_entries(recent.workout, self._exercise))
            for recent in recent_workouts(window, limit)
        )

    async def _finished(self, member: Member, workout_id: uuid.UUID) -> Workout:
        workout = await self._workouts.get(workout_id)
        if workout is None or workout.user_id != member.user.id or workout.finished_at is None:
            raise WorkoutNotFound(str(workout_id))
        return workout

    async def templates(self, member: Member) -> tuple[WorkoutTemplateView, ...]:
        """Every routine as it would start now, so a phone can start one with no signal."""
        templates = []
        for routine in self._catalog.routines:
            entries = await self._prefilled(member, list(routine.exercise_ids), None)
            previous = await self._workouts.last_sets(member.user.id, list(routine.exercise_ids))
            templates.append(
                WorkoutTemplateView(
                    routine.id,
                    routine.name,
                    tuple(
                        ExerciseView(
                            exercise_id=entry.exercise_id,
                            sets=entry.sets,
                            previous_sets=tuple(
                                to_logged_set(r) for r in previous.get(entry.exercise_id, [])
                            ),
                        )
                        for entry in entries
                    ),
                )
            )
        return tuple(templates)

    async def past_days(self, member: Member) -> tuple[PastDay, ...]:
        """The days a forgotten workout can be logged for, and what's already logged on each."""
        zone = member.crew.time_zone
        days = past_days(self._now(), zone, self._past_workout_days)
        if not days:
            return ()
        since = local_noon(days[-1], zone) - timedelta(days=1)
        finished = await self._workouts.finished_since(member.user.id, since)
        counts = Counter(moment.astimezone(ZoneInfo(zone)).date() for moment in finished)
        return tuple(PastDay(day, counts[day]) for day in days)

    def check_day(self, member: Member, performed_on: date | None) -> None:
        """Today (None) or one of the past days a workout can still be logged for."""
        self._check_past_day(member, performed_on)

    async def preview(
        self, member: Member, entries: tuple[ExerciseEntry, ...], performed_on: date | None
    ) -> ScoreResult:
        """What these exercises would pay if they were finished now, without storing anything."""
        self._check_past_day(member, performed_on)
        for entry in entries:
            if self._catalog.exercise(entry.exercise_id) is None:
                raise UnknownExercise(entry.exercise_id)
        draft = Workout(
            id=uuid.uuid4(),
            user_id=member.user.id,
            crew_id=member.crew.id,
            name="",
            started_at=self._now(),
            performed_on=performed_on,
            sets=to_rows(entries),
        )
        live, _ = await self._live(member, draft)
        return live

    def _check_past_day(self, member: Member, performed_on: date | None) -> None:
        if performed_on is None:
            return
        days = past_days(self._now(), member.crew.time_zone, self._past_workout_days)
        if performed_on not in days:
            raise WorkoutDateOutOfRange(performed_on.isoformat())

    async def get_active(self, member: Member) -> WorkoutView | None:
        """The member's in-progress workout, if any."""
        workout = await self._workouts.get_active(member.user.id)
        return await self.view(member, workout) if workout else None

    async def save(
        self, member: Member, workout_id: uuid.UUID, changes: WorkoutStateChanges
    ) -> WorkoutView:
        """Replace the logger state (exercises and sets) of an in-progress workout."""
        workout = await self.get_in_progress(member, workout_id)
        for entry in changes.entries:
            self._exercise(entry.exercise_id)
        if changes.change_day and changes.performed_on != workout.performed_on:
            self._check_past_day(member, changes.performed_on)
            workout.performed_on = changes.performed_on
        if changes.name is not None:
            workout.name = changes.name.strip()
        if changes.change_gym:
            await self.set_gym(member, workout, changes.gym)
        workout.sets = to_rows(changes.entries)
        self._touch(workout)
        return await self.view(member, await self._workouts.save(workout))

    async def resume(self, member: Member, workout_id: uuid.UUID) -> WorkoutView:
        """Carry on with a workout that was left open. Its clock starts again now: the hours it
        sat open weren't training."""
        workout = await self.get_in_progress(member, workout_id)
        if self.is_idle(workout):
            self._touch(workout)
            workout = await self._workouts.save(workout)
        return await self.view(member, workout)

    def _touch(self, workout: Workout) -> None:
        """Something was logged now. In a workout left open, that picks it up again: its clock
        starts from now, as if resumed."""
        if self.is_idle(workout):
            workout.started_at = self._now()
        workout.last_active_at = self._now()

    def is_idle(self, workout: Workout) -> bool:
        """Left open: nothing logged in it for a while."""
        last_active = workout.last_active_at or workout.started_at
        return is_idle(last_active, self._now(), self._idle_after)

    def check_exercise(self, exercise_id: str) -> None:
        """Raises if the catalog doesn't have this exercise."""
        self._exercise(exercise_id)

    async def set_gym(self, member: Member, workout: Workout, name: str | None) -> None:
        """Where this workout is. It keeps the gym's name and place as they are now, so changing
        or deleting the gym later doesn't rewrite what happened."""
        known = await self._gyms.by_name(member.user.id, name) if self._gyms and name else None
        workout.gym_name = name
        workout.gym_lat = known.lat if known else None
        workout.gym_lon = known.lon if known else None

    async def discard(self, member: Member, workout_id: uuid.UUID) -> None:
        """Throw away an in-progress workout."""
        await self._workouts.delete(await self.get_in_progress(member, workout_id))

    async def get_in_progress(self, member: Member, workout_id: uuid.UUID) -> Workout:
        """The member's own workout, still in progress."""
        workout = await self._workouts.get(workout_id)
        if workout is None or workout.user_id != member.user.id:
            raise WorkoutNotFound(str(workout_id))
        if workout.finished_at is not None:
            raise WorkoutAlreadyFinished(str(workout_id))
        return workout

    async def view(self, member: Member, workout: Workout) -> WorkoutView:
        """The workout with last time's sets and the live points if it were finished now."""
        entries = to_entries(workout)
        previous = await self._workouts.last_sets(
            member.user.id,
            list({e.exercise_id for e in entries}),
            self._before(member, workout.performed_on),
        )
        exercises = tuple(
            ExerciseView(
                exercise_id=entry.exercise_id,
                sets=entry.sets,
                # Someone else's name, under the same id: nothing to repeat.
                previous_sets=(
                    ()
                    if entry.custom_name
                    else tuple(to_logged_set(r) for r in previous.get(entry.exercise_id, []))
                ),
                custom_name=entry.custom_name,
            )
            for entry in entries
        )
        live, event = await self._live(member, workout)
        idle = workout.finished_at is None and self.is_idle(workout)
        return WorkoutView(workout=workout, exercises=exercises, live=live, event=event, idle=idle)

    async def _live(
        self, member: Member, workout: Workout
    ) -> tuple[ScoreResult, WeeklyEvent | None]:
        log = to_workout_log(workout, self._catalog)
        moment = performed_at(workout.performed_on, member.crew.time_zone, self._now())
        history = await self._context.history(member, workout, moment)
        week = await self._context.week(member, moment)
        return score_workout(log, history, week, self._rules), week.event

    async def _prefilled(
        self, member: Member, exercise_ids: list[str], performed_on: date | None
    ) -> tuple[ExerciseEntry, ...]:
        last = await self._workouts.last_sets(
            member.user.id, exercise_ids, self._before(member, performed_on)
        )
        return tuple(
            ExerciseEntry(
                exercise_id=ex_id,
                sets=self._next_sets(
                    self._exercise(ex_id), last.get(ex_id, []), past=performed_on is not None
                ),
            )
            for ex_id in exercise_ids
        )

    @staticmethod
    def _before(member: Member, performed_on: date | None) -> datetime | None:
        return local_noon(performed_on, member.crew.time_zone) if performed_on else None

    @staticmethod
    def _next_sets(exercise: Exercise, last_rows: list, past: bool) -> tuple[LoggedSet, ...]:
        done = [to_logged_set(r) for r in last_rows if r.done]
        if exercise.is_stretch and not done:
            return (LoggedSet(minutes=exercise.default_minutes),)
        if done and past:
            return tuple(replace(s, done=False) for s in done)
        if done:
            return tuple(overload(exercise, s) for s in done)
        return tuple(LoggedSet() for _ in range(1 if exercise.is_cardio else DEFAULT_SETS))

    def _routine_exercises(self, routine_id: str | None) -> list[str]:
        if routine_id is None:
            return []
        routine = self._catalog.routine(routine_id)
        if routine is None:
            raise UnknownRoutine(routine_id)
        return list(routine.exercise_ids)

    def _routine_name(self, routine_id: str | None) -> str:
        routine = self._catalog.routine(routine_id) if routine_id else None
        return routine.name if routine else "Workout"

    def _exercise(self, exercise_id: str) -> Exercise:
        exercise = self._catalog.exercise(exercise_id)
        if exercise is None:
            raise UnknownExercise(exercise_id)
        return exercise
