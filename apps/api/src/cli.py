"""Operator commands. Run from the api's src directory (in the container: /app).

python cli.py seed-demo                                   # the five-person demo crew
python cli.py seed-e2e                                    # rebuild the e2e crews (one per viewport)
python cli.py create-crew "ATUS" America/Argentina/Buenos_Aires
python cli.py migrate                                     # what the production image runs on start
"""

import argparse
import asyncio
import sys
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from clock import utc_now
from db.repositories.crew_repository import CrewRepository
from db.repositories.feed_repository import FeedRepository
from db.repositories.personal_record_repository import PersonalRecordRepository
from db.repositories.point_event_repository import PointEventRepository
from db.repositories.step_repository import StepRepository
from db.repositories.user_repository import UserRepository
from db.repositories.workout_repository import WorkoutRepository
from db.migrate import run_migrations
from db.repositories.badge_repository import BadgeRepository
from dependencies import build_badge_service, session_factory, settings
from services.crew_service import CrewService
from services.demo_seed_service import DemoSeedService, SeedRepositories, load_demo_crew
from services.e2e_crews import E2E_PROJECTS, e2e_crew
from services.errors import DomainError


def build_demo_seed(session: AsyncSession, data: dict[str, Any] | None = None) -> DemoSeedService:
    """The demo seed (or another crew built from `data`) wired to a session and the settings."""
    repos = SeedRepositories(
        users=UserRepository(session),
        crews=CrewRepository(session),
        workouts=WorkoutRepository(session),
        events=PointEventRepository(session),
        records=PersonalRecordRepository(session),
        feed=FeedRepository(session),
        steps=StepRepository(session),
    )
    return DemoSeedService(
        repos,
        utc_now,
        weekly_target=settings.game_weekly_target,
        bodyweight_kg=settings.game_bodyweight_kg,
        steps_pay=(settings.scoring_steps_per_point, settings.scoring_steps_daily_cap),
        data=data,
        badges=(build_badge_service(session), BadgeRepository(session)),
        terms_version=settings.legal_terms_version,
    )


async def seed_demo(reset: bool) -> str:
    """Create the demo crew, members and history; report what was created."""
    async with session_factory() as session, session.begin():
        service = build_demo_seed(session)
        if reset:
            await service.reset()
        result = await service.seed()
    created = ", ".join(result.created_members) or "nobody new"
    return f"Demo crew {result.crew.name!r} (invite code {result.crew.invite_code}): {created}"


async def seed_e2e() -> str:
    """Delete and rebuild one e2e crew per Playwright project, so every run starts clean."""
    invites = []
    async with session_factory() as session, session.begin():
        for project in E2E_PROJECTS:
            service = build_demo_seed(session, e2e_crew(load_demo_crew(), project))
            await service.reset()
            invites.append((await service.seed()).crew.invite_code)
    return f"E2E crews rebuilt: {', '.join(invites)}"


async def create_crew(name: str, time_zone: str) -> str:
    """Create a crew and print its invite code."""
    async with session_factory() as session, session.begin():
        crew = await CrewService(CrewRepository(session)).create(name, time_zone)
    return f"Crew {crew.name!r} created. Invite code: {crew.invite_code}"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cli.py", description="GYMBROS operator commands")
    commands = parser.add_subparsers(dest="command", required=True)
    seed = commands.add_parser("seed-demo", help="Create the demo crew with history (not in prod)")
    seed.add_argument("--reset", action="store_true", help="Delete the demo crew first")
    commands.add_parser("seed-e2e", help="Rebuild the e2e crews from the demo data (not in prod)")
    commands.add_parser("migrate", help="Upgrade the database, unless it is already ahead")
    create = commands.add_parser("create-crew", help="Create a crew and print its invite code")
    create.add_argument("name")
    create.add_argument("time_zone", help="IANA name, e.g. America/Argentina/Buenos_Aires")
    return parser


def main(argv: list[str]) -> int:
    """Entry point. Returns the process exit code."""
    args = _parser().parse_args(argv)
    if args.command == "migrate":
        run_migrations()
        return 0
    if args.command in ("seed-demo", "seed-e2e") and settings.app_env == "production":
        print("Refusing to seed demo accounts in production.", file=sys.stderr)
        return 1
    try:
        if args.command == "seed-demo":
            message = asyncio.run(seed_demo(args.reset))
        elif args.command == "seed-e2e":
            message = asyncio.run(seed_e2e())
        else:
            message = asyncio.run(create_crew(args.name, args.time_zone))
    except DomainError as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
