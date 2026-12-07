"""Domain objects → API models."""

from models.avatar import avatar_url
from models.me import CrewResponse, MeResponse
from services.profile_service import Profile


def to_me_response(profile: Profile) -> MeResponse:
    """Build the /api/me body from a user and their crew."""
    user = profile.user
    crew = CrewResponse.model_validate(profile.crew) if profile.crew else None
    return MeResponse.model_validate(
        {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "initials": user.initials,
            "avatar_url": avatar_url(user),
            "color": user.color,
            "language": user.language,
            "email_updates": user.email_updates,
            "crew": crew,
            "is_admin": profile.is_admin,
            "terms_accepted": profile.terms_accepted,
            "terms_version": profile.terms_version,
        }
    )
