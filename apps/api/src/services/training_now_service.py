"""Training now: crew members with a workout in progress and what they are on."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from db.repositories.workout_repository import WorkoutRepository
from db.tables.user import User
from db.tables.workout import Workout
from services.member import Member
from services.training_rules import DEFAULT_IDLE_AFTER


@dataclass(frozen=True, slots=True)
class ActiveWorkout:
    """A member who is training right now."""

    user: User
    workout: Workout
    current_exercise_id: str | None


class TrainingNowService:
    """Lists in-progress workouts in the member's crew."""

    def __init__(
        self,
        workouts: WorkoutRepository,
        now: Callable[[], datetime],
        idle_after: timedelta = DEFAULT_IDLE_AFTER,
    ) -> None:
        self._workouts = workouts
        self._now = now
        self._idle_after = idle_after

    async def list(self, member: Member) -> list[ActiveWorkout]:
        """Everyone in the crew with a workout in progress (including the member), except one
        left open: nothing logged in it for a while."""
        since = self._now() - self._idle_after
        rows = await self._workouts.active_in_crew(member.crew.id, since)
        return [ActiveWorkout(user, workout, current_exercise(workout)) for workout, user in rows]


def current_exercise(workout: Workout) -> str | None:
    """The first exercise with an unchecked set, else the last one logged."""
    pending = next((s.exercise_id for s in workout.sets if not s.done), None)
    if pending is not None:
        return pending
    return workout.sets[-1].exercise_id if workout.sets else None
