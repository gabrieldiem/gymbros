"""Dependency injection module: module-level singletons plus `Depends` providers."""

import asyncio
import time
from functools import cache
from datetime import date, timedelta
from logging import Logger
from typing import AsyncIterator

from fastapi import Depends, Security
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from clients.google_oauth_client import GoogleOAuthClient
from clients.map_link_client import MapLinkClient
from clients.nominatim_client import NominatimClient
from clients.resend_client import ResendEmailClient
from clock import utc_now
from db.repositories.admin_repository import AdminRepository
from db.repositories.api_key_repository import ApiKeyRepository
from db.repositories.badge_repository import BadgeRepository
from db.repositories.comment_photo_repository import CommentPhotoRepository
from db.repositories.crew_repository import CrewRepository
from db.repositories.duel_repository import DuelRepository
from db.repositories.feed_repository import FeedRepository
from db.repositories.avatar_repository import AvatarRepository
from db.repositories.email_repository import EmailRepository
from db.repositories.feedback_repository import FeedbackRepository
from db.repositories.gym_repository import GymRepository
from db.repositories.notification_repository import NotificationRepository
from db.repositories.personal_record_repository import PersonalRecordRepository
from db.repositories.point_event_repository import PointEventRepository
from db.repositories.session_repository import SessionRepository
from db.repositories.step_repository import StepRepository
from db.repositories.user_repository import UserRepository
from db.repositories.weekly_event_repository import WeeklyEventRepository
from db.repositories.workout_photo_repository import WorkoutPhotoRepository
from db.repositories.workout_repository import WorkoutRepository
from db.repositories.workout_stats_repository import WorkoutStatsRepository
from db.tables.user import User
from initializers import init_logger
from routes.agent_tools import AgentServices, AgentTools
from services.activity_service import ActivityService
from services.admin_service import AdminService
from services.api_keys import AgentAccess, ApiKeyService
from services.errors import AdminRequired
from services.auth_service import AuthService
from services.badge_service import BadgeService
from services.bonus_service import BonusService
from services.catalog import load_catalog
from services.climb_rules import CampScale
from services.climb_service import ClimbService
from services.crew_service import CrewService
from services.duel_service import DuelService
from services.errors import NotInCrew
from services.feed_service import FeedService
from services.hall_of_fame_service import HallOfFameService
from services.avatar_service import AvatarService
from services.email_service import EmailLinks, EmailService
from services.export_service import ExportService
from services.feedback_service import FeedbackService
from services.gym_service import GymService
from services.inbox_service import InboxService
from services.me_stats_service import MeStatsService
from services.member import Member
from services.notifier import Notifier
from services.nudge_service import NudgeService
from services.google_identity import GoogleSignIn
from services.place_service import PlaceService
from services.places import MapLinkResolver, PlaceSearch
from services.profile_service import ProfileService
from services.quest_service import QuestService
from services.rate_limit import RateLimiter
from services.recap_service import RecapService
from services.scoring_context import ScoringContextBuilder
from services.scoring_types import ScoringRules
from services.session_tokens import SessionTokens
from services.steps_service import StepRules, StepsService
from services.welcome_email import EmailSender, GameNumbers
from services.workout_editor import WorkoutEditor
from services.workout_remover import WorkoutRemover
from services.training_now_service import TrainingNowService
from services.workout_finisher import WorkoutFinisher
from services.workout_photo_service import WorkoutPhotoService
from services.workout_service import WorkoutService
from services.weekly_event_calendar import WeeklyEventCalendar
from services.weekly_events import parse_rotation
from services.whats_new import load_whats_new
from settings import Settings

settings: Settings = Settings.get_settings()
logger: Logger = init_logger(settings)
engine: AsyncEngine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
)
session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)
session_tokens = SessionTokens(settings.session_secret)
# Checked at import, so a rotation naming an event that doesn't exist stops the api from starting.
weekly_event_rotation = parse_rotation(settings.game_weekly_events)
weekly_event_anchor = date.fromisoformat(settings.game_weekly_event_anchor)


