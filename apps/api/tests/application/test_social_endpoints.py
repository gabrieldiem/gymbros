"""The Crew tab over HTTP: feed, reactions, comments, nudges, notifications, hall of fame."""

import re
import uuid

from PIL import Image

from clock import utc_now
from db.repositories.feed_repository import FeedRepository
import uuid
from datetime import UTC, datetime, timedelta

from httpx import ASGITransport, AsyncClient

from db.repositories.crew_repository import CrewRepository
from db.tables.notification import Notification
from db.tables.workout import Workout
from services.crew_service import CrewService
from services.training_rules import week_start
from main import app
from tests.application.conftest import register_on
from tests.images import JPEG, picture
from tests.application.test_climb_endpoints import give_points

TZ = "America/Argentina/Buenos_Aires"


def done(load_kg, reps):
    return {"load_kg": load_kg, "reps": reps, "done": True}


async def finish(client, exercises=None, routine_id=None):
    exercises = exercises or [{"exercise_id": "curl", "sets": [done(30, 10)]}]
    workout = (await client.post("/api/workouts", json={"routine_id": routine_id})).json()
    await client.put(f"/api/workouts/{workout['id']}", json={"exercises": exercises})
    return (await client.post(f"/api/workouts/{workout['id']}/finish")).json()


async def inbox(client):
    return (await client.get("/api/notifications")).json()


async def keys(client):
    return [n["key"] for n in (await inbox(client))["items"]]


# --- Feed ----------------------------------------------------------------------------------


async def test_a_finished_workout_is_posted_to_the_crew(client, member, other_client):
    await register_on(other_client, "maxo@example.com", "IRONRIDGE")
    await finish(client, [{"exercise_id": "squat", "sets": [done(100, 5), done(100, 5)]}], "legs")

    feed = (await other_client.get("/api/feed")).json()
    [item] = [i for i in feed["items"] if i["kind"] == "workout"]
    assert item["kind"] == "workout"
    assert item["actor"]["display_name"] == "Gabi"
    assert item["is_mine"] is False
    vars_ = item["vars"]
    assert vars_["name"] == "Leg day"
    assert vars_["sets"] == 2
    assert vars_["volume_kg"] == 1000
    assert vars_["points"] > 0
    assert vars_["exercises"] == [
        {
            "exercise_id": "squat",
            "sets": [
                {"load_kg": 100.0, "bar_kg": None, "reps": 5, "minutes": None, "km": None},
                {"load_kg": 100.0, "bar_kg": None, "reps": 5, "minutes": None, "km": None},
            ],
        }
    ]
    assert item["reactions"] == {"fist": 0, "fire": 0, "mine": [], "emoji": []}
    assert (await client.get("/api/feed")).json()["items"][0]["is_mine"] is True


async def test_reaching_a_new_camp_posts_a_rank_up(client, member, crew, db_session):
    await give_points(db_session, member["id"], crew.id, 1480)
    await finish(client)
    kinds = [i["kind"] for i in (await client.get("/api/feed")).json()["items"]]
    assert sorted(kinds) == ["badge", "rank_up", "workout"]  # badge: First tracks
    rank_up = next(
        i for i in (await client.get("/api/feed")).json()["items"] if i["kind"] == "rank_up"
    )
    assert rank_up["vars"] == {"camp": 1}


async def test_feed_pages_with_a_cursor(client, member):
    for _ in range(2):
        await finish(client)  # 2 workout posts + the First tracks badge post
    first = (await client.get("/api/feed", params={"limit": 2})).json()
    assert len(first["items"]) == 2
    assert first["next_before"] is not None
    cursor = {"before": first["next_before"], "before_id": first["next_before_id"]}
    rest = (await client.get("/api/feed", params={"limit": 2, **cursor})).json()
    assert len(rest["items"]) == 1
    assert rest["next_before"] is None


async def test_feed_is_scoped_to_the_crew(client, member, other_client, db_session):
    await CrewService(CrewRepository(db_session)).create("Other", "UTC", "OTHERCREW")
    await register_on(other_client, "stranger@example.com", "OTHERCREW")
    await finish(other_client)
    assert (await client.get("/api/feed")).json()["items"] == []


