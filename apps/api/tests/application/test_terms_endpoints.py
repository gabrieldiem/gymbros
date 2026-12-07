"""Accepting the terms: everyone is asked once per version, and the time is recorded."""

from settings import Settings

CURRENT = Settings.get_settings().legal_terms_version


async def test_a_new_account_has_not_accepted_the_terms(client, member):
    me = (await client.get("/api/me")).json()
    assert me["terms_accepted"] is False
    assert me["terms_version"] == CURRENT


async def test_accepting_the_current_terms_is_recorded(client, member):
    response = await client.post("/api/me/terms", json={"version": CURRENT})
    assert response.status_code == 200
    assert response.json()["terms_accepted"] is True
    assert (await client.get("/api/me")).json()["terms_accepted"] is True
    account = (await client.get("/api/me/export")).json()["account"]
    assert account["terms_accepted_version"] == CURRENT
    assert account["terms_accepted_at"] is not None


async def test_older_terms_cannot_be_accepted(client, member):
    response = await client.post("/api/me/terms", json={"version": "2020-01-01"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "terms_outdated"
    assert (await client.get("/api/me")).json()["terms_accepted"] is False


async def test_accepting_needs_a_session(client):
    assert (await client.post("/api/me/terms", json={"version": CURRENT})).status_code == 401
