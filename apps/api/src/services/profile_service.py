"""The signed-in user's profile: read it with its crew, change name, color or language."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from db.repositories.crew_repository import CrewRepository
from db.repositories.user_repository import UserRepository
from db.tables.crew import Crew
from db.tables.user import User
from services.avatar_text import clean_avatar_text
from services.errors import DeleteNotConfirmed, TermsOutdated
from services.profile_rules import derive_initials


@dataclass(frozen=True, slots=True)
class Profile:
    """A user and the crew they belong to (None until they join one)."""

    user: User
    crew: Crew | None
    is_admin: bool = False
    # Whether the account accepted the terms as they are now, and which version that is.
    terms_accepted: bool = False
    terms_version: str = ""


@dataclass(frozen=True, slots=True)
class ProfileChanges:
    """Fields the user may change. None means unchanged."""

    display_name: str | None = None
    initials: str | None = None
    color: str | None = None
    language: str | None = None
    email_updates: bool | None = None


class ProfileService:
    """Reads and updates profiles."""

    def __init__(
        self,
        users: UserRepository,
        crews: CrewRepository,
        admin_emails: frozenset[str] = frozenset(),
        terms_version: str = "",
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._users = users
        self._crews = crews
        self._admin_emails = admin_emails
        self._terms_version = terms_version
        self._now = now

    async def get(self, user: User) -> Profile:
        """The user with their crew."""
        return Profile(
            user=user,
            crew=await self._crews.get_crew_of(user.id),
            is_admin=user.email.lower() in self._admin_emails,
            terms_accepted=user.terms_accepted_version == self._terms_version,
            terms_version=self._terms_version,
        )

    async def accept_terms(self, user: User, version: str) -> Profile:
        """Record that the account accepted these terms, now. Only the current version can be
        accepted, so an app showing older terms can't record agreement to newer ones."""
        if version != self._terms_version:
            raise TermsOutdated(version)
        user.terms_accepted_version = version
        user.terms_accepted_at = self._now()
        await self._users.save(user)
        return await self.get(user)

    async def delete(self, user: User, confirm_email: str) -> None:
        """Delete the account and everything in it, once its email has been typed to confirm."""
        if confirm_email.strip().lower() != user.email.lower():
            raise DeleteNotConfirmed(str(user.id))
        await self._users.delete(user)

    async def update(self, user: User, changes: ProfileChanges) -> Profile:
        """Apply the changes. A new name changes your characters only if you never chose any."""
        if changes.display_name is not None:
            derived = user.initials == derive_initials(user.display_name)
            user.display_name = changes.display_name.strip()
            if derived:
                user.initials = derive_initials(user.display_name)
        if changes.initials is not None:
            user.initials = clean_avatar_text(changes.initials)
        if changes.color is not None:
            user.color = changes.color.lower()
        if changes.language is not None:
            user.language = changes.language
        if changes.email_updates is not None:
            user.email_updates = changes.email_updates
        await self._users.save(user)
        return await self.get(user)
