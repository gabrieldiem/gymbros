"""Personal API keys for AI agents and scripts: created and revoked by their owner, stored only
as an HMAC, valid only on the agent routes (`/api/agent`, `/api/mcp`), never on the rest."""

import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from db.repositories.api_key_repository import ApiKeyRepository
from db.repositories.user_repository import UserRepository
from db.tables.api_key import ApiKey
from db.tables.user import User
from services.errors import (
    ApiKeyNotFound,
    ApiKeyReadOnly,
    NotAuthenticated,
    RateLimited,
    TermsNotAccepted,
    TooManyApiKeys,
)
from services.rate_limit import RateLimiter
from services.session_tokens import SessionTokens

KEY_PREFIX = "gbk_"
MAX_KEYS = 10
EXPIRY_DAYS = (30, 90, 365)
# How often last_used_at is written, so a busy agent doesn't write on every request.
_TOUCH_EVERY = timedelta(minutes=1)


@dataclass(frozen=True, slots=True)
class NewApiKey:
    """A key just created. `token` is shown once and never stored."""

    key: ApiKey
    token: str


@dataclass(frozen=True, slots=True)
class AgentAccess:
    """Who a request with a key acts as, and what the key allows."""

    user: User
    key: ApiKey


@dataclass(frozen=True, slots=True)
class KeyRequest:
    """What a new key is for."""

    name: str
    can_write: bool
    expires_in_days: int | None


class ApiKeyService:
    """Creates, lists, revokes and checks API keys."""

    def __init__(  # pylint: disable=too-many-arguments,too-many-positional-arguments
        self,
        keys: ApiKeyRepository,
        users: UserRepository,
        tokens: SessionTokens,
        terms_version: str,
        now: Callable[[], datetime],
        limiter: RateLimiter,
    ) -> None:
        self._keys = keys
        self._users = users
        self._tokens = tokens
        self._terms_version = terms_version
        self._now = now
        self._limiter = limiter

    async def create(self, user: User, request: KeyRequest) -> NewApiKey:
        """A new key. Only for accounts that accepted the terms, and up to MAX_KEYS of them."""
        self._check_terms(user)
        if await self._keys.count_for_user(user.id) >= MAX_KEYS:
            raise TooManyApiKeys(str(user.id))
        token = KEY_PREFIX + secrets.token_urlsafe(32)
        expires = request.expires_in_days
        key = ApiKey(
            user_id=user.id,
            name=request.name.strip(),
            token_hash=self._tokens.hash(token),
            hint=token[-4:],
            can_write=request.can_write,
            expires_at=self._now() + timedelta(days=expires) if expires else None,
        )
        return NewApiKey(await self._keys.add(key), token)

    async def list(self, user: User) -> list[ApiKey]:
        """The account's keys, newest first."""
        return await self._keys.for_user(user.id)

    async def revoke(self, user: User, key_id: uuid.UUID) -> None:
        """Delete the key: the next request with it is refused."""
        if not await self._keys.delete(user.id, key_id):
            raise ApiKeyNotFound(str(key_id))

    async def authenticate(self, token: str | None) -> AgentAccess:
        """The account and key behind a request. Unknown, revoked or expired: NotAuthenticated."""
        if not token or not token.startswith(KEY_PREFIX):
            raise NotAuthenticated("no api key")
        key = await self._keys.by_hash(self._tokens.hash(token))
        now = self._now()
        if key is None or (key.expires_at is not None and key.expires_at <= now):
            raise NotAuthenticated("unknown or expired api key")
        if not self._limiter.allow(str(key.id)):
            raise RateLimited(str(key.id))
        user = await self._users.get(key.user_id)
        if user is None:
            raise NotAuthenticated("api key without an account")
        self._check_terms(user)
        if key.last_used_at is None or now - key.last_used_at >= _TOUCH_EVERY:
            await self._keys.touch(key.id, now)
        return AgentAccess(user, key)

    @staticmethod
    def require_write(access: AgentAccess) -> None:
        """Writing needs a key made for it."""
        if not access.key.can_write:
            raise ApiKeyReadOnly(str(access.key.id))

    def _check_terms(self, user: User) -> None:
        if user.terms_accepted_version != self._terms_version:
            raise TermsNotAccepted(str(user.id))
