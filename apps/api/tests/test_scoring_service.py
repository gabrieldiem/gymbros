"""One test per scoring rule in docs/PRODUCT.md (rules computed when a workout is finished).

Quest, crew quest, bounty and badge points are paid by their own evaluators (Phase 5).
"""

from dataclasses import replace

import pytest

from services.catalog import load_catalog
from services.weekly_events import weekly_event
from services.scoring_service import (
    History,
    LoggedExercise,
    LoggedSet,
    ScoringRules,
    WeekState,
    WorkoutLog,
    score_workout,
)

CATALOG = load_catalog()
RULES = ScoringRules(
    showed_up=50,
    completed_set=5,
    event_set_bonus=5,
    volume_kg_per_point=100,
    cardio_minute=2,
    cardio_effort_km=8,
    pr=100,
    weekly_goal=150,
    goal_streak_per_week=20,
    goal_streak_max=100,
    over_target=50,
    better_than_last_time=25,
    stretching=25,
    weekly_target=3,
    bodyweight_kg=80,
    event_cardio_minute_bonus=2,
)
LEG_DAY = weekly_event("leg_day_x2")
PULL_DAY = weekly_event("pull_day_x2")
CARDIO_X2 = weekly_event("cardio_x2")
NO_HISTORY = History(personal_records={}, previous_routine_volume_kg=None)
FIRST_OF_WEEK = WeekState(workouts_before=0, previous_goal_streak=0)


def lift(exercise_id: str, *sets: tuple[float, int], done: bool = True) -> LoggedExercise:
    exercise = CATALOG.exercise(exercise_id)
    assert exercise is not None
    return LoggedExercise(
        exercise=exercise,
        sets=tuple(LoggedSet(load_kg=kg, reps=reps, done=done) for kg, reps in sets),
    )


def cardio(exercise_id: str, *minutes: int) -> LoggedExercise:
    exercise = CATALOG.exercise(exercise_id)
    assert exercise is not None
    return LoggedExercise(
        exercise=exercise,
        sets=tuple(LoggedSet(minutes=m, km=1.0, done=True) for m in minutes),
    )


def workout(*exercises: LoggedExercise, routine_id: str | None = None) -> WorkoutLog:
    return WorkoutLog(exercises=tuple(exercises), routine_id=routine_id)


def score(log, history=NO_HISTORY, week=FIRST_OF_WEEK, rules=RULES):
    return score_workout(log, history, week, rules)


def items(result) -> dict[str, tuple[dict, int]]:
    return {item.key: (dict(item.vars), item.points) for item in result.line_items}


# --- Showed up ----------------------------------------------------------------------------


def test_showed_up_pays_50_for_a_workout_with_a_completed_set():
    result = score(workout(lift("curl", (30, 10))))
    assert items(result)["ln_show"] == ({}, 50)


def test_showed_up_pays_nothing_without_a_completed_set():
    result = score(workout(lift("curl", (30, 10), done=False)))
    assert result.line_items == ()
    assert result.total == 0


# --- Completed set ------------------------------------------------------------------------


def test_completed_set_pays_5_each():
    result = score(workout(lift("curl", (30, 10), (30, 10), (30, 8))))
    assert items(result)["ln_sets"] == ({"n": 3}, 15)


def test_completed_set_ignores_unchecked_and_zero_rep_sets():
    exercise = lift("curl", (30, 10))
    with_extra = replace(
        exercise,
        sets=exercise.sets
        + (LoggedSet(load_kg=30, reps=10, done=False), LoggedSet(load_kg=30, reps=0, done=True)),
    )
    assert items(score(workout(with_extra)))["ln_sets"] == ({"n": 1}, 5)


def test_completed_set_counts_a_cardio_entry_as_one_set():
    result = score(workout(cardio("run", 20)))
    assert items(result)["ln_sets"] == ({"n": 1}, 5)


# --- Weekly event -------------------------------------------------------------------------


def test_leg_day_x2_pays_5_per_leg_set_while_the_event_is_active():
    week = replace(FIRST_OF_WEEK, event=LEG_DAY)
    result = score(workout(lift("squat", (100, 5), (100, 5)), lift("bench", (60, 5))), week=week)
    assert items(result)["ln_event"] == ({"event": "leg_day_x2", "n": 2}, 10)


def test_weekly_event_pays_nothing_when_there_is_no_event():
    result = score(workout(lift("squat", (100, 5)), cardio("run", 30)))
    assert "ln_event" not in items(result)
    assert "ln_event_cardio" not in items(result)


