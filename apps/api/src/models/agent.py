"""The agent API: what AI agents and scripts send and get back with an API key. Field
descriptions are written for the agent reading them, because they become the tool schemas."""

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from models.gyms import GymName
from models.workouts import LineItemModel, WorkoutName

ExerciseKind = Literal["weights", "bodyweight", "hold", "cardio", "stretch", "sport", "custom"]


class AgentWhoAmI(BaseModel):
    """Who the key acts as, and what can be logged."""

    display_name: str
    crew: str
    time_zone: str
    language: str
    today: date = Field(description="Today in the crew's time zone.")
    loggable_days: list[date] = Field(
        description="Days a workout can be logged for: today first, then the past days allowed."
    )
    weekly_target: int = Field(description="Workouts a week that make the weekly goal.")
    key_name: str
    can_write: bool = Field(description="Whether this key can log workouts and steps.")


class AgentExercise(BaseModel):
    """A catalog exercise. Use its `id` when logging."""

    id: str
    name: str
    kind: ExerciseKind
    group: str
    barbell: bool
    aliases_es: list[str]


class AgentRoutine(BaseModel):
    """A built-in routine and its exercises."""

    id: str
    name: str
    exercise_ids: list[str]


class AgentSet(BaseModel):
    """One set. Lifts: `weight_kg` and `reps`. Holds: `reps` is the seconds held. Cardio:
    `minutes` and `km`. Sports and stretching: `minutes`."""

    weight_kg: float | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="Total weight lifted, bar included for barbell lifts (60 kg of plates on a "
        "20 kg bar is 80). For bodyweight exercises, only the weight added (0 or null for none).",
    )
    reps: int | None = Field(default=None, ge=0, le=1000)
    minutes: int | None = Field(default=None, ge=0, le=600)
    km: float | None = Field(default=None, ge=0, le=200)
    bar_kg: float | None = Field(
        default=None, ge=0, le=100, description="Barbell lifts only: the bar's weight, if not 20."
    )


class AgentExerciseLog(BaseModel):
    """An exercise and the sets done. Every set listed counts as done."""

    exercise_id: str = Field(
        max_length=32,
        description="An id from search_exercises, or 'custom' with `custom_name` for anything "
        "not in the catalog (kept in the log, but custom exercises pay no points).",
    )
    custom_name: str | None = Field(default=None, min_length=1, max_length=60)
    sets: list[AgentSet] = Field(min_length=1, max_length=20)


class AgentWorkout(BaseModel):
    """A whole workout that's already been done."""

    exercises: list[AgentExerciseLog] = Field(min_length=1, max_length=20)
    name: WorkoutName | None = Field(
        default=None, description="Defaults to the routine's name, or 'Workout'."
    )
    performed_on: date | None = Field(
        default=None,
        description="One of whoami's loggable_days. Leave it out for today.",
    )
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    routine_id: str | None = Field(default=None, max_length=32)
    gym: GymName | None = Field(
        default=None, description="One of the member's gym names. Leave it out for their default."
    )


class AgentPreview(BaseModel):
    """What a workout would pay, without saving it. Quests, badges and the bounty it completes
    are paid on top once it's logged."""

    total: int
    line_items: list[LineItemModel] = Field(
        description="i18n keys with variables: ln_show (showing up), ln_sets, ln_vol (volume), "
        "ln_pr (a personal record), ln_goal (weekly goal), ln_event (this week's event)…"
    )


class AgentSteps(BaseModel):
    """Steps walked on a day, or in total over a few days."""

    start_date: date
    end_date: date | None = Field(default=None, description="Leave it out for one day.")
    steps: int = Field(gt=0, le=10_000_000)


class AgentStepsLogged(BaseModel):
    """Steps saved, and what they paid."""

    id: uuid.UUID
    start_date: date
    end_date: date
    steps: int
    points: int


class AgentWorkoutDeleted(BaseModel):
    """A workout taken back, with the points it paid."""

    workout_id: uuid.UUID
    deleted: bool = True
