"""The demo seed creates the prototype crew once and is safe to re-run.

Seeding the whole demo history takes seconds, so each test seeds once and checks what that run
leaves behind."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from cli import build_demo_seed
from clock import utc_now
from db.repositories.badge_repository import BadgeRepository
from db.repositories.crew_repository import CrewRepository
from db.repositories.feed_repository import FeedRepository
from db.repositories.point_event_repository import PointEventRepository
from db.repositories.step_repository import StepRepository
from db.repositories.user_repository import UserRepository
from db.tables.point_event import PointEvent
from services.demo_seed_service import DemoSeedService
from settings import Settings

# All-time points in the prototype, which the seeded standings reproduce.
PROTOTYPE_TOTALS = {"gabi": 3880, "maxo": 4310, "santi": 3725, "jose": 2950, "matex": 2210}


def _service(db_session) -> DemoSeedService:
    return build_demo_seed(db_session)


async def test_the_seed_builds_the_prototype_crew(db_session):
    result = await _service(db_session).seed()
    crews, users = CrewRepository(db_session), UserRepository(db_session)

    # The crew and its five members, with the current terms accepted and no password.
    assert result.crew.invite_code == "IRONRIDGE"
    assert result.created_members == ("gabi", "maxo", "santi", "jose", "matex")
    assert await crews.member_colors(result.crew.id) == {"volt", "red", "cyan", "pink", "violet"}
    maxo = await users.get_by_email("maxo@demo.gymbros.app")
    assert maxo is not None
    assert maxo.terms_accepted_version == Settings.get_settings().legal_terms_version
    assert maxo.terms_accepted_at is not None
    assert maxo.password_hash is None

    # The prototype's standings, with the badges the history earns paying nothing extra.
    totals = await PointEventRepository(db_session).totals_by_user(result.crew.id)
    for key, points in PROTOTYPE_TOTALS.items():
        member = await users.get_by_email(f"{key}@demo.gymbros.app")
        assert totals[member.id] == points
    assert {"first", "ironmonth", "legs"} <= set(
        await BadgeRepository(db_session).unlocked(maxo.id)
    )

    # Steps for everyone, already inside those totals, and today still open to log.
    entries = await StepRepository(db_session).in_crew(result.crew.id)
    assert {e.user_id for e in entries} == {u.id for u in await crews.members(result.crew.id)}
    assert all(e.points > 0 for e in entries)
    paid = await db_session.scalar(
        select(func.count()).select_from(PointEvent).where(PointEvent.step_entry_id.is_not(None))
    )
    assert paid == 0
    today = utc_now().astimezone(ZoneInfo(result.crew.time_zone)).date()
    assert max(e.end_date for e in entries) == today - timedelta(days=1)

    # Only recent steps are posted, and workouts stay on the feed.
    posts = await FeedRepository(db_session).page(result.crew.id, None, 20)
    steps = [p for p in posts if p.kind == "steps"]
    assert 0 < len(steps) <= 15
    assert any(p.kind == "workout" for p in posts)
    assert {"steps", "points", "days", "start_date", "end_date"} == set(steps[0].vars)


async def test_the_seed_is_idempotent_and_a_reset_removes_everything_it_made(db_session):
    service = _service(db_session)
    first = await service.seed()
    second = await service.seed()
    assert second.crew.id == first.crew.id
    assert second.created_members == ()

    await service.reset()
    await db_session.flush()
    db_session.expire_all()
    assert await CrewRepository(db_session).get_by_invite_code("IRONRIDGE") is None
    assert await UserRepository(db_session).get_by_email("gabi@demo.gymbros.app") is None
    assert await StepRepository(db_session).in_crew(first.crew.id) == []
    # Seeding again after a reset: test_e2e_crews.py::test_reseeding_an_e2e_crew_rebuilds_it.
