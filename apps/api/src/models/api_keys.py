"""API keys: what their owner sees, and the one time the key itself is shown."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

KeyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class CreateApiKeyRequest(BaseModel):
    """A name to recognise the key by, whether it can write, and when it stops working."""

    name: KeyName
    can_write: bool = False
    # Days until it stops working; null: until revoked.
    expires_in_days: Literal[30, 90, 365] | None = 90


class ApiKeyModel(BaseModel):
    """A key, without the key itself."""

    id: uuid.UUID
    name: str
    hint: str = Field(description="The key's last 4 characters.")
    can_write: bool
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime | None


class NewApiKeyResponse(ApiKeyModel):
    """The new key. `token` is shown this once and can't be seen again."""

    token: str
