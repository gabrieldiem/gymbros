"""A workout left open: nothing logged in it for game.idle_workout_hours. Its owner isn't training
now, and finishing it dates it when it really ended."""

from datetime import datetime, timedelta

from sqlalchemy import update

from clock import utc_now
from db.tables.workout import Workout
from tests.application.conftest import register_on
from tests.application.test_edit_workout import bench


async def start(client):
    workout = (await client.post("/api/workouts", json={"routine_id": None, "name": "Gym"})).json()
    saved = await client.put(f"/api/workouts/{workout['id']}", json={"exercises": [bench()]})
    assert saved.status_code == 200, saved.text
    return saved.json()


async def leave_open(db_session, workout_id, **ago):
    """Pretend it was started and last touched that long ago."""
    then = utc_now() - timedelta(**ago)
    await db_session.execute(
        update(Workout)
        .where(Workout.id == workout_id)
        .values(started_at=then - timedelta(minutes=50), last_active_at=then)
    )
    await db_session.flush()
    return then


async def active(client):
    return (await client.get("/api/workouts/active")).json()


def parse(moment: str) -> datetime:
    return datetime.fromisoformat(moment)


async def test_a_workout_being_logged_isnt_idle(client, member):
    workout = await start(client)
    assert workout["idle"] is False
    names = [t["display_name"] for t in (await client.get("/api/crew/training-now")).json()]
    assert names == ["Gabi"]


async def test_one_left_open_isnt_training_now(client, member, db_session):
    workout = await start(client)
    await leave_open(db_session, workout["id"], hours=5)
    assert (await active(client))["idle"] is True
    assert (await client.get("/api/crew/training-now")).json() == []
    climb = (await client.get("/api/climb?mode=all")).json()
    assert [row["training_now"] for row in climb["standings"]] == [False]


async def test_logging_in_it_again_wakes_it(client, member, db_session):
    workout = await start(client)
    await leave_open(db_session, workout["id"], hours=5)
    saved = await client.put(f"/api/workouts/{workout['id']}", json={"exercises": [bench(70)]})
    assert saved.json()["idle"] is False
    assert utc_now() - parse(saved.json()["started_at"]) < timedelta(minutes=1)


async def test_logging_in_one_still_going_keeps_its_clock(client, member):
    workout = await start(client)
    saved = await client.put(f"/api/workouts/{workout['id']}", json={"exercises": [bench(70)]})
    assert saved.json()["started_at"] == workout["started_at"]


async def test_carrying_on_starts_the_clock_again(client, member, db_session):
    workout = await start(client)
    await leave_open(db_session, workout["id"], days=21)
    resumed = await client.post(f"/api/workouts/{workout['id']}/resume")
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["idle"] is False
    assert utc_now() - parse(resumed.json()["started_at"]) < timedelta(minutes=1)
    assert len((await client.get("/api/crew/training-now")).json()) == 1


async def test_carrying_on_with_one_still_going_changes_nothing(client, member):
    workout = await start(client)
    resumed = (await client.post(f"/api/workouts/{workout['id']}/resume")).json()
    assert resumed["started_at"] == workout["started_at"]


async def test_finishing_one_left_open_dates_it_at_the_last_thing_logged(
    client, member, db_session
):
    workout = await start(client)
    last = await leave_open(db_session, workout["id"], hours=6)
    finished = (await client.post(f"/api/workouts/{workout['id']}/finish")).json()
    assert abs(parse(finished["finished_at"]) - last) < timedelta(seconds=1)
    assert parse(finished["finished_at"]) - parse(finished["started_at"]) == timedelta(minutes=50)


async def test_one_left_open_too_long_counts_as_now_with_no_length(client, member, db_session):
    workout = await start(client)
    await leave_open(db_session, workout["id"], days=21)
    finished = (await client.post(f"/api/workouts/{workout['id']}/finish")).json()
    assert utc_now() - parse(finished["finished_at"]) < timedelta(minutes=1)
    assert finished["started_at"] == finished["finished_at"]


async def test_one_left_open_and_finished_with_no_signal_is_dated_the_same(
    client, member, db_session
):
    workout = await start(client)
    last = await leave_open(db_session, workout["id"], hours=6)
    body = {
        "routine_id": None,
        "name": "Gym",
        "started_at": workout["started_at"],
        "finished_at": utc_now().isoformat(),
        "exercises": [bench()],
    }
    synced = (await client.post(f"/api/workouts/{workout['id']}/sync", json=body)).json()
    assert abs(parse(synced["finished_at"]) - last) < timedelta(seconds=1)


async def test_resuming_someone_elses_workout_is_refused(client, member, other_client):
    workout = await start(client)
    await register_on(other_client, "santi@example.com", "IRONRIDGE")
    response = await other_client.post(f"/api/workouts/{workout['id']}/resume")
    assert response.status_code == 404


async def test_the_week_says_when_a_workout_counts_as_left_open(client, member):
    # A workout started with no signal applies the same rule on the phone.
    assert (await client.get("/api/workouts/week")).json()["idle_workout_hours"] == 4


async def test_one_started_with_no_signal_and_left_open_too_long_counts_as_now(client, member):
    last = utc_now() - timedelta(days=21)
    body = {
        "routine_id": None,
        "name": "Gym",
        "started_at": (last - timedelta(minutes=50)).isoformat(),
        "finished_at": last.isoformat(),
        "exercises": [bench()],
    }
    workout_id = "7c0d3f7e-0d5a-4f43-9d5e-2d1f1a2b3c4d"
    synced = await client.post(f"/api/workouts/{workout_id}/sync", json=body)
    assert synced.status_code == 200, synced.text
    finished = synced.json()
    assert utc_now() - parse(finished["finished_at"]) < timedelta(minutes=1)
    assert finished["started_at"] == finished["finished_at"]
