"""The rotation through the API: the week, a workout, the quest board and the recap all show the
event the crew's week has, and pay it."""

from datetime import timedelta

import pytest

from clock import utc_now
from services.training_rules import week_start

ZONE = "America/Argentina/Buenos_Aires"


@pytest.fixture(autouse=True)
def push_day_this_week(monkeypatch):
    """The real rotation, anchored a week ago, so this week is its second event: Push day x2."""
    this_week = week_start(utc_now(), ZONE)
    monkeypatch.setattr(
        "dependencies.weekly_event_rotation",
        ("leg_day_x2", "push_day_x2", "pull_day_x2", "cardio_x2"),
    )
    monkeypatch.setattr("dependencies.weekly_event_anchor", this_week - timedelta(weeks=1))


async def test_every_screen_shows_this_weeks_event(client, member):
    week = (await client.get("/api/workouts/week")).json()
    assert (week["event"]["id"], week["event"]["boost"]) == ("push_day_x2", "sets")
    assert {"bench", "ohp", "dips"} <= set(week["event"]["exercise_ids"])
    assert not {"squat", "row", "run"} & set(week["event"]["exercise_ids"])
    assert (await client.get("/api/quests")).json()["weekly_event"] == "push_day_x2"
    # The recap's last slide is about the week it leads into.
    assert (await client.get("/api/recap")).json()["weekly_event"] == "push_day_x2"


async def test_a_workout_pays_this_weeks_event_and_not_another(client, member):
    workout = (await client.post("/api/workouts", json={"routine_id": None})).json()
    exercises = [
        {"exercise_id": "bench", "sets": [{"load_kg": 60, "reps": 5, "done": True}]},
        {"exercise_id": "squat", "sets": [{"load_kg": 60, "reps": 5, "done": True}]},
    ]
    saved = await client.put(f"/api/workouts/{workout['id']}", json={"exercises": exercises})
    assert saved.json()["weekly_event"]["id"] == "push_day_x2"
    finished = (await client.post(f"/api/workouts/{workout['id']}/finish")).json()
    items = {i["key"]: (i["vars"], i["points"]) for i in finished["line_items"]}
    assert items["ln_event"] == ({"event": "push_day_x2", "n": 1}, 5)
