"""Badges: a member's stats → progress and unlocks, one test per badge in docs/PRODUCT.md."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from services.badges import (
    BadgeStats,
    badge_progress,
    is_unlocked,
    load_badges,
    local_hours_and_gaps,
)

NONE = BadgeStats(
    workouts=0,
    better_than_last_time=0,
    best_squat_kg=0,
    lifetime_volume_kg=0,
    longest_goal_streak=0,
    best_bench_kg=0,
    dawn_workouts=0,
    leg_days=0,
    bounties=0,
    crew_quests=0,
    reactions_given=0,
    comments_written=0,
    night_workouts=0,
    comebacks=0,
    total_points=0,
)
BADGES = {b.id: b for b in load_badges()}


def test_there_are_forty_five_badges_with_the_spec_goals_and_points():
    """Every badge's metric, goal (in the metric's unit) and points, as in docs/PRODUCT.md."""
    assert {b.id: (b.metric, b.goal, b.points) for b in load_badges()} == {
        "first": ("workouts", 1, 50),
        "better": ("better_than_last_time", 5, 150),
        "twoplates": ("best_squat_kg", 140, 200),
        "tonnage": ("lifetime_tonnes", 100, 150),
        "ironmonth": ("longest_goal_streak", 4, 150),
        "plateclub": ("best_bench_kg", 100, 200),
        "dawn": ("dawn_workouts", 5, 100),
        "legs": ("leg_days", 10, 150),
        "hunter": ("bounties", 1, 100),
        "rope": ("crew_quests", 3, 200),
        "hype": ("reactions_given", 50, 50),
        "trash": ("comments_written", 10, 50),
        "owl": ("night_workouts", 1, 75),
        "comeback": ("comebacks", 1, 100),
        "unstoppable": ("total_points", 9000, 300),
        "tenk": ("best_run_km", 10, 200),
        "mile": ("best_swim_km", 1.5, 200),
        "longroad": ("lifetime_effort_km", 100, 150),
        "limber": ("stretch_sessions", 10, 100),
        "quarter": ("lifetime_steps", 250_000, 150),
        "engine": ("timed_hours", 5, 150),
        "ironhold": ("hold_minutes", 20, 150),
        # The hard tier: the same metrics, much further.
        "lifer": ("workouts", 200, 400),
        "improver": ("better_than_last_time", 50, 300),
        "threeplates": ("best_squat_kg", 180, 400),
        "kilotonne": ("lifetime_tonnes", 1000, 400),
        "ironseason": ("longest_goal_streak", 26, 500),
        "bigbench": ("best_bench_kg", 140, 400),
        "deadlift200": ("best_deadlift_kg", 200, 400),
        "halfmarathon": ("best_run_km", 21.1, 400),
        "openwater": ("best_swim_km", 5, 400),
        "thousandk": ("lifetime_effort_km", 1000, 500),
        "sunrise": ("dawn_workouts", 50, 300),
        "leglegend": ("leg_days", 100, 400),
        "mostwanted": ("bounties", 10, 400),
        "summitteam": ("crew_quests", 25, 400),
        "hypemachine": ("reactions_given", 500, 200),
        "commentator": ("comments_written", 100, 150),
        "nightshift": ("night_workouts", 25, 300),
        "legend": ("total_points", 50_000, 500),
        "rubberband": ("stretch_sessions", 100, 300),
        "twomillion": ("lifetime_steps", 2_000_000, 400),
        "fightcamp": ("timed_hours", 50, 400),
        "statue": ("hold_minutes", 180, 400),
        "lsitminute": ("best_lsit_seconds", 60, 300),
    }
    assert {b.id for b in load_badges() if b.elite} == {
        "lifer", "improver", "threeplates", "kilotonne", "ironseason", "bigbench",
        "deadlift200", "halfmarathon", "openwater", "thousandk", "sunrise", "leglegend",
        "mostwanted", "summitteam", "hypemachine", "commentator", "nightshift", "legend",
        "rubberband", "twomillion", "fightcamp", "statue", "lsitminute",
    }  # fmt: skip


# Every badge is the same check (its metric reaches its goal), so one badge per kind of metric:
# each unit conversion, each kind of best, and a few plain counts.
@pytest.mark.parametrize(
    ("badge_id", "field", "below", "at"),
    [
        ("first", "workouts", 0, 1),
        ("better", "better_than_last_time", 4, 5),
        ("ironmonth", "longest_goal_streak", 3, 4),
        ("unstoppable", "total_points", 8999, 9000),
        ("quarter", "lifetime_steps", 249_999, 250_000),
        ("twoplates", "best_squat_kg", 137.5, 140),
        ("bigbench", "best_bench_kg", 137.5, 140),
        ("deadlift200", "best_deadlift_kg", 197.5, 200),
        ("halfmarathon", "best_run_km", 21, 21.1),
        ("openwater", "best_swim_km", 4.9, 5),
        ("longroad", "lifetime_effort_km", 99.9, 100),
        ("lsitminute", "best_lsit_seconds", 59, 60),
        ("tonnage", "lifetime_volume_kg", 99_999, 100_000),
        ("engine", "timed_minutes", 299, 300),
        ("ironhold", "hold_seconds", 1199, 1200),
    ],
)
def test_each_badge_unlocks_at_its_goal(badge_id, field, below, at):
    badge = BADGES[badge_id]
    assert not is_unlocked(badge, replace(NONE, **{field: below}))
    assert is_unlocked(badge, replace(NONE, **{field: at}))


def test_progress_is_capped_at_the_goal():
    stats = replace(NONE, lifetime_volume_kg=82_400)
    assert badge_progress(BADGES["tonnage"], stats) == 82.4
    assert badge_progress(BADGES["first"], replace(NONE, workouts=40)) == 1


def test_dawn_night_and_comebacks_are_read_in_crew_time():
    tz = "America/Argentina/Buenos_Aires"  # UTC-3
    finished = [
        datetime(2026, 10, 1, 9, 30, tzinfo=UTC),  # 06:30 local: dawn
        datetime(2026, 10, 2, 1, 30, tzinfo=UTC),  # 22:30 local on the 1st: night
        datetime(2026, 10, 20, 21, 0, tzinfo=UTC),  # 18 days later: comeback
        datetime(2026, 10, 21, 21, 0, tzinfo=UTC),
    ]
    assert local_hours_and_gaps(finished, tz) == (1, 1, 1)
