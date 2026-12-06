"""Storing each week's event (docs/PRODUCT.md → Weekly event): a restart, a deploy with another
rotation, or two requests at once all read back the event the week started with."""

# pylint: disable=redefined-outer-name

from datetime import date, datetime, timedelta, timezone

import pytest

from db.repositories.crew_repository import CrewRepository
from db.repositories.weekly_event_repository import WeeklyEventRepository
from services.crew_service import CrewService
from services.weekly_event_calendar import WeeklyEventCalendar

ANCHOR = date(2026, 11, 30)
ROTATION = ("leg_day_x2", "push_day_x2", "pull_day_x2", "cardio_x2")


@pytest.fixture
async def crew(db_session):
    service = CrewService(CrewRepository(db_session))
    return await service.create("Iron Ridge", "America/Argentina/Buenos_Aires", "IRONRIDGE")


def calendar(db_session, rotation=ROTATION) -> WeeklyEventCalendar:
    """A fresh calendar, as a new process (after a restart or deploy) would build it."""
    return WeeklyEventCalendar(WeeklyEventRepository(db_session), rotation, ANCHOR)


async def event_id(cal: WeeklyEventCalendar, crew, week: date) -> str | None:
    event = await cal.event_for(crew, week)
    return event.id if event else None


async def test_each_week_gets_the_next_event_in_the_rotation(db_session, crew):
    weeks = [ANCHOR + timedelta(weeks=n) for n in range(5)]
    cal = calendar(db_session)
    assert [await event_id(cal, crew, w) for w in weeks] == [*ROTATION, "leg_day_x2"]


async def test_a_restart_reads_back_the_same_event(db_session, crew):
    week = ANCHOR + timedelta(weeks=2)
    before = await event_id(calendar(db_session), crew, week)
    after = await event_id(calendar(db_session), crew, week)
    assert before == after == "pull_day_x2"


async def test_a_deploy_with_another_rotation_keeps_the_week_that_started(db_session, crew):
    week = ANCHOR + timedelta(weeks=1)
    assert await event_id(calendar(db_session), crew, week) == "push_day_x2"
    reordered = calendar(db_session, ("cardio_x2", "leg_day_x2"))
    assert await event_id(reordered, crew, week) == "push_day_x2"
    # Weeks that hadn't started follow the new rotation.
    assert await event_id(reordered, crew, week + timedelta(weeks=1)) == "cardio_x2"


async def test_the_first_lookup_stores_the_week(db_session, crew):
    week = ANCHOR + timedelta(weeks=3)
    await calendar(db_session).event_for(crew, week)
    assert await WeeklyEventRepository(db_session).get(crew.id, week) == "cardio_x2"


async def test_claiming_a_stored_week_returns_what_was_stored_first(db_session, crew):
    weeks = WeeklyEventRepository(db_session)
    assert await weeks.claim(crew.id, ANCHOR, "cardio_x2") == "cardio_x2"
    assert await weeks.claim(crew.id, ANCHOR, "push_day_x2") == "cardio_x2"


async def test_no_rotation_means_no_event_and_nothing_stored(db_session, crew):
    assert await calendar(db_session, ()).event_for(crew, ANCHOR) is None
    assert await WeeklyEventRepository(db_session).get(crew.id, ANCHOR) is None


async def test_a_moment_falls_in_its_crew_local_week(db_session, crew):
    # Monday 7 December 01:00 UTC is still Sunday night in Buenos Aires: the anchor week.
    moment = datetime(2026, 12, 7, 1, 0, tzinfo=timezone.utc)
    event = await calendar(db_session).event_at(crew, moment)
    assert event is not None and event.id == "leg_day_x2"