def test_a_set_event_pays_nothing_for_a_workout_without_its_sets():
    week = replace(FIRST_OF_WEEK, event=PULL_DAY)
    assert "ln_event" not in items(score(workout(lift("bench", (60, 5))), week=week))


def test_cardio_x2_pays_2_more_per_cardio_minute():
    week = replace(FIRST_OF_WEEK, event=CARDIO_X2)
    result = items(score(workout(cardio("run", 20), cardio("swim", 30)), week=week))
    assert result["ln_event_cardio"] == ({"event": "cardio_x2", "minutes": 50}, 100)
    assert result["ln_cardio"] == ({"minutes": 50}, 100)


def test_cardio_x2_pays_nothing_for_lifts():
    week = replace(FIRST_OF_WEEK, event=CARDIO_X2)
    assert "ln_event_cardio" not in items(score(workout(lift("squat", (100, 5))), week=week))


# --- Volume -------------------------------------------------------------------------------


def test_volume_pays_1_per_100_kg():
    result = score(workout(lift("squat", (100, 5), (100, 5), (95, 5))))  # 1475 kg
    assert items(result)["ln_vol"] == ({"kg": 1475}, 14)
    assert result.volume_kg == 1475


def test_volume_counts_bodyweight_as_80_kg_plus_added_load():
    result = score(workout(lift("pullup", (0, 10), (10, 5))))  # 80×10 + 90×5 = 1250
    assert result.volume_kg == 1250
    assert items(result)["ln_vol"][1] == 12


def test_volume_under_100_kg_pays_nothing():
    result = score(workout(lift("lateral", (8, 10))))  # 80 kg
    assert "ln_vol" not in items(result)


# --- Holds ---------------------------------------------------------------------------------


def hold(exercise_id: str, *seconds: int, added_kg: float = 0) -> LoggedExercise:
    """A hold logs its seconds where a lift logs reps."""
    return lift(exercise_id, *[(added_kg, s) for s in seconds])


def test_a_hold_pays_volume_as_bodyweight_reps_by_its_seconds_per_rep():
    # An L-sit counts a rep every 2 seconds: 20 s is 10 reps of bodyweight, 800 kg.
    # A hold with no seconds isn't a completed set.
    result = score(workout(hold("lsit", 20, 0)))
    assert result.volume_kg == 800
    assert items(result)["ln_vol"] == ({"kg": 800}, 8)
    assert items(result)["ln_sets"] == ({"n": 1}, 5)


def test_added_weight_on_a_hold_counts_with_bodyweight():
    # A front lever counts a rep every second: 90 kg × 10.
    assert score(workout(hold("frontlever", 10, added_kg=10))).volume_kg == 900


def test_a_solid_hold_pays_like_a_set_of_ten_bodyweight_reps():
    # 30 s of crow pose; 20 s of L-sit and 10 s of front lever are 10 reps in the volume tests.
    exercise_id, seconds = "crow", 30
    held = score(workout(hold(exercise_id, seconds))).total
    assert held == score(workout(lift("pushup", (0, 10)))).total


def test_an_hour_of_holds_pays_about_the_same_as_an_hour_of_lifting():
    lifting = score(workout(lift("squat", *[(75, 10)] * 16))).total
    holds = score(
        workout(
            hold("lsit", *[20] * 4),
            hold("frontlever", *[10] * 4),
            hold("crow", *[30] * 4),
            hold("planchelean", *[30] * 4),
        )
    ).total
    assert abs(holds - lifting) / lifting <= 0.1


def test_a_longer_hold_is_a_pr():
    history = replace(NO_HISTORY, personal_records={"lsit": 80 * (1 + 10 / 30)})  # 20 s
    result = score(workout(hold("lsit", 25)), history=history)
    assert items(result)["ln_pr"] == ({"exercise_id": "lsit", "load_kg": 0, "reps": 25}, 100)


def test_the_same_hold_again_is_not_a_pr():
    history = replace(NO_HISTORY, personal_records={"lsit": 80 * (1 + 10 / 30)})
    assert "ln_pr" not in items(score(workout(hold("lsit", 20)), history=history))


# --- Cardio -------------------------------------------------------------------------------


def session(exercise_id: str, minutes: int, km: float | None) -> LoggedExercise:
    exercise = CATALOG.exercise(exercise_id)
    assert exercise is not None
    return LoggedExercise(exercise=exercise, sets=(LoggedSet(minutes=minutes, km=km, done=True),))


def test_cardio_pays_2_per_minute():
    result = score(workout(cardio("run", 20), cardio("rower", 10)))
    assert items(result)["ln_cardio"] == ({"minutes": 30}, 60)
    assert result.volume_kg == 0


