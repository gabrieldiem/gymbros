"""SQL for the event each crew-local week got."""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.weekly_event_week import WeeklyEventWeek


class WeeklyEventRepository:
    """Reads a week's event, and stores it once."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, crew_id: uuid.UUID, week: date) -> str | None:
        """The event stored for this crew's week, if any."""
        return await self._session.scalar(
            select(WeeklyEventWeek.event_id).where(
                WeeklyEventWeek.crew_id == crew_id, WeeklyEventWeek.week_start == week
            )
        )

    async def claim(self, crew_id: uuid.UUID, week: date, event_id: str) -> str:
        """Store this event for the week unless one is there already, and return the stored one.
        Two requests at once both get whichever was stored first."""
        stored = await self._session.scalar(
            insert(WeeklyEventWeek)
            .values(crew_id=crew_id, week_start=week, event_id=event_id)
            .on_conflict_do_nothing(index_elements=["crew_id", "week_start"])
            .returning(WeeklyEventWeek.event_id)
        )
        if stored is not None:
            return stored
        existing = await self.get(crew_id, week)
        assert existing is not None
        return existing
