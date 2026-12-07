"""Deleting a finished workout logged by mistake: what it paid goes, and what was measured
against it is worked out again, as if it had never been logged."""

import uuid
from datetime import datetime

from db.repositories.feed_repository import FeedRepository
from db.repositories.personal_record_repository import PersonalRecordRepository
from db.repositories.point_event_repository import PointEventRepository
from db.repositories.workout_repository import WorkoutRepository
from db.tables.workout import Workout
from services.badge_service import BADGE_KEY, BadgeService
from services.member import Member
from services.quest_service import QUEST_KEY, QuestService
from services.training_rules import week_start
from services.workout_editor import WorkoutEditor

# Paid with or to the rest of the crew, so they stay: the crew quest paid everyone, and a bounty
# or duel was a moment between two members that has already happened.
_SHARED = frozenset({"ln_crew_quest", "ln_bounty", "ln_duel"})
# Stay only while still earned without this workout.
_RECHECKED = frozenset({QUEST_KEY, BADGE_KEY})


class WorkoutRemover:
    # pylint: disable=too-many-instance-attributes,too-few-public-methods
    """Deletes one of a member's finished workouts within the time they can still edit it."""

    def __init__(
        self,
        editor: WorkoutEditor,
        repos: tuple[
            WorkoutRepository, PointEventRepository, PersonalRecordRepository, FeedRepository
        ],
        quests: QuestService,
        badges: BadgeService,
    ) -> None:
        self._editor = editor
        self._rows, self._events, self._records, self._feed = repos
        self._quests = quests
        self._badges = badges

    async def delete(self, member: Member, workout_id: uuid.UUID) -> None:
        """Take the workout back: its lines, post and PRs go; later workouts are rescored, and
        quests and badges it paid stay only if they're still earned."""
        await self._events.lock(f"delete:{member.user.id}")
        await self._events.lock(f"edit:{workout_id}")
        workout = await self._editor.own_finished(member, workout_id)
        paid = await self._events.for_workout(workout.id)
        logged_at = self._editor.check_window(workout, paid)
        badges = [str(e.vars.get("badge")) for e in paid if e.key == BADGE_KEY]
        assert workout.finished_at is not None
        its_week = week_start(workout.finished_at, member.crew.time_zone)
        others = [
            w for w in await self._rows.finished_by_user(member.user.id) if w.id != workout.id
        ]
        later = await self._logged_after(others, logged_at)
        await self._move_records(member, workout, others)
        await self._events.delete_for_workout(workout.id, keep=_SHARED | _RECHECKED)
        await self._feed.delete_workout_post(workout.id)
        await self._rows.delete(workout)
        for other in later:
            await self._editor.rescore(member, other)
        await self._quests.take_back_unearned(member, its_week)
        await self._badges.take_back_unearned(member, badges)

    async def _logged_after(self, others: list[Workout], logged_at: datetime) -> list[Workout]:
        """Workouts logged after this one, oldest first: theirs were measured against it."""
        logged = await self._events.logged_times([w.id for w in others])
        later = [w for w in others if w.id in logged and logged[w.id] > logged_at]
        return sorted(later, key=lambda w: logged[w.id])

    async def _move_records(self, member: Member, workout: Workout, others: list[Workout]) -> None:
        """Each PR this workout held goes back to the best set left, or goes."""
        winners = self._editor.best_records(others)
        for row in await self._records.for_user(member.user.id):
            if row.workout_id != workout.id:
                continue
            winner = winners.get(row.exercise_id)
            if winner is None:
                await self._records.delete(member.user.id, row.exercise_id)
                continue
            record, holder = winner
            assert holder.finished_at is not None
            await self._records.store(member.user.id, record, holder.id, holder.finished_at)
