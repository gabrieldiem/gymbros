"""Your API keys: create, list and revoke them. Only with a signed-in session, never a key, so a
key can't make more keys or keep itself alive."""

import uuid

from fastapi import APIRouter, Depends, status

from dependencies import get_api_key_service, get_current_user
from db.tables.api_key import ApiKey
from db.tables.user import User
from models.api_keys import ApiKeyModel, CreateApiKeyRequest, NewApiKeyResponse
from models.errors import error_responses
from services.api_keys import ApiKeyService, KeyRequest

router = APIRouter(prefix="/me/api-keys", tags=["AI agents"])


def _model(key: ApiKey) -> ApiKeyModel:
    return ApiKeyModel(
        id=key.id,
        name=key.name,
        hint=key.hint,
        can_write=key.can_write,
        created_at=key.created_at,
        last_used_at=key.last_used_at,
        expires_at=key.expires_at,
    )


@router.get("", response_model=list[ApiKeyModel], responses=error_responses(401))
async def list_api_keys(
    user: User = Depends(get_current_user),
    keys: ApiKeyService = Depends(get_api_key_service),
) -> list[ApiKeyModel]:
    """Your keys, newest first. The keys themselves are never shown again."""
    return [_model(key) for key in await keys.list(user)]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=NewApiKeyResponse,
    responses=error_responses(401, 403, 409),
)
async def create_api_key(
    body: CreateApiKeyRequest,
    user: User = Depends(get_current_user),
    keys: ApiKeyService = Depends(get_api_key_service),
) -> NewApiKeyResponse:
    """A new key for an AI agent or script. `token` is in this answer only: copy it now."""
    new = await keys.create(user, KeyRequest(body.name, body.can_write, body.expires_in_days))
    return NewApiKeyResponse(**_model(new.key).model_dump(), token=new.token)


@router.delete(
    "/{key_id}", status_code=status.HTTP_204_NO_CONTENT, responses=error_responses(401, 404)
)
async def revoke_api_key(
    key_id: uuid.UUID,
    user: User = Depends(get_current_user),
    keys: ApiKeyService = Depends(get_api_key_service),
) -> None:
    """Revoke a key: from now on every request with it is refused."""
    await keys.revoke(user, key_id)