def test_cardio_distance_pays_8_per_run_equivalent_km():
    assert items(score(workout(session("outrun", 30, 5))))["ln_distance"] == ({"km": 5}, 40)


def test_a_swim_km_counts_as_4_run_km():
    result = score(workout(session("swim", 30, 1.25)))
    assert items(result)["ln_distance"] == ({"km": 1.25}, 40)
    assert result.effort_km == 5


def test_cardio_without_a_distance_pays_only_time():
    assert "ln_distance" not in items(score(workout(session("outrun", 30, None))))


def test_an_impossible_distance_is_capped_at_20_kmh():
    capped = score(workout(session("outrun", 30, 500)))
    assert capped.effort_km == 10
    assert items(capped)["ln_distance"][1] == 80


@pytest.mark.parametrize(
    "exercises",
    [
        # 60 minutes of each sport, at an ordinary pace for someone training regularly.
        (session("outrun", 60, 10),),
        (session("swim", 60, 2.5),),
        (session("rower", 60, 12.5),),
    ],
)
def test_an_hour_of_cardio_pays_about_the_same_as_an_hour_of_lifting(exercises):
    # 16 sets of 750 kg: a 12 tonne session, like the seeded Leg days.
    lifting = score(workout(lift("squat", *[(75, 10)] * 16))).total
    cardio_total = score(workout(*exercises)).total
    assert abs(cardio_total - lifting) / lifting <= 0.1
    assert lifting == 250


# --- Endurance PRs and better than last time ------------------------------------------------


def test_a_first_cardio_log_only_sets_the_baseline():
    result = score(workout(session("outrun", 30, 5)))
    assert "ln_pr_distance" not in items(result)
    assert [r.exercise_id for r in result.records] == ["outrun"]
    assert result.records[0].load_kg == 5
    assert result.records[0].reps == 30


def test_running_the_same_distance_faster_is_a_pr():
    baseline = score(workout(session("outrun", 30, 5))).records[0].e1rm
    history = replace(NO_HISTORY, personal_records={"outrun": baseline})
    result = items(score(workout(session("outrun", 28, 5)), history=history))
    assert result["ln_pr_distance"] == ({"exercise_id": "outrun", "km": 5, "minutes": 28}, 100)
    assert "ln_pr" not in result  # a cardio PR isn't also paid as a lift PR


def test_going_further_at_the_same_pace_is_a_pr():
    baseline = score(workout(session("swim", 30, 1))).records[0].e1rm
    history = replace(NO_HISTORY, personal_records={"swim": baseline})
    assert "ln_pr_distance" in items(score(workout(session("swim", 60, 2)), history=history))


def test_a_very_short_effort_never_sets_a_pr():
    assert score(workout(session("swim", 5, 0.2))).records == ()


def test_cardio_without_a_distance_never_sets_a_pr():
    assert score(workout(session("outrun", 30, None))).records == ()


def test_better_than_last_time_counts_distance():
    history = replace(NO_HISTORY, previous_routine_effort_km=5.0)
    result = score(workout(session("outrun", 40, 6), routine_id="run"), history=history)
    assert result.vs_last_pct == 20
    assert items(result)["ln_better"] == ({"pct": 20}, 25)


def test_cardio_without_a_distance_has_no_comparison():
    history = replace(NO_HISTORY, previous_routine_effort_km=5.0)
    assert (
        score(workout(session("outrun", 40, None), routine_id="run"), history=history).vs_last_pct
        is None
    )


# --- PR -----------------------------------------------------------------------------------


def test_pr_pays_100_when_the_best_e1rm_beats_the_stored_pr():
    history = replace(NO_HISTORY, personal_records={"bench": 100 * (1 + 5 / 30)})
    result = score(workout(lift("bench", (100, 5), (102.5, 5), (95, 6))), history=history)
    assert items(result)["ln_pr"] == ({"exercise_id": "bench", "load_kg": 102.5, "reps": 5}, 100)
    assert [r.exercise_id for r in result.records] == ["bench"]


def test_pr_must_beat_not_match_the_stored_pr():
    history = replace(NO_HISTORY, personal_records={"bench": 100 * (1 + 5 / 30)})
    result = score(workout(lift("bench", (100, 5))), history=history)
    assert "ln_pr" not in items(result)
    assert result.records == ()


def test_pr_pays_once_per_exercise():
    history = replace(NO_HISTORY, personal_records={"bench": 50.0, "squat": 50.0})
    result = score(
        workout(lift("bench", (60, 5), (70, 5)), lift("squat", (80, 5))), history=history
    )
    prs = [item for item in result.line_items if item.key == "ln_pr"]
    assert [(p.vars["exercise_id"], p.points) for p in prs] == [("bench", 100), ("squat", 100)]


