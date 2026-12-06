"""Weekly events: definitions from resources/weekly_events.json, a typed registry of what they
boost, and the rotation that gives each crew-local week its event.

The schedule is a pure function of the week, so nothing about it lives in memory: a restart or a
deploy picks up exactly where the calendar is. WeeklyEventCalendar stores each week's event the
first time it's needed, so a changed rotation can't change a week that has already started.
"""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from services.catalog import Exercise

WEEKLY_EVENTS_PATH = Path(__file__).resolve().parent.parent / "resources" / "weekly_events.json"
SETS = "sets"
CARDIO_MINUTES = "cardio_minutes"
# The rotation setting's value for "no weekly event".
NO_EVENTS = "none"


@dataclass(frozen=True, slots=True)
class WeeklyEvent:
    """A week's twist: `boost` says what pays extra; `group` and `ppl` narrow a set boost."""

    id: str
    boost: str
    group: str | None = None
    ppl: str | None = None

    def boosts(self, exercise: Exercise) -> bool:
        """Whether this exercise's sets (or minutes, for cardio) pay the event's bonus."""
        return BOOSTS[self.boost](self, exercise)


def _boosts_sets(event: WeeklyEvent, exercise: Exercise) -> bool:
    if exercise.is_custom or exercise.is_stretch or exercise.is_cardio:
        return False
    group_ok = event.group is None or exercise.group == event.group
    return group_ok and (event.ppl is None or exercise.ppl == event.ppl)


# Open/closed: a new kind of event is a JSON entry plus, if needed, one boost registered here and
# its line item in scoring_service._event_items.
BOOSTS: dict[str, Callable[[WeeklyEvent, Exercise], bool]] = {
    SETS: _boosts_sets,
    CARDIO_MINUTES: lambda _event, exercise: exercise.is_cardio,
}


@cache
def load_weekly_events() -> tuple[WeeklyEvent, ...]:
    """Every defined event, validated against the boost registry."""
    raw = json.loads(WEEKLY_EVENTS_PATH.read_text(encoding="utf-8"))["events"]
    events = tuple(WeeklyEvent(e["id"], e["boost"], e.get("group"), e.get("ppl")) for e in raw)
    unknown = [e.boost for e in events if e.boost not in BOOSTS]
    if unknown:
        raise ValueError(f"Unknown weekly event boosts: {unknown}")
    return events


def weekly_event(event_id: str) -> WeeklyEvent | None:
    """The definition with this id, or None if it no longer exists."""
    return next((e for e in load_weekly_events() if e.id == event_id), None)


def parse_rotation(raw: str) -> tuple[str, ...]:
    """`game.weekly_events`: event ids separated by commas, in order. "none" or "" turns it off."""
    ids = tuple(part.strip() for part in raw.split(",") if part.strip())
    if ids in ((), (NO_EVENTS,)):
        return ()
    unknown = [event_id for event_id in ids if weekly_event(event_id) is None]
    if unknown:
        raise ValueError(f"Unknown weekly events in game.weekly_events: {unknown}")
    return ids


def scheduled_event_id(week: date, rotation: Sequence[str], anchor: date) -> str | None:
    """The event the rotation gives the week starting on `week`. The anchor week gets the first one
    and each week after it the next, starting over at the end. Weeks before the anchor keep the
    first: they ran before the rotation, when it was the only event."""
    if not rotation:
        return None
    weeks = max(0, (week - anchor).days // 7)
    return rotation[weeks % len(rotation)]