def get_settings() -> Settings:
    """FastAPI dependency provider for Settings."""
    return settings


def get_engine() -> AsyncEngine:
    """FastAPI dependency provider for the database engine."""
    return engine


async def get_session() -> AsyncIterator[AsyncSession]:
    """One session per request. Commits on success, rolls back on error."""
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise


DIGEST_CHECK_SECONDS = 600

# scope="function" commits before the response goes out. With the default the commit comes after
# it: a client could read stale data right away, and a failed commit would still have said 200.
DB_SESSION = Depends(get_session, scope="function")


def get_crew_service(session: AsyncSession = DB_SESSION) -> CrewService:
    """FastAPI dependency provider for CrewService."""
    return CrewService(CrewRepository(session))


@cache
def get_place_search() -> PlaceSearch:
    """Searching places. One per process: it holds the wait between requests and the cache."""
    return NominatimClient(settings.public_url)


def get_map_link_resolver() -> MapLinkResolver:
    """Following short map links."""
    return MapLinkClient()


def get_place_service(
    search: PlaceSearch = Depends(get_place_search),
    resolver: MapLinkResolver = Depends(get_map_link_resolver),
) -> PlaceService:
    """FastAPI dependency provider for PlaceService."""
    return PlaceService(search, resolver)


def get_avatar_service(session: AsyncSession = DB_SESSION) -> AvatarService:
    """FastAPI dependency provider for AvatarService."""
    return AvatarService(
        (AvatarRepository(session), UserRepository(session), CrewRepository(session)),
        utc_now,
        admin_emails=settings.admin_emails,
    )


def get_workout_photo_service(session: AsyncSession = DB_SESSION) -> WorkoutPhotoService:
    """FastAPI dependency provider for WorkoutPhotoService."""
    return WorkoutPhotoService(WorkoutPhotoRepository(session), WorkoutRepository(session), utc_now)


def get_feedback_service(session: AsyncSession = DB_SESSION) -> FeedbackService:
    """FastAPI dependency provider for FeedbackService."""
    return FeedbackService(FeedbackRepository(session), AdminRepository(session), utc_now)


def get_export_service(session: AsyncSession = DB_SESSION) -> ExportService:
    """FastAPI dependency provider for ExportService."""
    return ExportService(
        (
            WorkoutRepository(session),
            PointEventRepository(session),
            PersonalRecordRepository(session),
            GymRepository(session),
            CrewRepository(session),
            StepRepository(session),
        ),
        utc_now,
    )


def get_gym_service(session: AsyncSession = DB_SESSION) -> GymService:
    """FastAPI dependency provider for GymService."""
    return GymService(GymRepository(session), utc_now)


def get_profile_service(session: AsyncSession = DB_SESSION) -> ProfileService:
    """FastAPI dependency provider for ProfileService."""
    return ProfileService(
        UserRepository(session),
        CrewRepository(session),
        settings.admin_emails,
        terms_version=settings.legal_terms_version,
        now=utc_now,
    )


def build_auth_service(session: AsyncSession) -> AuthService:
    """AuthService wired to a session. Also used by the CLI."""
    return AuthService(
        users=UserRepository(session),
        sessions=SessionRepository(session),
        crews=CrewService(CrewRepository(session)),
        tokens=session_tokens,
        session_ttl=timedelta(days=settings.session_max_age_days),
        now=utc_now,
    )


def get_google_sign_in() -> GoogleSignIn | None:
    """FastAPI dependency provider for the Google client; None until it has credentials."""
    if not settings.google_enabled:
        return None
    return GoogleOAuthClient(
        settings.google_client_id,
        settings.google_client_secret,
        f"{settings.public_url}/api/auth/google/callback",
        utc_now,
    )


def get_email_sender() -> EmailSender:
    """FastAPI dependency provider for sending email."""
    return ResendEmailClient(settings.resend_api_key, settings.email_from, logger)


def get_auth_service(session: AsyncSession = DB_SESSION) -> AuthService:
    """FastAPI dependency provider for AuthService."""
    return build_auth_service(session)


