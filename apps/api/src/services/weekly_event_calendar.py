"""Which event a crew's week has: the stored one, or else the rotation's, stored right then."""

from datetime import date, datetime

from db.repositories.weekly_event_repository import WeeklyEventRepository
from db.tables.crew import Crew
from services.training_rules import week_start
from services.weekly_events import WeeklyEvent, scheduled_event_id, weekly_event


class WeeklyEventCalendar:
    """Gives each crew-local week its event and keeps it.

    Nothing is held in memory: the rotation's schedule is a function of the week, and the first
    lookup of a week stores its event. A restart or deploy reads the same answer back, and a
    rotation changed in a deploy only reaches weeks that haven't started yet.
    """

    def __init__(self, weeks: WeeklyEventRepository, rotation: tuple[str, ...], anchor: date):
        self._weeks = weeks
        self._rotation = rotation
        self._anchor = anchor

    async def event_for(self, crew: Crew, week: date) -> WeeklyEvent | None:
        """The event of the crew-local week starting on `week`. None while events are off."""
        if not self._rotation:
            return None
        stored = await self._weeks.get(crew.id, week)
        if stored is None:
            scheduled = scheduled_event_id(week, self._rotation, self._anchor)
            assert scheduled is not None
            stored = await self._weeks.claim(crew.id, week, scheduled)
        return weekly_event(stored)

    async def event_at(self, crew: Crew, moment: datetime) -> WeeklyEvent | None:
        """The event of the crew-local week `moment` falls in."""
        return await self.event_for(crew, week_start(moment, crew.time_zone))
