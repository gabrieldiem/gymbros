"""SQL for API keys."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.tables.api_key import ApiKey


class ApiKeyRepository:
    """Reads and writes `api_keys`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, key: ApiKey) -> ApiKey:
        """Store a new key."""
        self._session.add(key)
        await self._session.flush()
        await self._session.refresh(key)
        return key

    async def for_user(self, user_id: uuid.UUID) -> list[ApiKey]:
        """Someone's keys, newest first."""
        result = await self._session.execute(
            select(ApiKey).where(ApiKey.user_id == user_id).order_by(ApiKey.created_at.desc())
        )
        return list(result.scalars())

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        """How many keys someone has."""
        result = await self._session.execute(
            select(func.count()).select_from(ApiKey).where(ApiKey.user_id == user_id)
        )
        return int(result.scalar_one())

    async def by_hash(self, token_hash: str) -> ApiKey | None:
        """The key with this hash, if it exists (revoked keys don't)."""
        result = await self._session.execute(select(ApiKey).where(ApiKey.token_hash == token_hash))
        return result.scalar_one_or_none()

    async def delete(self, user_id: uuid.UUID, key_id: uuid.UUID) -> bool:
        """Revoke one of this user's keys. False if they have no such key."""
        result = await self._session.execute(
            delete(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user_id)
        )
        return bool(getattr(result, "rowcount", 0))

    async def touch(self, key_id: uuid.UUID, now: datetime) -> None:
        """Record when the key was last used."""
        await self._session.execute(
            update(ApiKey).where(ApiKey.id == key_id).values(last_used_at=now)
        )