async def test_members_who_stopped_training_show_up_to_be_nudged(
    client, member, other_client, crew, db_session
):
    matex = await register_on(other_client, "matex@example.com", "IRONRIDGE")
    finished = utc_now() - timedelta(days=4, hours=1)
    db_session.add(
        Workout(
            user_id=uuid.UUID(matex["id"]),
            crew_id=crew.id,
            name="Pull day",
            started_at=finished,
            finished_at=finished,
            week_start=week_start(finished, TZ),
            points=50,
        )
    )
    await db_session.flush()
    feed = (await client.get("/api/feed")).json()
    assert [(i["member"]["display_name"], i["days"]) for i in feed["inactive"]] == [("Matex", 4)]


# --- Reactions -----------------------------------------------------------------------------


async def test_reactions_toggle_and_notify_the_owner(client, member, other_client):
    await register_on(other_client, "maxo@example.com", "IRONRIDGE")
    await finish(client)
    items = (await other_client.get("/api/feed")).json()["items"]
    item_id = next(i["id"] for i in items if i["kind"] == "workout")

    on = await other_client.post(f"/api/feed/{item_id}/reactions", json={"kind": "fire"})
    assert on.json()["fire"] == 1
    assert on.json()["mine"] == ["fire"]
    assert on.json()["emoji"] == [{"emoji": "🔥", "count": 1, "mine": True, "names": []}]
    off = await other_client.post(f"/api/feed/{item_id}/reactions", json={"kind": "fire"})
    assert off.json() == {"fist": 0, "fire": 0, "mine": [], "emoji": []}
    assert (await keys(client)).count("n_react") == 1
    react = next(n for n in (await inbox(client))["items"] if n["key"] == "n_react")
    assert react["vars"] == {"name": "Maxo", "kind": "🔥", "item": "workout"}
    assert react["actor"]["display_name"] == "Maxo"


async def test_you_can_react_to_your_own_post_without_being_told_about_it(client, member):
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][-1]["id"]
    response = await client.post(f"/api/feed/{item_id}/reactions", json={"kind": "😂"})
    assert response.status_code == 200
    assert response.json()["emoji"] == [{"emoji": "😂", "count": 1, "mine": True, "names": []}]
    assert (await client.get("/api/notifications")).json()["unread"] == 0


async def test_reactions_validate_and_scope(client, member, other_client, db_session):
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][0]["id"]
    await CrewService(CrewRepository(db_session)).create("Other", "UTC", "OTHERCREW")
    await register_on(other_client, "stranger@example.com", "OTHERCREW")
    assert (
        await other_client.post(f"/api/feed/{item_id}/reactions", json={"kind": "fire"})
    ).status_code == 404
    assert (
        await client.post(f"/api/feed/{item_id}/reactions", json={"kind": "heart"})
    ).status_code == 422


# --- Comments ------------------------------------------------------------------------------


async def test_comments_with_text_or_a_quick_reply(client, member, other_client):
    await register_on(other_client, "santi@example.com", "IRONRIDGE")
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][0]["id"]

    text = await other_client.post(
        f"/api/feed/{item_id}/comments", json={"body": "Light weight baby"}
    )
    assert text.status_code == 201
    assert text.json()["body"] == "Light weight baby"
    quick = await client.post(f"/api/feed/{item_id}/comments", json={"quick_key": "q_respect"})
    assert quick.json()["quick_key"] == "q_respect"
    assert quick.json()["body"] is None

    comments = (await client.get("/api/feed")).json()["items"][0]["comments"]
    assert [c["author"]["display_name"] for c in comments] == ["Santi", "Gabi"]
    assert (await keys(client)) == ["n_comment"]


async def test_comments_need_exactly_one_of_body_or_quick_reply(client, member):
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][0]["id"]
    url = f"/api/feed/{item_id}/comments"
    assert (await client.post(url, json={})).status_code == 422
    assert (await client.post(url, json={"body": "x", "quick_key": "q_beast"})).status_code == 422
    assert (await client.post(url, json={"body": "x" * 141})).status_code == 422
    assert (await client.post(url, json={"quick_key": "q_unknown"})).status_code == 422
    assert (await client.post(url, json={"body": "   "})).status_code == 422


# --- Nudges --------------------------------------------------------------------------------


async def test_nudge_once_a_day(client, member, other_client):
    matex = await register_on(other_client, "matex@example.com", "IRONRIDGE")
    first = await client.post("/api/crew/nudges", json={"user_id": matex["id"]})
    assert first.status_code == 201
    assert first.json()["display_name"] == "Matex"
    again = await client.post("/api/crew/nudges", json={"user_id": matex["id"]})
    assert again.status_code == 409
    assert again.json() == {"detail": {"code": "already_nudged"}}
    nudge = (await inbox(other_client))["items"][0]
    assert (nudge["key"], nudge["vars"], nudge["link"]) == ("n_nudge", {"name": "Gabi"}, "/train")


