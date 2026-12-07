"""Data containers for the workout services."""

import uuid
from dataclasses import dataclass
from datetime import date, datetime

from db.tables.workout import Workout
from services.climb_types import ClimbChange
from services.scoring_types import LineItem, ScoreResult
from services.weekly_events import WeeklyEvent
from services.training_rules import LoggedSet


@dataclass(frozen=True, slots=True)
class ExerciseEntry:
    """An exercise in a workout, as sent by the logger: id plus its sets."""

    exercise_id: str
    sets: tuple[LoggedSet, ...]
    custom_name: str | None = None


@dataclass(frozen=True, slots=True)
class ExerciseView:
    """An exercise with its current sets and last time's sets (for the logger)."""

    exercise_id: str
    sets: tuple[LoggedSet, ...]
    previous_sets: tuple[LoggedSet, ...]
    custom_name: str | None = None


@dataclass(frozen=True, slots=True)
class RecentWorkout:
    """A finished workout offered to repeat, with its exercises in order and the sets a repeat
    starts with."""

    workout: Workout
    entries: tuple[ExerciseEntry, ...]
    repeat: tuple[ExerciseEntry, ...] = ()


@dataclass(frozen=True, slots=True)
class WorkoutStateChanges:
    # pylint: disable=too-many-instance-attributes
    """The logger's state for an in-progress workout. The gym and day change only when asked."""

    name: str | None
    entries: tuple[ExerciseEntry, ...]
    change_gym: bool = False
    gym: str | None = None
    change_day: bool = False
    performed_on: date | None = None


@dataclass(frozen=True, slots=True)
class WorkoutView:
    """An in-progress workout with the live points preview."""

    workout: Workout
    exercises: tuple[ExerciseView, ...]
    live: ScoreResult
    # The event of the workout's week.
    event: WeeklyEvent | None = None
    # Left open: nothing logged in it for a while (training_rules.is_idle).
    idle: bool = False


@dataclass(frozen=True, slots=True)
class LoggedOffline:
    # pylint: disable=too-many-instance-attributes
    """A whole workout logged with no signal, as it stood when it was finished."""

    workout_id: uuid.UUID
    routine_id: str | None
    name: str
    gym: str | None
    performed_on: date | None
    started_at: datetime
    finished_at: datetime
    entries: tuple[ExerciseEntry, ...]


@dataclass(frozen=True, slots=True)
class WorkoutTemplateView:
    """A routine as it would start now."""

    routine_id: str
    name: str
    exercises: tuple[ExerciseView, ...]


@dataclass(frozen=True, slots=True)
class PastDay:
    """A day a forgotten workout can be logged for, with what's already logged on it."""

    day: date
    workouts: int


@dataclass(frozen=True, slots=True)
class FinishedWorkout:
    """A finished workout with its scored breakdown, week progress and climb."""

    workout: Workout
    score: ScoreResult
    workouts_this_week: int
    climb: ClimbChange
    bonus_items: tuple[LineItem, ...] = ()

    @property
    def total(self) -> int:
        """Workout points plus every bonus it unlocked."""
        return self.score.total + sum(item.points for item in self.bonus_items)

    @property
    def line_items(self) -> tuple[LineItem, ...]:
        """The finish screen: the workout's lines, then the bonuses."""
        return self.score.line_items + self.bonus_items