def test_pr_first_log_of_an_exercise_sets_a_baseline_without_points():
    result = score(workout(lift("bench", (60, 5))))
    assert "ln_pr" not in items(result)
    assert [(r.exercise_id, r.load_kg, r.reps, r.is_improvement) for r in result.records] == [
        ("bench", 60, 5, False)
    ]


def test_pr_uses_bodyweight_load_for_bodyweight_exercises():
    history = replace(NO_HISTORY, personal_records={"pullup": 80 * (1 + 10 / 30)})
    result = score(workout(lift("pullup", (5, 10))), history=history)
    assert items(result)["ln_pr"][0] == {"exercise_id": "pullup", "load_kg": 5, "reps": 10}


# --- Weekly goal, goal streak, over target -----------------------------------------------


def test_weekly_goal_hit_pays_150_on_the_third_workout_of_the_week():
    week = replace(FIRST_OF_WEEK, workouts_before=2)
    assert items(score(workout(lift("curl", (30, 10))), week=week))["ln_goal"] == ({"n": 3}, 150)


def test_weekly_goal_pays_nothing_before_the_third_workout():
    week = replace(FIRST_OF_WEEK, workouts_before=1)
    result = items(score(workout(lift("curl", (30, 10))), week=week))
    assert "ln_goal" not in result
    assert "ln_streak" not in result


def test_goal_streak_pays_20_per_week_with_the_weekly_goal():
    week = WeekState(workouts_before=2, previous_goal_streak=2)
    assert items(score(workout(lift("curl", (30, 10))), week=week))["ln_streak"] == (
        {"weeks": 3},
        60,
    )


def test_goal_streak_is_capped_at_100():
    week = WeekState(workouts_before=2, previous_goal_streak=9)
    assert items(score(workout(lift("curl", (30, 10))), week=week))["ln_streak"] == (
        {"weeks": 10},
        100,
    )


@pytest.mark.parametrize(("before", "n"), [(3, 4), (4, 5)])
def test_over_target_pays_50_for_each_workout_after_the_third(before, n):
    week = replace(FIRST_OF_WEEK, workouts_before=before)
    result = items(score(workout(lift("curl", (30, 10))), week=week))
    assert result["ln_over"] == ({"n": n}, 50)
    assert "ln_goal" not in result


# --- Better than last time ----------------------------------------------------------------


def test_better_than_last_time_pays_25_when_volume_beats_the_previous_session_of_the_routine():
    history = replace(NO_HISTORY, previous_routine_volume_kg=1000)
    result = score(workout(lift("squat", (100, 11)), routine_id="legs"), history=history)
    assert items(result)["ln_better"] == ({"pct": 10}, 25)
    assert result.vs_last_pct == 10


def test_better_than_last_time_pays_nothing_when_volume_is_lower():
    history = replace(NO_HISTORY, previous_routine_volume_kg=1000)
    result = score(workout(lift("squat", (100, 9)), routine_id="legs"), history=history)
    assert "ln_better" not in items(result)
    assert result.vs_last_pct == -10


def test_better_than_last_time_needs_a_previous_session():
    result = score(workout(lift("squat", (100, 9)), routine_id="legs"))
    assert "ln_better" not in items(result)
    assert result.vs_last_pct is None


# --- The whole breakdown ------------------------------------------------------------------


def test_line_items_are_keys_and_vars_in_a_stable_order_and_total_is_their_sum():
    history = History(personal_records={"squat": 100.0}, previous_routine_volume_kg=500)
    week = WeekState(workouts_before=2, previous_goal_streak=1, event=LEG_DAY)
    result = score(workout(lift("squat", (100, 5), (100, 5)), routine_id="legs"), history, week)
    assert [item.key for item in result.line_items] == [
        "ln_show",
        "ln_sets",
        "ln_event",
        "ln_vol",
        "ln_pr",
        "ln_goal",
        "ln_streak",
        "ln_better",
    ]
    assert result.total == sum(item.points for item in result.line_items)
    assert result.total == 50 + 10 + 10 + 10 + 100 + 150 + 40 + 25