async def test_nudge_rules(client, member):
    me = await client.post("/api/crew/nudges", json={"user_id": member["id"]})
    assert me.status_code == 422
    stranger = await client.post("/api/crew/nudges", json={"user_id": str(uuid.uuid4())})
    assert stranger.status_code == 404


# --- Notifications -------------------------------------------------------------------------


async def test_passing_someone_tells_them(client, member, other_client, crew, db_session):
    jose = await register_on(other_client, "jose@example.com", "IRONRIDGE")
    await give_points(db_session, jose["id"], crew.id, 30)
    await finish(client)
    passed = (await inbox(other_client))["items"][0]
    assert (passed["key"], passed["vars"], passed["link"]) == (
        "n_passed",
        {"name": "Gabi"},
        "/climb",
    )


async def test_hitting_the_weekly_goal_tells_the_crew(client, member, other_client):
    await register_on(other_client, "maxo@example.com", "IRONRIDGE")
    for _ in range(3):
        await finish(client)
    assert "n_goal" in await keys(other_client)
    assert "n_goal" not in await keys(client)


async def test_starting_a_workout_warns_whoever_is_just_ahead(
    client, member, other_client, crew, db_session
):
    maxo = await register_on(other_client, "maxo@example.com", "IRONRIDGE")
    await give_points(db_session, maxo["id"], crew.id, 200)
    await client.post("/api/workouts", json={"routine_id": "push"})
    behind = (await inbox(other_client))["items"][0]
    assert (behind["key"], behind["vars"]) == ("n_behind", {"name": "Gabi", "n": 200})


async def test_inbox_unread_count_and_mark_read(client, member, other_client):
    matex = await register_on(other_client, "matex@example.com", "IRONRIDGE")
    await client.post("/api/crew/nudges", json={"user_id": matex["id"]})
    assert (await inbox(other_client))["unread"] == 1
    assert (await other_client.post("/api/notifications/read")).status_code == 204
    after = await inbox(other_client)
    assert after["unread"] == 0
    assert after["items"][0]["read"] is True


async def test_notifications_need_a_session(client):
    assert (await client.get("/api/notifications")).status_code == 401


# --- Hall of fame --------------------------------------------------------------------------


async def test_hall_of_fame_records(client, member, other_client):
    await register_on(other_client, "jose@example.com", "IRONRIDGE")
    await finish(client, [{"exercise_id": "squat", "sets": [done(140, 3)]}], "legs")
    await finish(other_client, [{"exercise_id": "squat", "sets": [done(120, 5)]}], "legs")
    await finish(other_client, [{"exercise_id": "deadlift", "sets": [done(170, 2)]}], "pull")

    hof = (await client.get("/api/crew/hall-of-fame")).json()
    records = {r["key"] + ":" + str(r["vars"].get("exercise_id", "")): r for r in hof["records"]}
    squat = records["rec_heaviest:squat"]
    assert (squat["holder"]["display_name"], squat["vars"]["load_kg"], squat["vars"]["reps"]) == (
        "Gabi",
        140.0,
        3,
    )
    assert records["rec_heaviest:deadlift"]["holder"]["display_name"] == "Jose"
    assert "rec_session:" in records
    assert hof["most_improved"] == []  # nobody has a month of history yet


async def test_hall_of_fame_requires_a_crew(client, register):
    await register()
    assert (await client.get("/api/crew/hall-of-fame")).status_code == 403


async def test_feed_pages_do_not_skip_items_with_the_same_timestamp(
    client, member, crew, db_session
):
    from db.tables.feed_item import FeedItem

    moment = utc_now()
    for _ in range(3):
        db_session.add(
            FeedItem(
                crew_id=crew.id,
                actor_id=uuid.UUID(member["id"]),
                kind="rank_up",
                vars={"camp": 1},
                created_at=moment,
            )
        )
    await db_session.flush()
    first = (await client.get("/api/feed", params={"limit": 2})).json()
    cursor = {"before": first["next_before"], "before_id": first["next_before_id"]}
    rest = (await client.get("/api/feed", params={"limit": 2, **cursor})).json()
    ids = [i["id"] for i in first["items"] + rest["items"]]
    assert len(ids) == 3 == len(set(ids))


