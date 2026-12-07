"""SQL for workouts and their sets."""

import uuid
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import and_, func, select, tuple_
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.membership import Membership
from db.tables.point_event import PointEvent
from db.tables.user import User
from db.tables.workout import Workout
from db.tables.workout_set import WorkoutSet


class WorkoutRepository:
    """Reads and writes `workouts` and `workout_sets`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, workout_id: uuid.UUID) -> Workout | None:
        """The workout with its sets, if any."""
        return await self._session.get(Workout, workout_id)

    async def get_active(self, user_id: uuid.UUID) -> Workout | None:
        """The user's in-progress workout, if any."""
        result = await self._session.execute(
            select(Workout).where(Workout.user_id == user_id, Workout.finished_at.is_(None))
        )
        return result.scalar_one_or_none()

    async def add(self, workout: Workout) -> Workout:
        """Insert a workout with its sets."""
        self._session.add(workout)
        await self._session.flush()
        return workout

    async def save(self, workout: Workout) -> Workout:
        """Flush changes to a loaded workout (sets included)."""
        await self._session.flush()
        await self._session.refresh(workout, ["sets"])
        return workout

    async def delete(self, workout: Workout) -> None:
        """Remove a workout and its sets."""
        await self._session.delete(workout)
        await self._session.flush()

    async def last_sets(
        self, user_id: uuid.UUID, exercise_ids: list[str], before: datetime | None = None
    ) -> dict[str, list[WorkoutSet]]:
        """Per exercise, the sets completed the last time the user really did it. A workout that
        only listed it, because the routine has it and they skipped it, doesn't count.

        With `before`, the last time before then.
        """
        latest = (
            select(WorkoutSet.exercise_id, WorkoutSet.workout_id)
            .join(Workout, Workout.id == WorkoutSet.workout_id)
            .where(
                Workout.user_id == user_id,
                Workout.finished_at.is_not(None),
                WorkoutSet.exercise_id.in_(exercise_ids),
                WorkoutSet.done.is_(True),
                *([Workout.finished_at < before] if before else []),
            )
            .ext(distinct_on(WorkoutSet.exercise_id))
            .order_by(WorkoutSet.exercise_id, Workout.finished_at.desc())
        )
        pairs = [tuple(row) for row in (await self._session.execute(latest)).all()]
        if not pairs:
            return {}
        result = await self._session.execute(
            select(WorkoutSet)
            .where(
                tuple_(WorkoutSet.exercise_id, WorkoutSet.workout_id).in_(pairs),
                WorkoutSet.done.is_(True),
            )
            .order_by(WorkoutSet.set_position)
        )
        by_exercise: dict[str, list[WorkoutSet]] = defaultdict(list)
        for workout_set in result.scalars():
            by_exercise[workout_set.exercise_id].append(workout_set)
        return dict(by_exercise)

    async def previous_routine_work(
        self, user_id: uuid.UUID, routine_id: str, before: datetime | None = None
    ) -> tuple[float | None, float]:
        """(volume, effort km) of the user's last finished workout of this routine.

        With `before`, the last one finished before then.
        """
        result = await self._session.execute(
            select(Workout.volume_kg, Workout.effort_km)
            .where(
                Workout.user_id == user_id,
                Workout.routine_id == routine_id,
                Workout.finished_at.is_not(None),
                *([Workout.finished_at < before] if before else []),
            )
            .order_by(Workout.finished_at.desc())
            .limit(1)
        )
        row = result.first()
        return (row[0], row[1] or 0.0) if row else (None, 0.0)

    async def count_by_week(self, user_id: uuid.UUID, since: date) -> dict[date, int]:
        """Finished workouts per crew-local week, from `since` on."""
        result = await self._session.execute(
            select(Workout.week_start, func.count())
            .where(
                Workout.user_id == user_id,
                Workout.finished_at.is_not(None),
                Workout.week_start >= since,
            )
            .group_by(Workout.week_start)
        )
        return {week: count for week, count in result.all() if week is not None}

    async def finished_by_user(self, user_id: uuid.UUID) -> list[Workout]:
        """All the user's finished workouts with their sets, oldest first."""
        result = await self._session.execute(
            select(Workout)
            .where(Workout.user_id == user_id, Workout.finished_at.is_not(None))
            .order_by(Workout.finished_at, Workout.id)
        )
        return list(result.scalars())

    async def recent_finished(self, user_id: uuid.UUID, limit: int) -> list[Workout]:
        """The user's latest finished workouts with their sets, newest first."""
        result = await self._session.execute(
            select(Workout)
            .where(Workout.user_id == user_id, Workout.finished_at.is_not(None))
            .order_by(Workout.finished_at.desc(), Workout.id)
            .limit(limit)
        )
        return list(result.scalars())

    async def photo_versions(self, workout_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        """Which of these workouts have a photo, and its version."""
        if not workout_ids:
            return {}
        result = await self._session.execute(
            select(Workout.id, Workout.photo_version).where(
                Workout.id.in_(workout_ids), Workout.photo_version.is_not(None)
            )
        )
        return {workout_id: version for workout_id, version in result.all() if version is not None}

    async def stretched_between(self, user_id: uuid.UUID, start: datetime, end: datetime) -> bool:
        """Whether a workout that counts as finished in this window paid for stretching."""
        found = await self._session.scalar(
            select(func.count())
            .select_from(PointEvent)
            .join(Workout, Workout.id == PointEvent.workout_id)
            .where(
                Workout.user_id == user_id,
                Workout.finished_at >= start,
                Workout.finished_at < end,
                PointEvent.key == "ln_stretch",
            )
        )
        return bool(found)

    async def finished_since(self, user_id: uuid.UUID, since: datetime) -> list[datetime]:
        """When the user's workouts from `since` on count as finished."""
        result = await self._session.execute(
            select(Workout.finished_at).where(
                Workout.user_id == user_id, Workout.finished_at >= since
            )
        )
        return [moment for moment in result.scalars() if moment is not None]

    async def active_in_crew(
        self, crew_id: uuid.UUID, active_since: datetime
    ) -> list[tuple[Workout, User]]:
        """Crew members training right now, oldest first: something logged since `active_since`.
        Logging a past day isn't training, and neither is a workout left open."""
        result = await self._session.execute(
            select(Workout, User)
            .join(User, User.id == Workout.user_id)
            .join(
                Membership,
                and_(Membership.user_id == User.id, Membership.crew_id == crew_id),
            )
            .where(
                Workout.finished_at.is_(None),
                Workout.performed_on.is_(None),
                func.coalesce(Workout.last_active_at, Workout.started_at) >= active_since,
            )
            .order_by(Workout.started_at)
        )
        return [(row[0], row[1]) for row in result.all()]

    async def counts_by_user_and_week(
        self, crew_id: uuid.UUID, since: date
    ) -> dict[uuid.UUID, dict[date, int]]:
        """Finished workouts per member and crew-local week, from `since` on."""
        result = await self._session.execute(
            select(Workout.user_id, Workout.week_start, func.count())
            .where(
                Workout.crew_id == crew_id,
                Workout.finished_at.is_not(None),
                Workout.week_start >= since,
            )
            .group_by(Workout.user_id, Workout.week_start)
        )
        counts: dict[uuid.UUID, dict[date, int]] = defaultdict(dict)
        for user_id, week, count in result.all():
            if week is not None:
                counts[user_id][week] = count
        return dict(counts)

    async def volume_by_week(self, user_id: uuid.UUID, since: date) -> dict[date, float]:
        """Volume lifted per crew-local week, from `since` on."""
        result = await self._session.execute(
            select(Workout.week_start, func.sum(Workout.volume_kg))
            .where(
                Workout.user_id == user_id,
                Workout.finished_at.is_not(None),
                Workout.week_start >= since,
            )
            .group_by(Workout.week_start)
        )
        return {week: float(volume or 0) for week, volume in result.all() if week is not None}

    async def completed_lifts_before(
        self, user_id: uuid.UUID, exercise_ids: list[str], before: datetime
    ) -> list[tuple[str, float, int]]:
        """(exercise, load, reps) of checked sets in workouts finished before `before`."""
        result = await self._session.execute(
            select(WorkoutSet.exercise_id, WorkoutSet.load_kg, WorkoutSet.reps)
            .join(Workout, Workout.id == WorkoutSet.workout_id)
            .where(
                Workout.user_id == user_id,
                Workout.finished_at < before,
                WorkoutSet.exercise_id.in_(exercise_ids),
                WorkoutSet.done.is_(True),
                WorkoutSet.reps > 0,
            )
        )
        return [(ex, float(load or 0), int(reps or 0)) for ex, load, reps in result.all()]

    async def last_finished_by_user(self, crew_id: uuid.UUID) -> dict[uuid.UUID, datetime]:
        """When each member of the crew last finished a workout."""
        result = await self._session.execute(
            select(Workout.user_id, func.max(Workout.finished_at))
            .where(Workout.crew_id == crew_id, Workout.week_start.is_not(None))
            .group_by(Workout.user_id)
        )
        return {user_id: last for user_id, last in result.all() if last is not None}

    async def best_session(self, crew_id: uuid.UUID) -> tuple[uuid.UUID, int] | None:
        """(user, points) of the crew's highest-scoring workout."""
        result = await self._session.execute(
            select(Workout.user_id, Workout.points)
            .where(Workout.crew_id == crew_id, Workout.points.is_not(None))
            .order_by(Workout.points.desc())
            .limit(1)
        )
        row = result.first()
        return (row[0], int(row[1] or 0)) if row else None

    async def finished_in_week(self, user_id: uuid.UUID, week_start: date) -> list[Workout]:
        """The user's finished workouts in a crew-local week, with sets."""
        result = await self._session.execute(
            select(Workout).where(
                Workout.user_id == user_id,
                Workout.week_start == week_start,
                Workout.finished_at.is_not(None),
            )
        )
        return list(result.scalars())
