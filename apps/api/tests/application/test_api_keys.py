"""API keys: made and revoked by their owner, shown once, stored hashed, and only good on the
agent routes. A revoked or expired key is refused on the next request."""

from datetime import timedelta

from sqlalchemy import select

from clock import utc_now
from db.tables.api_key import ApiKey
from services.rate_limit import RateLimiter
from tests.application.agent_helpers import accept_terms, bearer, make_key
from tests.application.conftest import register_on


async def test_making_a_key_needs_the_terms_accepted(client, member):
    response = await client.post("/api/me/api-keys", json={"name": "Claude"})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "terms_not_accepted"


async def test_making_a_key_needs_a_session(client):
    assert (await client.post("/api/me/api-keys", json={"name": "Claude"})).status_code == 401


async def test_a_new_key_is_shown_once_and_stored_hashed(client, member, db_session):
    await accept_terms(client)
    created = await make_key(client)
    token = created["token"]
    assert token.startswith("gbk_") and len(token) > 40
    assert created["hint"] == token[-4:]
    listed = (await client.get("/api/me/api-keys")).json()
    assert [key["id"] for key in listed] == [created["id"]]
    assert "token" not in listed[0]
    stored = (await db_session.execute(select(ApiKey))).scalars().one()
    assert token not in (stored.token_hash, stored.hint * 20)
    assert len(stored.token_hash) == 64


async def test_keys_expire_in_90_days_unless_asked_otherwise(client, member):
    await accept_terms(client)
    default = await make_key(client)
    forever = await make_key(client, expires_in_days=None)
    assert default["expires_at"] is not None
    assert forever["expires_at"] is None
    bad = await client.post("/api/me/api-keys", json={"name": "x", "expires_in_days": 7})
    assert bad.status_code == 422


async def test_an_account_has_at_most_ten_keys(client, member):
    await accept_terms(client)
    for n in range(10):
        await make_key(client, name=f"key {n}")
    response = await client.post("/api/me/api-keys", json={"name": "one more"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "too_many_api_keys"


async def test_a_key_works_on_the_agent_routes(client, member):
    await accept_terms(client)
    token = (await make_key(client))["token"]
    response = await client.get("/api/agent/me", headers=bearer(token))
    assert response.status_code == 200
    assert response.json()["display_name"] == "Gabi"
    assert response.json()["can_write"] is True


async def test_revoking_a_key_cuts_access_at_once(client, member):
    await accept_terms(client)
    created = await make_key(client)
    assert (await client.get("/api/agent/me", headers=bearer(created["token"]))).status_code == 200
    assert (await client.delete(f"/api/me/api-keys/{created['id']}")).status_code == 204
    response = await client.get("/api/agent/me", headers=bearer(created["token"]))
    assert response.status_code == 401
    assert (await client.get("/api/me/api-keys")).json() == []


async def test_only_the_owner_can_revoke_a_key(client, other_client, member):
    await accept_terms(client)
    created = await make_key(client)
    await register_on(other_client, "santi@example.com", "IRONRIDGE")
    response = await other_client.delete(f"/api/me/api-keys/{created['id']}")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "api_key_not_found"
    assert (await client.get("/api/agent/me", headers=bearer(created["token"]))).status_code == 200


async def test_an_expired_key_is_refused(client, member, db_session):
    await accept_terms(client)
    created = await make_key(client, expires_in_days=30)
    key = (await db_session.execute(select(ApiKey))).scalars().one()
    key.expires_at = utc_now() - timedelta(seconds=1)
    await db_session.flush()
    assert (await client.get("/api/agent/me", headers=bearer(created["token"]))).status_code == 401


async def test_unknown_and_malformed_keys_are_refused(client, member):
    for header in ({}, bearer("gbk_nope"), bearer("not-a-key"), {"Authorization": "Basic x"}):
        assert (await client.get("/api/agent/me", headers=header)).status_code == 401


async def test_a_session_does_not_open_the_agent_routes(client, member):
    await accept_terms(client)
    assert (await client.get("/api/agent/me")).status_code == 401


async def test_a_key_does_not_open_the_rest_of_the_api(client, other_client, member):
    await accept_terms(client)
    token = (await make_key(client))["token"]
    for path in ("/api/me", "/api/me/api-keys", "/api/feed", "/api/me/export"):
        assert (await other_client.get(path, headers=bearer(token))).status_code == 401, path
    made = await other_client.post("/api/me/api-keys", json={"name": "x"}, headers=bearer(token))
    assert made.status_code == 401


async def test_a_key_stops_working_if_the_terms_change(client, member, monkeypatch):
    await accept_terms(client)
    token = (await make_key(client))["token"]
    monkeypatch.setattr("dependencies.settings.legal_terms_version", "2099-01-01")
    response = await client.get("/api/agent/me", headers=bearer(token))
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "terms_not_accepted"


async def test_a_key_is_rate_limited(client, member, monkeypatch):
    await accept_terms(client)
    token = (await make_key(client))["token"]
    monkeypatch.setattr("dependencies.agent_rate_limiter", RateLimiter(2, 60, lambda: 0.0))
    assert (await client.get("/api/agent/me", headers=bearer(token))).status_code == 200
    assert (await client.get("/api/agent/me", headers=bearer(token))).status_code == 200
    response = await client.get("/api/agent/me", headers=bearer(token))
    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "rate_limited"


async def test_deleting_the_account_deletes_its_keys(client, member, db_session):
    await accept_terms(client)
    await make_key(client)
    deleted = await client.post("/api/me/delete", json={"confirm_email": "gabi@example.com"})
    assert deleted.status_code == 204
    assert (await db_session.execute(select(ApiKey))).scalars().all() == []