async def test_reading_the_inbox_prunes_notifications_older_than_60_days(
    client, member, db_session
):
    now = utc_now()
    ages = {"n_old": 61, "n_recent": 59, "n_new": 0}
    db_session.add_all(
        [
            Notification(
                user_id=uuid.UUID(member["id"]),
                key=key,
                vars={},
                link="/crew",
                created_at=now - timedelta(days=days),
            )
            for key, days in ages.items()
        ]
    )
    await db_session.flush()
    assert (await client.post("/api/notifications/read")).status_code == 204
    assert sorted(await keys(client)) == ["n_new", "n_recent"]


async def test_a_comment_tells_everyone_in_the_thread_once(client, member, other_client, crew):
    await finish(client)
    third = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    async with third:
        await register_on(other_client, "maxo@example.com", crew.invite_code)
        await register_on(third, "santi@example.com", crew.invite_code)
        item_id = (await other_client.get("/api/feed")).json()["items"][0]["id"]
        url = f"/api/feed/{item_id}/comments"
        await other_client.post(url, json={"body": "First"})
        await third.post(url, json={"body": "Second"})
        await third.post(url, json={"body": "Third"})
        # Maxo is told about Santi's comments. The owner gets n_comment, not n_reply too.
        assert (await keys(other_client)).count("n_reply") == 2
        assert "n_reply" not in await keys(client)
        # Nobody is told about their own comment.
        assert "n_reply" not in await keys(third)


async def _post_by_gabi_with_maxo_watching(client, other_client, crew):
    await register_on(other_client, "maxo@example.com", crew.invite_code)
    await finish(client)
    return (await client.get("/api/feed")).json()["items"][0]["id"]


async def test_any_emoji_can_be_added_and_taken_off(client, other_client, crew, member):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    url = f"/api/feed/{item_id}/reactions"
    await other_client.post(url, json={"kind": "🇦🇷"})
    both = (await other_client.post(url, json={"kind": "👨‍👩‍👧‍👦"})).json()
    assert [e["emoji"] for e in both["emoji"]] == ["🇦🇷", "👨‍👩‍👧‍👦"]
    assert all(e["mine"] for e in both["emoji"])
    left = (await other_client.post(url, json={"kind": "🇦🇷"})).json()
    assert [e["emoji"] for e in left["emoji"]] == ["👨‍👩‍👧‍👦"]


async def test_only_an_emoji_is_a_reaction(client, member):
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][0]["id"]
    for bad in ("<b>", "hi", "🔥🔥"):
        response = await client.post(f"/api/feed/{item_id}/reactions", json={"kind": bad})
        assert response.status_code == 422, bad


async def test_the_first_two_are_the_same_whichever_way_they_are_sent(
    client, other_client, crew, member
):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    url = f"/api/feed/{item_id}/reactions"
    body = (await other_client.post(url, json={"kind": "fist"})).json()
    assert body["fist"] == 1
    assert body["emoji"] == [{"emoji": "👊", "count": 1, "mine": True, "names": []}]
    assert (await other_client.post(url, json={"kind": "👊"})).json()["fist"] == 0


async def test_a_reaction_tells_the_owner_which_emoji(client, other_client, crew, member):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    await other_client.post(f"/api/feed/{item_id}/reactions", json={"kind": "😂"})
    inbox = (await client.get("/api/notifications")).json()["items"]
    assert [n["vars"]["kind"] for n in inbox if n["key"] == "n_react"] == ["😂"]


async def test_piling_on_emoji_doesnt_earn_the_hype_badge(
    client, other_client, crew, member, db_session
):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    for emoji in ("😂", "🔥", "👊", "💪", "❤️"):
        await other_client.post(f"/api/feed/{item_id}/reactions", json={"kind": emoji})
    # Maxo reacted to one post, whatever the number of emoji. Their own don't count either.
    maxo = (await other_client.get("/api/me")).json()["id"]
    given, _ = await FeedRepository(db_session).count_by_user(uuid.UUID(maxo))
    assert given == 1