def test_point_values_come_from_the_rules_not_the_code():
    doubled = replace(RULES, showed_up=100, completed_set=10)
    result = items(score(workout(lift("curl", (30, 10))), rules=doubled))
    assert result["ln_show"][1] == 100
    assert result["ln_sets"][1] == 10

    events = replace(RULES, event_set_bonus=7, event_cardio_minute_bonus=3)
    legs = score(
        workout(lift("squat", (100, 5))), week=replace(FIRST_OF_WEEK, event=LEG_DAY), rules=events
    )
    assert items(legs)["ln_event"][1] == 7
    run = score(
        workout(cardio("run", 10)), week=replace(FIRST_OF_WEEK, event=CARDIO_X2), rules=events
    )
    assert items(run)["ln_event_cardio"][1] == 30

    lighter = score(workout(lift("pullup", (0, 10))), rules=replace(RULES, bodyweight_kg=70))
    assert lighter.volume_kg == 700

    fourth = replace(FIRST_OF_WEEK, workouts_before=3)
    target = items(
        score(workout(lift("curl", (30, 10))), week=fourth, rules=replace(RULES, weekly_target=4))
    )
    assert target["ln_goal"] == ({"n": 4}, 150)


# --- Stretching ----------------------------------------------------------------------------


def stretching(minutes: int = 5, done: bool = True) -> LoggedExercise:
    exercise = CATALOG.exercise("stretch")
    assert exercise is not None
    return LoggedExercise(exercise=exercise, sets=(LoggedSet(minutes=minutes, done=done),))


BENCH = lift("bench", (60, 5))


def test_stretching_pays_fixed_points_whatever_the_minutes():
    for minutes in (5, 10, 60):
        result = score(workout(stretching(minutes), BENCH))
        assert items(result)["ln_stretch"] == ({}, RULES.stretching)


def test_stretching_isnt_a_set_or_cardio():
    result = score(workout(stretching(10), BENCH))
    assert result.completed_sets == 1
    assert result.cardio_minutes == 0
    assert "ln_cardio" not in items(result)


def test_stretching_alone_pays_only_the_fixed_points():
    # Not even the weekly goal or streak, on what would be the third workout of the week.
    week = WeekState(workouts_before=2, previous_goal_streak=3)
    result = score(workout(stretching(10)), week=week)
    assert [item.key for item in result.line_items] == ["ln_stretch"]
    assert result.total == RULES.stretching
    assert result.completed_sets == 0


def test_stretching_pays_once_a_day():
    history = replace(NO_HISTORY, stretched_that_day=True)
    assert score(workout(stretching()), history).total == 0
    mixed = score(workout(stretching(), BENCH), history)
    assert "ln_stretch" not in items(mixed)
    assert "ln_show" in items(mixed)


# --- Timed sports, no weight and custom exercises ----------------------------------------------


def timed(exercise_id: str, minutes: int) -> LoggedExercise:
    exercise = CATALOG.exercise(exercise_id)
    assert exercise is not None and exercise.is_timed
    return LoggedExercise(exercise=exercise, sets=(LoggedSet(minutes=minutes, done=True),))


def test_timed_sports_pay_each_minute_like_cardio_plus_an_effort_credit():
    result = score(workout(timed("muaythai", 60)))
    assert items(result)["ln_cardio"] == ({"minutes": 60}, 120)
    # 60 minutes at Muay Thai's 0.13 km a minute: 7.8 effort km, at 8 points each.
    assert items(result)["ln_intensity"] == ({"minutes": 60}, 62)
    assert result.total == 237


def test_timed_sports_have_no_pr_because_longer_isnt_a_record():
    history = History(personal_records={"muaythai": 1.0}, previous_routine_volume_kg=None)
    result = score(workout(timed("muaythai", 90)), history=history)
    assert result.records == ()
    assert "ln_pr" not in items(result)


def test_timed_sports_count_towards_the_weekly_goal():
    third = WeekState(workouts_before=2, previous_goal_streak=0)
    assert "ln_goal" in items(score(workout(timed("boxing", 30)), week=third))


def test_a_set_with_no_weight_pays_as_usual_with_no_volume_and_no_pr():
    history = History(personal_records={"bench": 1.0}, previous_routine_volume_kg=None)
    result = score(workout(lift("bench", (0, 10))), history=history)
    assert items(result) == {"ln_show": ({}, 50), "ln_sets": ({"n": 1}, 5)}
    assert result.records == ()


def test_custom_exercises_pay_nothing_and_dont_count_towards_the_weekly_goal():
    custom = CATALOG.exercise("custom")
    assert custom is not None
    sets = (LoggedSet(load_kg=50, reps=10, done=True), LoggedSet(load_kg=50, reps=8, done=True))
    third = WeekState(workouts_before=2, previous_goal_streak=0)
    result = score(workout(LoggedExercise(exercise=custom, sets=sets)), week=third)
    assert items(result) == {"ln_custom": ({"n": 2}, 0)}
    assert result.total == 0