# How a request proves its session, as the OpenAPI spec shows it. The app sends the cookie;
# Swagger's Authorize and tools like curl send the same token as a Bearer header, because a page
# can't set a Cookie header. Either way it's one session, checked the same way.
_SESSION_COOKIE = APIKeyCookie(
    name=settings.session_cookie_name,
    scheme_name="session cookie",
    description="Set when you sign in with Google. Same-origin requests send it on their own.",
    auto_error=False,
)
_SESSION_BEARER = HTTPBearer(
    scheme_name="session token",
    description=f"The value of your {settings.session_cookie_name} cookie, as a Bearer token.",
    auto_error=False,
)


def get_session_token(
    cookie: str | None = Security(_SESSION_COOKIE),
    bearer: HTTPAuthorizationCredentials | None = Security(_SESSION_BEARER),
) -> str | None:
    """The raw session token. A Bearer header wins over the cookie, so a token pasted into Swagger's
    Authorize is the one used even in a browser that's signed in as someone else."""
    return bearer.credentials if bearer else cookie


async def get_current_user(
    token: str | None = Depends(get_session_token),
    auth: AuthService = Depends(get_auth_service),
) -> User:
    """The signed-in user. Raises NotAuthenticated (→ 401) without a valid session."""
    return await auth.authenticate(token)


async def get_current_member(
    user: User = Depends(get_current_user), session: AsyncSession = DB_SESSION
) -> Member:
    """The signed-in user with their crew. Raises NotInCrew (→ 403) before they join one."""
    crew = await CrewRepository(session).get_crew_of(user.id)
    if crew is None:
        raise NotInCrew(str(user.id))
    return Member(user=user, crew=crew)


async def get_current_admin(user: User = Depends(get_current_user)) -> User:
    """The signed-in admin. Raises AdminRequired (→ 403) for everyone else."""
    if not settings.is_admin(user.email):
        raise AdminRequired(str(user.id))
    return user


def get_admin_service(
    session: AsyncSession = DB_SESSION,
    email: EmailSender = Depends(get_email_sender),
) -> AdminService:
    """FastAPI dependency provider for AdminService."""
    return AdminService(
        (
            AdminRepository(session),
            UserRepository(session),
            CrewRepository(session),
            PointEventRepository(session),
        ),
        utc_now,
        email,
        settings.public_url,
        _notifier(session),
    )


def get_scoring_rules() -> ScoringRules:
    """Point values and targets from settings."""
    return ScoringRules.from_settings(settings)


def _context(session: AsyncSession) -> ScoringContextBuilder:
    return ScoringContextBuilder(
        WorkoutRepository(session),
        PersonalRecordRepository(session),
        weekly_target=settings.game_weekly_target,
        events=build_weekly_event_calendar(session),
    )


def build_weekly_event_calendar(session: AsyncSession) -> WeeklyEventCalendar:
    """WeeklyEventCalendar wired to a session and the rotation in settings."""
    return WeeklyEventCalendar(
        WeeklyEventRepository(session), weekly_event_rotation, weekly_event_anchor
    )


def get_weekly_event_calendar(session: AsyncSession = DB_SESSION) -> WeeklyEventCalendar:
    """FastAPI dependency provider for WeeklyEventCalendar."""
    return build_weekly_event_calendar(session)


def _notifier(session: AsyncSession) -> Notifier:
    return Notifier(NotificationRepository(session), utc_now)


def build_activity_service(session: AsyncSession) -> ActivityService:
    """ActivityService wired to a session."""
    return ActivityService(
        feed=FeedRepository(session),
        crews=CrewRepository(session),
        events=PointEventRepository(session),
        notifier=_notifier(session),
        weekly_target=settings.game_weekly_target,
        close_behind_points=settings.social_close_behind_points,
        now=utc_now,
    )


def idle_after() -> timedelta:
    """How long a workout can go with nothing logged before it counts as left open."""
    return timedelta(hours=settings.game_idle_workout_hours)


