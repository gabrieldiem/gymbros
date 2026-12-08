"""workout_sets: one set of one exercise inside a workout."""

# astroid mis-infers `Mapped` as unsubscriptable for these modules in a full-package run, in
# some file orders only (GYM-49), so the suppression can look useless. Typing is checked by mypy.
# pylint: disable=unsubscriptable-object,useless-suppression

import uuid

from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class WorkoutSet(Base):  # pylint: disable=too-few-public-methods
    """Load + reps, or minutes + km for cardio. `done` once checked off."""

    __tablename__ = "workout_sets"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workout_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workouts.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[str] = mapped_column(String(32), index=True)
    # What the member called it, on a custom exercise.
    custom_name: Mapped[str | None] = mapped_column(String(60))
    exercise_position: Mapped[int] = mapped_column(Integer)
    set_position: Mapped[int] = mapped_column(Integer)
    # The whole weight, bar included: what scoring reads. The logger shows it as disks + bar.
    load_kg: Mapped[float | None] = mapped_column(Float)
    bar_kg: Mapped[float | None] = mapped_column(Float)
    reps: Mapped[int | None] = mapped_column(Integer)
    minutes: Mapped[int | None] = mapped_column(Integer)
    km: Mapped[float | None] = mapped_column(Float)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
