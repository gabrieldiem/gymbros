"""The week's event as the API sends it."""

from pydantic import BaseModel

from services.weekly_events import WeeklyEvent


class WeeklyEventModel(BaseModel):
    """A weekly event: its id (copy lives in the web app), what it boosts (`sets` or
    `cardio_minutes`), and for a set boost the exercises' `group` and/or `ppl` it matches, so the
    logger can mark them. The points come from the server, never from these."""

    id: str
    boost: str
    group: str | None = None
    ppl: str | None = None


def to_weekly_event(event: WeeklyEvent | None) -> WeeklyEventModel | None:
    """The model, or None for a week without an event."""
    if event is None:
        return None
    return WeeklyEventModel(id=event.id, boost=event.boost, group=event.group, ppl=event.ppl)