def get_workout_service(session: AsyncSession = DB_SESSION) -> WorkoutService:
    """FastAPI dependency provider for WorkoutService."""
    return WorkoutService(
        WorkoutRepository(session),
        _context(session),
        load_catalog(),
        get_scoring_rules(),
        utc_now,
        activity=build_activity_service(session),
        past_workout_days=settings.game_past_workout_days,
        gyms=GymRepository(session),
        idle_after=idle_after(),
    )


def build_climb_service(session: AsyncSession) -> ClimbService:
    """ClimbService wired to a session."""
    week_step = settings.game_week_scale // (settings.game_rank_count - 1)
    return ClimbService(
        crews=CrewRepository(session),
        events=PointEventRepository(session),
        workouts=WorkoutRepository(session),
        records=PersonalRecordRepository(session),
        scales={
            "all": settings.all_time_camps(),
            "week": CampScale.linear(week_step, settings.game_rank_count),
        },
        weekly_target=settings.game_weekly_target,
        idle_after=idle_after(),
    )


def get_climb_service(session: AsyncSession = DB_SESSION) -> ClimbService:
    """FastAPI dependency provider for ClimbService."""
    return build_climb_service(session)


def get_workout_finisher(
    session: AsyncSession = DB_SESSION,
    workouts: WorkoutService = Depends(get_workout_service),
) -> WorkoutFinisher:
    """FastAPI dependency provider for WorkoutFinisher."""
    return WorkoutFinisher(
        workouts=workouts,
        climb=build_climb_service(session),
        workout_rows=WorkoutRepository(session),
        context=_context(session),
        records=PersonalRecordRepository(session),
        events=PointEventRepository(session),
        catalog=load_catalog(),
        rules=get_scoring_rules(),
        now=utc_now,
        activity=build_activity_service(session),
        bonus=build_bonus_service(session),
        idle_after=idle_after(),
    )


def get_workout_editor(
    session: AsyncSession = DB_SESSION,
    workouts: WorkoutService = Depends(get_workout_service),
) -> WorkoutEditor:
    """FastAPI dependency provider for WorkoutEditor."""
    return WorkoutEditor(
        workouts=workouts,
        climb=build_climb_service(session),
        workout_rows=WorkoutRepository(session),
        context=_context(session),
        records=PersonalRecordRepository(session),
        events=PointEventRepository(session),
        feed=FeedRepository(session),
        catalog=load_catalog(),
        rules=get_scoring_rules(),
        bonus=build_bonus_service(session),
        window=timedelta(days=settings.game_edit_workout_days),
        now=utc_now,
    )


def get_workout_remover(
    session: AsyncSession = DB_SESSION,
    editor: WorkoutEditor = Depends(get_workout_editor),
) -> WorkoutRemover:
    """FastAPI dependency provider for WorkoutRemover."""
    return WorkoutRemover(
        editor,
        (
            WorkoutRepository(session),
            PointEventRepository(session),
            PersonalRecordRepository(session),
            FeedRepository(session),
        ),
        build_quest_service(session),
        build_badge_service(session),
    )


def get_steps_service(session: AsyncSession = DB_SESSION) -> StepsService:
    """FastAPI dependency provider for StepsService."""
    return StepsService(
        StepRepository(session),
        PointEventRepository(session),
        CrewRepository(session),
        FeedRepository(session),
        StepRules(
            per_point=settings.scoring_steps_per_point,
            daily_cap=settings.scoring_steps_daily_cap,
            back_days=settings.game_past_workout_days,
            remove_window=timedelta(days=settings.game_edit_workout_days),
            week_summit=settings.game_steps_week_summit,
            all_summit=settings.game_steps_all_summit,
        ),
        utc_now,
        build_badge_service(session),
    )


def get_scoring_context(session: AsyncSession = DB_SESSION) -> ScoringContextBuilder:
    """FastAPI dependency provider for ScoringContextBuilder."""
    return _context(session)


