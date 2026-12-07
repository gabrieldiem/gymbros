"""ATUS Climb standings: points from point_events, camps, pips, streaks, gaps, improvement."""

import uuid
from datetime import datetime, timedelta

from db.repositories.crew_repository import CrewRepository
from db.repositories.personal_record_repository import PersonalRecordRepository
from db.repositories.point_event_repository import PointEventRepository
from db.repositories.workout_repository import WorkoutRepository
from services.climb_rules import (
    STRENGTH_LIFTS,
    CampScale,
    current_goal_streak,
    next_camp,
    rank_for,
    rank_order,
    strength_change_pct,
    volume_change_pct,
    workouts_change,
)
from services.climb_types import ClimbChange, ClimbView, Improvement, Mode, Standing
from services.member import Member
from services.training_rules import DEFAULT_IDLE_AFTER, estimated_1rm, week_start

_HISTORY = timedelta(weeks=53)
_IMPROVEMENT_WINDOW = timedelta(weeks=4)


class ClimbService:
    """Builds the rope order. Standings are always sums over point_events."""

    def __init__(
        self,
        crews: CrewRepository,
        events: PointEventRepository,
        workouts: WorkoutRepository,
        records: PersonalRecordRepository,
        scales: dict[Mode, CampScale],
        weekly_target: int,
        idle_after: timedelta = DEFAULT_IDLE_AFTER,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._idle_after = idle_after
        self._crews = crews
        self._events = events
        self._workouts = workouts
        self._records = records
        self._scales = scales
        self._weekly_target = weekly_target

    async def view(self, member: Member, mode: Mode, now: datetime) -> ClimbView:
        """The standings in this mode, plus the member's own panel."""
        standings = await self.standings(member, mode, now)
        me = next(s for s in standings if s.user.id == member.user.id)
        scale = self._scales[mode]
        return ClimbView(
            mode=mode,
            camp_step=scale.step,
            summit=scale.summit,
            camps=scale.points,
            weekly_target=self._weekly_target,
            standings=standings,
            me=me,
            next_camp=next_camp(me.points, scale),
            improvement=await self.improvement(member, now),
        )

    async def standings(self, member: Member, mode: Mode, now: datetime) -> tuple[Standing, ...]:
        """Every crew member, most points first."""
        crew = member.crew
        this_week = week_start(now, crew.time_zone)
        lifetime = await self._events.totals_by_user(crew.id)
        points = (
            lifetime if mode == "all" else await self._events.totals_by_user(crew.id, this_week)
        )
        weeks = await self._workouts.counts_by_user_and_week(crew.id, this_week - _HISTORY)
        active = await self._workouts.active_in_crew(crew.id, now - self._idle_after)
        training = {w.user_id for w, _ in active}
        users = rank_order(
            await self._crews.members(crew.id),
            key=lambda u: (points.get(u.id, 0), u.display_name),
        )
        return tuple(
            Standing(
                user=user,
                points=points.get(user.id, 0),
                position=index + 1,
                camp=rank_for(points.get(user.id, 0), self._scales[mode]),
                lifetime_points=lifetime.get(user.id, 0),
                workouts_this_week=weeks.get(user.id, {}).get(this_week, 0),
                goal_streak=current_goal_streak(
                    this_week, weeks.get(user.id, {}), self._weekly_target
                ),
                training_now=user.id in training,
            )
            for index, user in enumerate(users)
        )

    async def crew_week_counts(self, member: Member, now: datetime) -> dict:
        """Finished workouts per member and week for the last year (reusable across members)."""
        this_week = week_start(now, member.crew.time_zone)
        return await self._workouts.counts_by_user_and_week(member.crew.id, this_week - _HISTORY)

    async def improvement(
        self, member: Member, now: datetime, counts: dict | None = None
    ) -> Improvement:
        """Strength, volume and workouts against the member's own past."""
        this_week = week_start(now, member.crew.time_zone)
        volume = await self._workouts.volume_by_week(member.user.id, this_week - _HISTORY)
        if counts is None:
            counts = await self.crew_week_counts(member, now)
        return Improvement(
            strength_pct=strength_change_pct(
                await self._records.best_e1rm_by_exercise(member.user.id),
                await self._best_e1rm_before(member, now - _IMPROVEMENT_WINDOW),
            ),
            volume_pct=volume_change_pct(this_week, volume),
            workouts_change=workouts_change(this_week, counts.get(member.user.id, {})),
        )

    async def _best_e1rm_before(self, member: Member, before: datetime) -> dict[str, float]:
        best: dict[str, float] = {}
        lifts = await self._workouts.completed_lifts_before(
            member.user.id, list(STRENGTH_LIFTS), before
        )
        for exercise_id, load, reps in lifts:
            best[exercise_id] = max(best.get(exercise_id, 0.0), estimated_1rm(load, reps))
        return best

    async def totals(self, member: Member) -> dict[uuid.UUID, int]:
        """Everyone's all-time points right now (a snapshot to measure a climb from)."""
        return await self._events.totals_by_user(member.crew.id)

    async def change(
        self, member: Member, before: dict[uuid.UUID, int], after: dict[uuid.UUID, int]
    ) -> ClimbChange:
        """How the member moved between two all-time snapshots (before and after a workout).

        Passing is judged on both snapshots, so bonuses paid to everyone (the crew quest) don't
        count as passing anyone.
        """
        me = member.user.id
        names = {u.id: u.display_name for u in await self._crews.members(member.crew.id)}
        mine_before, mine_after = before.get(me, 0), after.get(me, 0)
        passed_ids = tuple(
            user_id
            for user_id in sorted(names, key=lambda uid: -before.get(uid, 0))
            if user_id != me
            and before.get(user_id, 0) > mine_before
            and after.get(user_id, 0) < mine_after
        )
        passed = tuple(names[user_id] for user_id in passed_ids)
        scale = self._scales["all"]
        return ClimbChange(
            mine_before,
            mine_after,
            rank_for(mine_before, scale),
            rank_for(mine_after, scale),
            passed,
            passed_ids,
        )
