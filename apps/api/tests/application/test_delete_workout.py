"""Deleting a finished workout logged by mistake, for as long as it can be edited: it's as if it
had never been logged, except for what was shared with the rest of the crew."""

from datetime import timedelta

from sqlalchemy import func, select, update

from clock import utc_now
from db.tables.feed_item import FeedItem
from db.tables.personal_record import PersonalRecord
from db.tables.point_event import PointEvent
from db.tables.user_badge import UserBadge
from tests.application.agent_helpers import accept_terms, bearer, make_key
from tests.application.conftest import register_on
from tests.application.test_edit_workout import bench, finish, my_total


def squat(load_kg=100, reps=5):
    return {"exercise_id": "squat", "sets": [{"load_kg": load_kg, "reps": reps, "done": True}]}


async def delete(client, workout_id):
    return await client.delete(f"/api/me/workouts/{workout_id}")


async def deleted(client, workout_id):
    response = await delete(client, workout_id)
    assert response.status_code == 204, response.text


async def detail(client, workout_id):
    return (await client.get(f"/api/me/workouts/{workout_id}")).json()


def keys(workout):
    return [item["key"] for item in workout["line_items"]]


async def test_its_points_and_its_post_go(client, member, db_session):
    first = await finish(client)
    second = await finish(client)
    total = await my_total(client)
    await deleted(client, second["workout_id"])
    assert await my_total(client) == total - second["total"]
    gone = await client.get(f"/api/me/workouts/{second['workout_id']}")
    assert gone.status_code == 404
    posts = await db_session.scalars(select(FeedItem.workout_id).where(FeedItem.kind == "workout"))
    assert [str(post) for post in posts] == [first["workout_id"]]


async def test_nothing_it_paid_is_left_behind(client, member, db_session):
    finished = await finish(client)
    await deleted(client, finished["workout_id"])
    assert await my_total(client) == 0
    left = await db_session.scalar(select(func.count()).select_from(PointEvent))
    assert left == 0


async def test_the_weekly_goal_goes_when_the_week_falls_short(client, member):
    first = await finish(client)
    await finish(client)
    third = await finish(client)
    assert "ln_goal" in keys(third)
    await deleted(client, first["workout_id"])
    assert "ln_goal" not in keys(await detail(client, third["workout_id"]))


async def test_the_goal_moves_to_the_workout_that_now_reaches_it(client, member):
    for _ in range(2):
        await finish(client)
    third = await finish(client)
    fourth = await finish(client)
    assert "ln_over" in keys(fourth)
    total = await my_total(client)
    await deleted(client, third["workout_id"])
    now_third = await detail(client, fourth["workout_id"])
    assert "ln_goal" in keys(now_third) and "ln_over" not in keys(now_third)
    assert sum(item["points"] for item in now_third["line_items"]) == now_third["points"]
    # The same sets: what's lost is one workout's worth without its week lines, and the over bonus.
    over = next(i["points"] for i in fourth["line_items"] if i["key"] == "ln_over")
    week_keys = ("ln_goal", "ln_streak")
    plain = sum(i["points"] for i in third["line_items"] if i["key"] not in week_keys)
    assert await my_total(client) == total - plain - over


async def test_a_pr_goes_back_to_the_next_best_set(client, member, db_session):
    await finish(client, [bench(60)])
    best = await finish(client, [bench(80)])
    await deleted(client, best["workout_id"])
    record = await db_session.scalar(
        select(PersonalRecord).where(PersonalRecord.exercise_id == "bench")
    )
    await db_session.refresh(record)
    assert record.load_kg == 60


async def test_a_pr_only_it_held_goes(client, member, db_session):
    finished = await finish(client, [bench(60)])
    await deleted(client, finished["workout_id"])
    rows = await db_session.scalars(select(PersonalRecord.exercise_id))
    assert not list(rows)


async def test_a_later_workout_gets_the_pr_a_typo_took_from_it(client, member):
    await finish(client, [bench(60)])
    typo = await finish(client, [bench(600)])
    real = await finish(client, [bench(70)])
    assert "ln_pr" not in keys(real)
    await deleted(client, typo["workout_id"])
    assert "ln_pr" in keys(await detail(client, real["workout_id"]))


async def test_a_badge_it_unlocked_goes_if_no_longer_reached(client, member, db_session):
    finished = await finish(client)
    assert "ln_badge" in keys(finished)
    await deleted(client, finished["workout_id"])
    assert not list(await db_session.scalars(select(UserBadge.badge_id)))
    badge_posts = await db_session.scalar(
        select(func.count()).select_from(FeedItem).where(FeedItem.kind == "badge")
    )
    assert badge_posts == 0


async def test_a_badge_still_reached_stays(client, member, db_session):
    first = await finish(client)
    await finish(client)
    await deleted(client, first["workout_id"])
    badges = list(await db_session.scalars(select(UserBadge.badge_id)))
    assert "first" in badges  # First tracks: one workout left is still one workout.
    paid = await db_session.scalar(
        select(func.count()).select_from(PointEvent).where(PointEvent.key == "ln_badge")
    )
    assert paid == len(badges)


async def test_a_quest_the_week_no_longer_completes_is_taken_back(client, member, db_session):
    first = await finish(client, [squat()])
    second = await finish(client, [squat()])
    assert "ln_quest" in keys(second)
    await deleted(client, first["workout_id"])
    quests = await db_session.scalar(
        select(func.count()).select_from(PointEvent).where(PointEvent.key == "ln_quest")
    )
    assert quests == 0


async def test_it_can_be_deleted_only_while_it_can_be_edited(client, member, db_session):
    finished = await finish(client)
    await db_session.execute(
        update(PointEvent)
        .where(PointEvent.workout_id == finished["workout_id"])
        .values(created_at=utc_now() - timedelta(days=3))
    )
    await db_session.flush()
    response = await delete(client, finished["workout_id"])
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "workout_edit_expired"


async def test_a_workout_in_progress_isnt_deleted_here(client, member):
    started = (await client.post("/api/workouts", json={"routine_id": None})).json()
    assert (await delete(client, started["id"])).status_code == 404


async def test_someone_elses_workout_cant_be_deleted(client, member, other_client):
    finished = await finish(client)
    await register_on(other_client, "santi@example.com", "IRONRIDGE")
    assert (await delete(other_client, finished["workout_id"])).status_code == 404


async def test_signed_out_is_refused(client, crew):
    assert (await delete(client, "00000000-0000-0000-0000-000000000000")).status_code == 401


async def test_an_agent_can_take_back_what_it_logged(client, member):
    await accept_terms(client)
    headers = bearer((await make_key(client))["token"])
    body = {"exercises": [{"exercise_id": "bench", "sets": [{"weight_kg": 60, "reps": 5}]}]}
    logged = (await client.post("/api/agent/workouts", json=body, headers=headers)).json()
    path = f"/api/agent/workouts/{logged['workout_id']}"
    response = await client.delete(path, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["deleted"] is True
    assert await my_total(client) == 0


async def test_a_read_only_key_cant_delete(client, member):
    finished = await finish(client)
    await accept_terms(client)
    headers = bearer((await make_key(client, can_write=False))["token"])
    response = await client.delete(f"/api/agent/workouts/{finished['workout_id']}", headers=headers)
    assert response.status_code == 403