def get_training_now_service(
    session: AsyncSession = DB_SESSION,
) -> TrainingNowService:
    """FastAPI dependency provider for TrainingNowService."""
    return TrainingNowService(WorkoutRepository(session), utc_now, idle_after())


def get_feed_service(session: AsyncSession = DB_SESSION) -> FeedService:
    """FastAPI dependency provider for FeedService."""
    return FeedService(
        feed=FeedRepository(session),
        users=UserRepository(session),
        crews=CrewRepository(session),
        workouts=WorkoutRepository(session),
        notifier=_notifier(session),
        inactive_days=settings.social_inactive_days,
        now=utc_now,
        photos=CommentPhotoRepository(session),
        badges=build_badge_service(session),
    )


def get_nudge_service(session: AsyncSession = DB_SESSION) -> NudgeService:
    """FastAPI dependency provider for NudgeService."""
    return NudgeService(
        CrewRepository(session), NotificationRepository(session), _notifier(session), utc_now
    )


def get_inbox_service(session: AsyncSession = DB_SESSION) -> InboxService:
    """FastAPI dependency provider for InboxService."""
    return InboxService(
        NotificationRepository(session),
        UserRepository(session),
        utc_now,
        keep_days=settings.social_notification_days,
        whats_new=load_whats_new(),
    )


def get_hall_of_fame_service(
    session: AsyncSession = DB_SESSION,
) -> HallOfFameService:
    """FastAPI dependency provider for HallOfFameService."""
    return HallOfFameService(
        climb=build_climb_service(session),
        crews=CrewRepository(session),
        records=PersonalRecordRepository(session),
        workouts=WorkoutRepository(session),
        weekly_target=settings.game_weekly_target,
        now=utc_now,
    )


def build_quest_service(session: AsyncSession) -> QuestService:
    """QuestService wired to a session."""
    return QuestService(
        (
            WorkoutRepository(session),
            PointEventRepository(session),
            CrewRepository(session),
            UserRepository(session),
        ),
        load_catalog(),
        {
            "bodyweight_kg": settings.game_bodyweight_kg,
            "crew_quest_goal": settings.scoring_crew_quest_goal,
            "crew_quest": settings.scoring_crew_quest,
            "bounty": settings.scoring_bounty,
            "duel_win": settings.scoring_duel_win,
        },
        utc_now,
        build_weekly_event_calendar(session),
    )


def build_badge_service(session: AsyncSession) -> BadgeService:
    """BadgeService wired to a session."""
    return BadgeService(
        (
            WorkoutRepository(session),
            WorkoutStatsRepository(session),
            PointEventRepository(session),
            FeedRepository(session),
            BadgeRepository(session),
        ),
        load_catalog(),
        settings.game_weekly_target,
        utc_now,
        StepRepository(session),
    )


def build_bonus_service(session: AsyncSession) -> BonusService:
    """BonusService wired to a session."""
    return BonusService(
        build_quest_service(session),
        build_badge_service(session),
        PointEventRepository(session),
        utc_now,
    )


def get_quest_service(session: AsyncSession = DB_SESSION) -> QuestService:
    """FastAPI dependency provider for QuestService."""
    return build_quest_service(session)


def get_badge_service(session: AsyncSession = DB_SESSION) -> BadgeService:
    """FastAPI dependency provider for BadgeService."""
    return build_badge_service(session)


def get_duel_service(session: AsyncSession = DB_SESSION) -> DuelService:
    """FastAPI dependency provider for DuelService."""
    return DuelService(
        (
            DuelRepository(session),
            PointEventRepository(session),
            WorkoutStatsRepository(session),
            CrewRepository(session),
            UserRepository(session),
        ),
        _notifier(session),
        settings.scoring_duel_win,
        utc_now,
    )


def get_recap_service(session: AsyncSession = DB_SESSION) -> RecapService:
    """FastAPI dependency provider for RecapService."""
    return RecapService(
        (PointEventRepository(session), WorkoutRepository(session), CrewRepository(session)),
        get_hall_of_fame_service(session),
        build_quest_service(session),
        (settings.game_weekly_target, build_weekly_event_calendar(session)),
        utc_now,
    )


