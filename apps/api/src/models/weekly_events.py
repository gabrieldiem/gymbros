"""The week's event as the API sends it."""

from pydantic import BaseModel

from services.catalog import load_catalog
from services.weekly_events import WeeklyEvent


class WeeklyEventModel(BaseModel):
    """A weekly event: its id (the copy lives in the web app), what it boosts (`sets` or
    `cardio_minutes`), and the catalog exercises it boosts, which the logger marks x2. The web app
    never decides what counts; it shows this list."""

    id: str
    boost: str
    exercise_ids: list[str]


def to_weekly_event(event: WeeklyEvent | None) -> WeeklyEventModel | None:
    """The model, or None for a week without an event."""
    if event is None:
        return None
    boosted = [e.id for e in load_catalog().exercises if event.boosts(e)]
    return WeeklyEventModel(id=event.id, boost=event.boost, exercise_ids=boosted)
