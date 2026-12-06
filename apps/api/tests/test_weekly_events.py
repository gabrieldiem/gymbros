"""The weekly event rotation (docs/PRODUCT.md → Weekly event): which twist a week gets, and what it
boosts. Pure rules; storing a week's event is tested in test_weekly_event_calendar.py."""

from datetime import date, timedelta

import pytest

from services.catalog import load_catalog
from services.weekly_events import (
    load_weekly_events,
    parse_rotation,
    scheduled_event_id,
)

CATALOG = load_catalog()
ANCHOR = date(2026, 11, 30)  # a Monday
ROTATION = ("leg_day_x2", "push_day_x2", "pull_day_x2", "cardio_x2")
EVENTS = {event.id: event for event in load_weekly_events()}


def exercise(exercise_id: str):
    found = CATALOG.exercise(exercise_id)
    assert found is not None
    return found


def test_the_anchor_week_gets_the_first_event_and_each_week_the_next():
    weeks = [ANCHOR + timedelta(weeks=n) for n in range(4)]
    assert [scheduled_event_id(w, ROTATION, ANCHOR) for w in weeks] == list(ROTATION)


def test_the_rotation_starts_over_after_the_last_event():
    assert scheduled_event_id(ANCHOR + timedelta(weeks=4), ROTATION, ANCHOR) == "leg_day_x2"
    assert scheduled_event_id(ANCHOR + timedelta(weeks=41), ROTATION, ANCHOR) == "push_day_x2"


def test_weeks_before_the_anchor_keep_the_first_event():
    """Before the rotation, Leg day x2 ran every week: a forgotten workout logged into one of those
    weeks pays what that week paid."""
    for weeks_back in (1, 2, 7):
        week = ANCHOR - timedelta(weeks=weeks_back)
        assert scheduled_event_id(week, ROTATION, ANCHOR) == "leg_day_x2"


def test_the_schedule_depends_only_on_the_week_so_a_restart_changes_nothing():
    week = ANCHOR + timedelta(weeks=6)
    assert {scheduled_event_id(week, ROTATION, ANCHOR) for _ in range(3)} == {"pull_day_x2"}


def test_an_empty_rotation_means_no_event():
    assert scheduled_event_id(ANCHOR, (), ANCHOR) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("leg_day_x2, push_day_x2,pull_day_x2", ("leg_day_x2", "push_day_x2", "pull_day_x2")),
        ("cardio_x2", ("cardio_x2",)),
        ("none", ()),
        ("", ()),
    ],
)
def test_the_rotation_setting_is_a_comma_separated_list(raw, expected):
    assert parse_rotation(raw) == expected


def test_the_rotation_setting_refuses_an_event_that_does_not_exist():
    with pytest.raises(ValueError, match="leg_storm"):
        parse_rotation("leg_day_x2,leg_storm")


def test_every_event_in_the_default_rotation_is_defined():
    assert set(ROTATION) <= set(EVENTS)


def test_leg_day_x2_boosts_leg_sets_only():
    leg = EVENTS["leg_day_x2"]
    assert all(leg.boosts(exercise(e)) for e in ("squat", "rdl", "legpress", "lunge", "legcurl"))
    assert not any(leg.boosts(exercise(e)) for e in ("bench", "row", "run"))


def test_push_day_x2_boosts_push_sets_from_any_group():
    push = EVENTS["push_day_x2"]
    assert all(push.boosts(exercise(e)) for e in ("bench", "ohp", "dips"))
    assert not any(push.boosts(exercise(e)) for e in ("row", "squat", "run"))


def test_pull_day_x2_boosts_pull_sets_from_any_group():
    pull = EVENTS["pull_day_x2"]
    assert all(pull.boosts(exercise(e)) for e in ("row", "pullup", "curl", "deadlift"))
    assert not any(pull.boosts(exercise(e)) for e in ("bench", "squat", "rower"))


def test_cardio_x2_boosts_cardio_minutes_and_no_lifts():
    cardio = EVENTS["cardio_x2"]
    assert cardio.boost == "cardio_minutes"
    assert all(cardio.boosts(exercise(e)) for e in ("outrun", "run", "rower", "swim"))
    assert not any(cardio.boosts(exercise(e)) for e in ("bench", "squat", "stretch"))


def test_no_event_boosts_stretching():
    assert not any(event.boosts(exercise("stretch")) for event in EVENTS.values())