async def test_comments_take_reactions_too(client, other_client, crew, member):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    comment = (
        await client.post(f"/api/feed/{item_id}/comments", json={"body": "Light weight"})
    ).json()
    url = f"/api/feed/comments/{comment['id']}/reactions"
    assert (await other_client.post(url, json={"kind": "😂"})).status_code == 200
    item = (await client.get("/api/feed")).json()["items"][0]
    assert item["comments"][0]["reactions"]["emoji"] == [
        {"emoji": "😂", "count": 1, "mine": False, "names": ["Maxo"]}
    ]
    inbox = (await client.get("/api/notifications")).json()["items"]
    assert "n_comment_react" in [n["key"] for n in inbox]
    assert (await other_client.post(url, json={"kind": "😂"})).json()["emoji"] == []


async def _someone_in_another_crew(other_client, db_session):
    await CrewService(CrewRepository(db_session)).create("Other", "UTC", "OTHERCREW")
    await register_on(other_client, "stranger@example.com", "OTHERCREW")


async def test_a_comment_in_another_crew_cant_be_reached(client, other_client, member, db_session):
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][0]["id"]
    comment = (await client.post(f"/api/feed/{item_id}/comments", json={"body": "Hi"})).json()
    await _someone_in_another_crew(other_client, db_session)
    url = f"/api/feed/comments/{comment['id']}/reactions"
    assert (await other_client.post(url, json={"kind": "😂"})).status_code == 404


async def _answer_with(client, item_id, data, caption=None):
    query = {"caption": caption} if caption else {}
    return await client.post(
        f"/api/feed/{item_id}/comments/photo",
        content=data,
        headers={"Content-Type": "image/jpeg"},
        params=query,
    )


async def test_a_post_can_be_answered_with_a_picture(client, other_client, crew, member):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    response = await _answer_with(other_client, item_id, JPEG, "Look at this")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["body"] == "Look at this"
    picture = await client.get(body["photo_url"])
    assert picture.status_code == 200
    assert picture.headers["content-type"] == "image/jpeg"
    assert picture.content.startswith(b"\xff\xd8\xff")
    item = (await client.get("/api/feed")).json()["items"][0]
    assert item["comments"][0]["photo_url"] == body["photo_url"]
    inbox = (await client.get("/api/notifications")).json()["items"]
    assert "n_comment" in [n["key"] for n in inbox]


async def test_a_picture_answer_is_cleaned_and_named_neutrally(client, other_client, crew, member):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    exif = Image.Exif()
    exif[0x013B] = "Secret author"
    body = (await _answer_with(other_client, item_id, picture(exif=exif))).json()
    served = await client.get(body["photo_url"])
    assert b"Secret author" not in served.content
    assert re.fullmatch(
        r'inline; filename="gymbros-[0-9a-f]{24}\.jpg"', served.headers["content-disposition"]
    )


async def test_only_the_crew_sees_a_picture_answer(client, other_client, member, db_session):
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][0]["id"]
    url = (await _answer_with(client, item_id, JPEG)).json()["photo_url"]
    await _someone_in_another_crew(other_client, db_session)
    assert (await other_client.get(url)).status_code == 404
    assert (await _answer_with(other_client, item_id, JPEG)).status_code == 404


async def test_a_picture_answer_has_to_be_a_picture(client, member):
    await finish(client)
    item_id = (await client.get("/api/feed")).json()["items"][0]["id"]
    assert (await _answer_with(client, item_id, b"not a picture")).status_code == 415
    assert (await client.get("/api/feed")).json()["items"][0]["comments"] == []


async def test_a_reaction_says_who_else_used_it_oldest_first(client, other_client, crew, member):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    url = f"/api/feed/{item_id}/reactions"
    await other_client.post(url, json={"kind": "🔥"})
    mine = (await client.post(url, json={"kind": "🔥"})).json()["emoji"]
    assert mine == [{"emoji": "🔥", "count": 2, "mine": True, "names": ["Maxo"]}]
    theirs = (await other_client.get("/api/feed")).json()["items"][0]["reactions"]["emoji"]
    assert theirs == [{"emoji": "🔥", "count": 2, "mine": True, "names": ["Gabi"]}]


async def test_a_comment_reaction_says_who_used_it_too(client, other_client, crew, member):
    item_id = await _post_by_gabi_with_maxo_watching(client, other_client, crew)
    comment = (await client.post(f"/api/feed/{item_id}/comments", json={"body": "Hi"})).json()
    url = f"/api/feed/comments/{comment['id']}/reactions"
    await other_client.post(url, json={"kind": "😂"})
    body = (await client.post(url, json={"kind": "😂"})).json()
    assert body["emoji"] == [{"emoji": "😂", "count": 2, "mine": True, "names": ["Maxo"]}]
