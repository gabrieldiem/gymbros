"""The agent API: what an AI agent reads and logs with a key, scored by the server like the app."""

from tests.application.agent_helpers import BENCH, accept_terms, bearer, make_key


async def agent_key(client, **overrides) -> dict[str, str]:
    await accept_terms(client)
    return bearer((await make_key(client, **overrides))["token"])


async def test_whoami_says_today_and_the_days_a_workout_can_be_logged_for(client, member):
    me = (await client.get("/api/agent/me", headers=await agent_key(client))).json()
    assert me["crew"] == "Iron Ridge"
    assert me["loggable_days"][0] == me["today"]
    assert me["key_name"] == "Claude"
    assert me["display_name"] == "Gabi"
    assert me["can_write"] is True


async def test_exercises_are_found_by_english_or_spanish_words(client, member):
    headers = await agent_key(client)
    found = (await client.get("/api/agent/exercises?q=bench", headers=headers)).json()
    assert "bench" in [e["id"] for e in found]
    spanish = (await client.get("/api/agent/exercises?q=sentadilla", headers=headers)).json()
    assert "squat" in [e["id"] for e in spanish]
    cardio = (await client.get("/api/agent/exercises?kind=cardio", headers=headers)).json()
    assert cardio and {e["kind"] for e in cardio} == {"cardio"}


async def test_routines_and_stats_are_readable(client, member):
    headers = await agent_key(client)
    routines = (await client.get("/api/agent/routines", headers=headers)).json()
    assert "push" in [r["id"] for r in routines]
    assert (await client.get("/api/agent/stats", headers=headers)).status_code == 200
    climb = (await client.get("/api/agent/climb?mode=week", headers=headers)).json()
    assert climb["mode"] == "week"


async def test_a_logged_workout_is_scored_and_shows_up_like_any_other(client, member):
    headers = await agent_key(client)
    body = {"routine_id": "push", "exercises": [BENCH], "duration_minutes": 50}
    preview = (await client.post("/api/agent/workouts/preview", json=body, headers=headers)).json()
    response = await client.post("/api/agent/workouts", json=body, headers=headers)
    assert response.status_code == 201
    finished = response.json()
    scored = [item for item in finished["line_items"] if item["key"] != "ln_badge"]
    assert scored == preview["line_items"]  # Badges and quests are paid on top, when it's saved.
    assert "ln_badge" in [item["key"] for item in finished["line_items"]]
    recent = (await client.get("/api/agent/workouts", headers=headers)).json()
    assert len(recent) == 1
    assert recent[0]["exercises"][0]["sets"][0]["load_kg"] == 80
    detail = await client.get(f"/api/agent/workouts/{recent[0]['id']}", headers=headers)
    assert detail.status_code == 200
    assert (await client.get("/api/workouts/week")).json()["workouts"] == 1
    assert (await client.get("/api/workouts/active")).json() is None
    feed = (await client.get("/api/feed")).json()
    assert feed["items"][0]["kind"] == "workout"


async def test_a_read_only_key_previews_but_cannot_log(client, member):
    headers = await agent_key(client, can_write=False)
    body = {"exercises": [BENCH]}
    preview = (await client.post("/api/agent/workouts/preview", json=body, headers=headers)).json()
    assert preview["total"] > 0
    assert "ln_show" in [item["key"] for item in preview["line_items"]]
    workout = await client.post("/api/agent/workouts", json={"exercises": [BENCH]}, headers=headers)
    assert workout.status_code == 403
    assert workout.json()["detail"]["code"] == "api_key_read_only"
    me = (await client.get("/api/agent/me", headers=headers)).json()
    steps = await client.post(
        "/api/agent/steps", json={"start_date": me["today"], "steps": 5000}, headers=headers
    )
    assert steps.status_code == 403
    assert (await client.get("/api/agent/workouts", headers=headers)).json() == []


async def test_a_workout_on_a_day_it_cannot_be_logged_for_is_refused(client, member):
    headers = await agent_key(client)
    body = {"exercises": [BENCH], "performed_on": "2020-01-01"}
    response = await client.post("/api/agent/workouts", json=body, headers=headers)
    assert response.status_code == 422
    assert response.json() == {"detail": {"code": "workout_date_out_of_range"}}
    assert (await client.get("/api/agent/workouts", headers=headers)).json() == []


async def test_an_unknown_exercise_is_refused(client, member):
    headers = await agent_key(client)
    body = {"exercises": [{"exercise_id": "levitation", "sets": [{"reps": 5}]}]}
    response = await client.post("/api/agent/workouts", json=body, headers=headers)
    assert response.status_code == 422
    assert response.json() == {"detail": {"code": "unknown_exercise"}}
    assert (await client.get("/api/agent/workouts", headers=headers)).json() == []


async def test_steps_are_logged_and_paid(client, member):
    headers = await agent_key(client)
    me = (await client.get("/api/agent/me", headers=headers)).json()
    body = {"start_date": me["today"], "steps": 12000}
    response = await client.post("/api/agent/steps", json=body, headers=headers)
    assert response.status_code == 201
    assert response.json()["steps"] == 12000
    again = await client.post("/api/agent/steps", json=body, headers=headers)
    assert again.status_code == 409


async def test_a_key_of_someone_without_a_crew_answers_not_in_crew(client, register):
    await register()
    headers = await agent_key(client)
    response = await client.get("/api/agent/me", headers=headers)
    assert response.status_code == 403
