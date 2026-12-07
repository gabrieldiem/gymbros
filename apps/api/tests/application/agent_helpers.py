"""Shared steps for the agent API tests: accept the terms and make a key."""

from settings import Settings

CURRENT_TERMS = Settings.get_settings().legal_terms_version
BENCH = {
    "exercise_id": "bench",
    "sets": [{"weight_kg": 80, "reps": 5}, {"weight_kg": 80, "reps": 5}],
}


async def accept_terms(client) -> None:
    """Accept the current terms on the signed-in client."""
    assert (await client.post("/api/me/terms", json={"version": CURRENT_TERMS})).status_code == 200


async def make_key(client, **overrides) -> dict:
    """A new key for the signed-in member, who must have accepted the terms."""
    body = {"name": "Claude", "can_write": True, **overrides}
    response = await client.post("/api/me/api-keys", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def bearer(token: str) -> dict[str, str]:
    """The header an agent sends."""
    return {"Authorization": f"Bearer {token}"}
