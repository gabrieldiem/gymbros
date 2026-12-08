"""weekly_events: the event each crew-local week got, stored the first time the week needed it."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run, in
# some file orders only (GYM-49), so the suppression can look useless. Typing is checked by mypy.
# pylint: disable=unsubscriptable-object,useless-suppression

import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class WeeklyEventWeek(Base):  # pylint: disable=too-few-public-methods
    """One row per crew and week. The key is what keeps a week's event from ever changing."""

    __tablename__ = "weekly_events"

    crew_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("crews.id", ondelete="CASCADE"), primary_key=True
    )
    week_start: Mapped[date] = mapped_column(Date, primary_key=True)
    # An id from resources/weekly_events.json.
    event_id: Mapped[str] = mapped_column(String(40))
