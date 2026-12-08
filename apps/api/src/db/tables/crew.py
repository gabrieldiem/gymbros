"""crews: the group of friends that climbs together."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run, in
# some file orders only (GYM-49), so the suppression can look useless. Typing is checked by mypy.
# pylint: disable=unsubscriptable-object,useless-suppression

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Crew(Base):  # pylint: disable=too-few-public-methods
    """A crew. Weeks are computed in its IANA `time_zone`."""

    __tablename__ = "crews"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(40))
    time_zone: Mapped[str] = mapped_column(String(64))
    invite_code: Mapped[str] = mapped_column(String(12), unique=True)
    # How many people joined with this code, and its optional limits. None means no limit.
    invite_uses: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    invite_max_uses: Mapped[int | None] = mapped_column(Integer)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
