"""Workout request and response models."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field, StringConstraints, model_validator
from typing_extensions import Annotated

from services.catalog import CUSTOM_EXERCISE

from models.climb import ClimbChangeModel
from models.gyms import GymName
from models.me import Color
from models.weekly_events import WeeklyEventModel

WorkoutName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class SetModel(BaseModel):
    """One set: load + reps for lifts, minutes + km for cardio."""

    load_kg: float | None = Field(default=None, ge=0, le=1000)
    reps: int | None = Field(default=None, ge=0, le=1000)
    minutes: int | None = Field(default=None, ge=0, le=600)
    km: float | None = Field(default=None, ge=0, le=200)
    done: bool = False
    bar_kg: float | None = Field(default=None, ge=0, le=100)


class ExerciseInput(BaseModel):
    """An exercise and its sets, as the logger holds them."""

    exercise_id: str = Field(max_length=32)
    sets: list[SetModel] = Field(max_length=20)
    custom_name: str | None = Field(default=None, min_length=1, max_length=60)

    @model_validator(mode="after")
    def _a_custom_exercise_has_a_name(self) -> "ExerciseInput":
        if self.exercise_id == CUSTOM_EXERCISE and not (self.custom_name or "").strip():
            raise ValueError("a custom exercise needs a name")
        if self.exercise_id != CUSTOM_EXERCISE:
            self.custom_name = None
        return self


class StartWorkoutRequest(BaseModel):
    """Start from a routine (pre-filled) or empty (routine_id null)."""

    routine_id: str | None = Field(default=None, max_length=32)
    name: WorkoutName | None = None
    performed_on: date | None = None
    # Leave it out for your default gym; null for no gym.
    gym: GymName | None = None
    # One of your finished workouts to start again: its exercises, loaded to beat it.
    repeat_workout_id: uuid.UUID | None = None


class SaveWorkoutRequest(BaseModel):
    """The full logger state. Replaces every exercise and set."""

    name: WorkoutName | None = None
    exercises: list[ExerciseInput] = Field(max_length=20)
    # Leave it out to keep the gym; null for no gym.
    gym: GymName | None = None
    # Leave it out to keep the day; null for today, else one of the past days you can log.
    performed_on: date | None = None


class SyncWorkoutRequest(BaseModel):
    """A whole workout logged with no signal, as it stood when it was finished."""

    routine_id: str | None = Field(default=None, max_length=32)
    name: WorkoutName
    gym: GymName | None = None
    performed_on: date | None = None
    started_at: datetime
    finished_at: datetime
    exercises: list[ExerciseInput] = Field(max_length=20)


class ExerciseOutput(BaseModel):
    """An exercise with its sets and last time's sets."""

    exercise_id: str
    sets: list[SetModel]
    previous_sets: list[SetModel]
    custom_name: str | None = None


class WorkoutResponse(BaseModel):
    """An in-progress workout. `live_points` is what finishing now would pay."""

    id: uuid.UUID
    name: str
    routine_id: str | None
    performed_on: date | None
    gym: str | None
    gym_lat: float | None = None
    gym_lon: float | None = None
    photo_url: str | None
    started_at: datetime
    exercises: list[ExerciseOutput]
    live_points: int
    # The event of the workout's week, which for a past day can be last week's.
    weekly_event: WeeklyEventModel | None = None
    # When something was last logged in it.
    last_active_at: datetime | None = None
    # Left open: nothing logged for a while. The app asks what to do with it.
    idle: bool = False


class RecentWorkoutModel(BaseModel):
    """A finished workout you can repeat."""

    id: uuid.UUID
    name: str
    routine_id: str | None
    finished_at: datetime
    performed_on: date | None
    exercise_ids: list[str]
    # The names of its custom exercises, in order.
    custom_names: list[str]
    # What a repeat starts with, so a phone with no signal can start it too.
    exercises: list[ExerciseOutput] = []


class WorkoutTemplate(BaseModel):
    """A routine as it would start now, for starting it with no signal."""

    routine_id: str
    name: str
    exercises: list[ExerciseOutput]


class LineItemModel(BaseModel):
    """A scoring line: i18n key, variables, points."""

    key: str
    vars: dict[str, int | float | str]
    points: int


class PersonalRecordModel(BaseModel):
    """A new PR set in this workout."""

    exercise_id: str
    load_kg: float
    reps: int
    bar_kg: float | None = None


class FinishResponse(BaseModel):
    """The finish screen: every line item, the total and how the week stands."""

    workout_id: uuid.UUID
    name: str
    performed_on: date | None
    started_at: datetime
    finished_at: datetime
    total: int
    line_items: list[LineItemModel]
    volume_kg: float
    cardio_minutes: int
    completed_sets: int
    vs_last_pct: int | None
    prs: list[PersonalRecordModel]
    workouts_this_week: int
    weekly_target: int
    climb: ClimbChangeModel


class PastDayModel(BaseModel):
    """A day a forgotten workout can be logged for, with what's already logged on it."""

    day: date
    workouts: int


class WeekResponse(BaseModel):
    """The member's workouts this crew-local week, and the past days they can still log."""

    workouts: int
    target: int
    # This week's event, or None while events are off.
    event: WeeklyEventModel | None
    event_ends_at: datetime | None
    past_days: list[PastDayModel]
    # How long a workout can go with nothing logged before it counts as left open. A workout
    # started with no signal applies the same rule on the phone.
    idle_workout_hours: int


class TrainingNowItem(BaseModel):
    """A crew member with a workout in progress."""

    user_id: uuid.UUID
    display_name: str
    initials: str
    avatar_url: str | None = None
    color: Color
    workout_name: str
    gym: str | None
    gym_lat: float | None = None
    gym_lon: float | None = None
    routine_id: str | None
    started_at: datetime
    current_exercise_id: str | None