def build_email_service(session: AsyncSession, sender: EmailSender) -> EmailService:
    """EmailService wired to a session. Also used by the digest loop."""
    return EmailService(
        (
            EmailRepository(session),
            CrewRepository(session),
            UserRepository(session),
            PointEventRepository(session),
            AdminRepository(session),
        ),
        get_recap_service(session),
        sender,
        EmailLinks(
            settings.public_url, settings.session_secret, GameNumbers.from_settings(settings)
        ),
        utc_now,
        logger,
    )


def get_email_service(
    session: AsyncSession = DB_SESSION, sender: EmailSender = Depends(get_email_sender)
) -> EmailService:
    """FastAPI dependency provider for EmailService."""
    return build_email_service(session, sender)


async def run_digest_loop() -> None:
    """Look for weekly digests to send every few minutes, for as long as the server runs. Whether
    any are due is the service's call; a failed look mustn't stop the next one."""
    while True:
        try:
            async with session_factory() as session:
                sent = await build_email_service(session, get_email_sender()).send_due_digests()
                await session.commit()
            if sent:
                logger.info("Sent %d weekly digests", sent)
        except (SQLAlchemyError, OSError) as error:
            logger.warning("Looking for weekly digests failed: %s", type(error).__name__)
        await asyncio.sleep(DIGEST_CHECK_SECONDS)


def get_me_stats_service(session: AsyncSession = DB_SESSION) -> MeStatsService:
    """FastAPI dependency provider for MeStatsService."""
    return MeStatsService(
        build_climb_service(session),
        (
            WorkoutRepository(session),
            WorkoutStatsRepository(session),
            PersonalRecordRepository(session),
            BadgeRepository(session),
        ),
        load_catalog(),
        utc_now,
        PointEventRepository(session),
        timedelta(days=settings.game_edit_workout_days),
        build_weekly_event_calendar(session),
    )


# --- API keys and the agent API (routes/agent.py, routes/mcp.py) ---

_API_KEY_BEARER = HTTPBearer(
    scheme_name="API key",
    description="A personal API key (gbk_…) created in Settings → AI agents.",
    auto_error=False,
)
# 120 requests a minute per key: plenty for an agent, little for a runaway loop.
agent_rate_limiter = RateLimiter(120, 60.0, time.monotonic)


def get_api_key_service(session: AsyncSession = DB_SESSION) -> ApiKeyService:
    """FastAPI dependency provider for ApiKeyService."""
    return ApiKeyService(
        ApiKeyRepository(session),
        UserRepository(session),
        session_tokens,
        settings.legal_terms_version,
        utc_now,
        agent_rate_limiter,
    )


async def get_agent_access(
    bearer: HTTPAuthorizationCredentials | None = Security(_API_KEY_BEARER),
    keys: ApiKeyService = Depends(get_api_key_service),
) -> AgentAccess:
    """The account behind an API key. Only a key works here: never a session or its cookie."""
    return await keys.authenticate(bearer.credentials if bearer else None)


async def get_agent_tools(
    access: AgentAccess = Depends(get_agent_access),
    session: AsyncSession = DB_SESSION,
    workouts: WorkoutService = Depends(get_workout_service),
    finisher: WorkoutFinisher = Depends(get_workout_finisher),
    remover: WorkoutRemover = Depends(get_workout_remover),
) -> AgentTools:
    """What the key can do, for its member. Raises NotInCrew (→ 403) before they join a crew."""
    crew = await CrewRepository(session).get_crew_of(access.user.id)
    if crew is None:
        raise NotInCrew(str(access.user.id))
    services = AgentServices(
        workouts=workouts,
        finisher=finisher,
        remover=remover,
        stats=get_me_stats_service(session),
        climb=build_climb_service(session),
        steps=get_steps_service(session),
        catalog=load_catalog(),
        weekly_target=settings.game_weekly_target,
    )
    return AgentTools(access, Member(user=access.user, crew=crew), services, utc_now())
