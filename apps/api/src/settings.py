"""Configuration settings for the application.

Same shape as data-service: defaults live on the class, `settings.json` (nested, flattened to
underscore-joined names) overrides them, and environment variables override both. Secrets and
infrastructure (database, session secret) are env-only. `_validate()` fails fast at import time.
"""

import json
import logging
import os
from datetime import date
from pathlib import Path
from typing import Any, Dict
from urllib.parse import quote

from dotenv import load_dotenv

from services.climb_rules import CampScale

load_dotenv()

APP_ENVS = ("development", "test", "production")


class Settings:
    # pylint: disable=too-many-instance-attributes
    """Application settings: env-only infrastructure plus settings.json game tuning."""

    # --- Env-only: secrets & infrastructure ---
    log_level: str = "INFO"
    app_env: str = "development"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "gymbros"
    postgres_password: str = ""
    postgres_db: str = "gymbros"
    session_secret: str = ""
    cookie_secure: bool = False
    run_migrations_on_startup: bool = False
    # Connections the api keeps open, and how many more it may open under load. Each one is a
    # Postgres backend process, so keep this under postgres's max_connections.
    db_pool_size: int = 4
    # Swagger UI and the OpenAPI spec under /api, in production too: the repo is public, so the spec
    # tells nobody anything new, and every route still checks its session. API_DOCS_ENABLED=false
    # turns them off.
    api_docs_enabled: bool = True
    db_max_overflow: int = 4
    # Where browsers reach the app. Google redirects back here, so it never comes from a header.
    public_url: str = "http://localhost:5173"
    google_client_id: str = ""
    google_client_secret: str = ""
    resend_api_key: str = ""
    # Whether this server looks for weekly digests to send. Off only for tests and one-off runs.
    email_scheduler_enabled: bool = True
    # Resend's own test sender, which reaches only your Resend account. Set EMAIL_FROM to go live.
    email_from: str = "GYMBROS <onboarding@resend.dev>"
    # Email-only sign-in for demo and e2e accounts. Never in production (see _validate).
    dev_login_enabled: bool = False
    # Who can open the backoffice. Set on the server only, so nobody can grant it from the app.
    admin_emails: frozenset[str] = frozenset()

    # --- Game tuning (settings.json, env overrides) ---
    game_weekly_target: int = 3
    # How many days back a forgotten workout can be logged.
    game_past_workout_days: int = 7
    game_edit_workout_days: int = 2
    # A workout with nothing logged for this long was left open (see training_rules.is_idle).
    game_idle_workout_hours: int = 4
    game_steps_week_summit: int = 70_000
    game_steps_all_summit: int = 1_500_000
    scoring_steps_per_point: int = 250
    scoring_steps_daily_cap: int = 20_000
    game_rank_step: int = 1500
    game_rank_count: int = 7
    # Camps above the last of the evenly spaced ones, each further than the one before.
    game_high_camps: str = "12000,18000,30000,50000"
    game_week_scale: int = 1500
    game_bodyweight_kg: int = 80
    # The week's twist, taken in turn from this list (ids in resources/weekly_events.json), one per
    # crew-local week. "none" turns it off. The anchor is the Monday that gets the first one.
    game_weekly_events: str = "leg_day_x2,push_day_x2,pull_day_x2,cardio_x2"
    game_weekly_event_anchor: str = "2026-11-30"

    scoring_showed_up: int = 50
    scoring_completed_set: int = 5
    scoring_event_set_bonus: int = 5
    scoring_event_cardio_minute_bonus: int = 2
    scoring_volume_kg_per_point: int = 100
    scoring_cardio_minute: int = 2
    scoring_cardio_effort_km: int = 8
    scoring_pr: int = 100
    scoring_weekly_goal: int = 150
    scoring_goal_streak_per_week: int = 20
    scoring_goal_streak_max: int = 100
    scoring_over_target: int = 50
    scoring_better_than_last_time: int = 25
    scoring_stretching: int = 25
    scoring_crew_quest: int = 200
    scoring_crew_quest_goal: int = 4000
    scoring_bounty: int = 150
    scoring_duel_win: int = 150

    social_inactive_days: int = 3
    social_close_behind_points: int = 300
    social_feed_page_size: int = 20
    social_notification_days: int = 60

    session_cookie_name: str = "gymbros_session"
    session_max_age_days: int = 30

    # Every tuning attribute declared above. `locals()` is the class namespace at this point.
    # --- Legal (settings.json) ---
    # The terms every account accepts before using the app. Changing it asks everyone again.
    legal_terms_version: str = "2026-12-06"

    _JSON_KEYS = frozenset(
        key
        for key in list(locals())
        if key.startswith(("game_", "scoring_", "session_", "social_", "legal_"))
        and key != "session_secret"
    )

    def __init__(self) -> None:
        settings_json_path = Path(__file__).resolve().parent.parent / "settings.json"
        self._load_from_json(settings_json_path)
        self._load_from_env()
        self._validate()

    def _load_from_json(self, settings_json_path: Path) -> None:
        """Apply recognized settings.json keys; warn about unknown ones instead of dropping them."""
        if not settings_json_path.is_file():
            return
        with open(settings_json_path, encoding="utf-8") as f:
            flat = self._flatten(json.load(f))
        unknown = sorted(set(flat) - self._JSON_KEYS)
        if unknown:
            logging.getLogger(__name__).warning(
                "Ignoring unrecognized settings.json keys: %s", ", ".join(unknown)
            )
        for key in self._JSON_KEYS & set(flat):
            setattr(self, key, flat[key])

    @staticmethod
    def _flatten(data: Dict[str, Any]) -> Dict[str, Any]:
        """`{"scoring": {"pr": 100}}` becomes `{"scoring_pr": 100}`."""
        flat: Dict[str, Any] = {}

        def _walk(prefix: str, section: Dict[str, Any]) -> None:
            for key, value in section.items():
                if isinstance(value, dict):
                    _walk(f"{prefix}{key}_", value)
                else:
                    flat[f"{prefix}{key}"] = value

        _walk("", data)
        return flat

    @staticmethod
    def _env_bool(key: str, default: bool) -> bool:
        """Read an env var as bool (truthy: 1/true/yes/on), falling back to default."""
        value = os.getenv(key, "")
        if not value:
            return default
        return value.strip().lower() in ("1", "true", "yes", "on")

    @staticmethod
    def _env_int(key: str, default: int) -> int:
        """Read an env var as int, falling back to default if unset or empty."""
        value = os.getenv(key, "")
        return int(value) if value else default

    def _env_override(self, key: str) -> Any:
        """`SCORING_PR=120` overrides `scoring_pr`, keeping the attribute's type."""
        current = getattr(self, key)
        if isinstance(current, int):
            return self._env_int(key.upper(), current)
        return os.getenv(key.upper(), "") or current

    def _load_from_env(self) -> None:
        """Load env vars. Infrastructure first, then any tuning key as an UPPERCASE override."""
        self.log_level = os.getenv("LOG_LEVEL", "") or self.log_level
        self.app_env = os.getenv("APP_ENV", "") or self.app_env
        self.api_docs_enabled = self._env_bool("API_DOCS_ENABLED", self.api_docs_enabled)
        self.postgres_host = os.getenv("POSTGRES_HOST", "") or self.postgres_host
        self.postgres_port = self._env_int("POSTGRES_PORT", self.postgres_port)
        self.postgres_user = os.getenv("POSTGRES_USER", "") or self.postgres_user
        self.postgres_password = os.getenv("POSTGRES_PASSWORD", self.postgres_password)
        self.postgres_db = os.getenv("POSTGRES_DB", "") or self.postgres_db
        self.session_secret = os.getenv("SESSION_SECRET", self.session_secret)
        self.cookie_secure = self._env_bool("COOKIE_SECURE", self.cookie_secure)
        self.run_migrations_on_startup = self._env_bool(
            "RUN_MIGRATIONS_ON_STARTUP", self.run_migrations_on_startup
        )
        self.db_pool_size = self._env_int("DB_POOL_SIZE", self.db_pool_size)
        self.db_max_overflow = self._env_int("DB_MAX_OVERFLOW", self.db_max_overflow)
        self.public_url = (os.getenv("PUBLIC_URL", "") or self.public_url).rstrip("/")
        self.google_client_id = os.getenv("GOOGLE_CLIENT_ID", self.google_client_id)
        self.google_client_secret = os.getenv("GOOGLE_CLIENT_SECRET", self.google_client_secret)
        self.resend_api_key = os.getenv("RESEND_API_KEY", self.resend_api_key)
        self.email_scheduler_enabled = (
            os.getenv("EMAIL_SCHEDULER_ENABLED", "true").lower() != "false"
        )
        self.email_from = os.getenv("EMAIL_FROM", "") or self.email_from
        self.dev_login_enabled = self._env_bool("DEV_LOGIN_ENABLED", self.dev_login_enabled)
        self.admin_emails = frozenset(
            email.strip().lower()
            for email in os.getenv("ADMIN_EMAILS", "").split(",")
            if email.strip()
        )
        for key in self._JSON_KEYS:
            setattr(self, key, self._env_override(key))

    def _validate(self) -> None:
        """Fail-fast validation for values with a fixed domain."""
        if self.app_env not in APP_ENVS:
            raise ValueError(f"Invalid APP_ENV={self.app_env!r}; expected one of {APP_ENVS}")
        if not self.postgres_password:
            raise ValueError("POSTGRES_PASSWORD is required")
        if not self.session_secret:
            raise ValueError("SESSION_SECRET is required")
        if self.app_env == "production" and len(self.session_secret) < 32:
            raise ValueError("SESSION_SECRET must be at least 32 characters in production")
        if self.app_env == "production" and self.dev_login_enabled:
            raise ValueError("DEV_LOGIN_ENABLED must not be set in production")
        if self.game_weekly_target < 1 or self.game_rank_step < 1:
            raise ValueError("game.weekly_target and game.rank_step must be positive")
        if self.game_past_workout_days < 0:
            raise ValueError("game.past_workout_days can't be negative")
        if self.scoring_steps_per_point < 1 or self.scoring_steps_daily_cap < 1:
            raise ValueError("scoring.steps_per_point and steps_daily_cap must be positive")
        if self.game_steps_week_summit < 6 or self.game_steps_all_summit < 6:
            raise ValueError("game.steps_week_summit and steps_all_summit must have room for camps")
        if self.game_edit_workout_days < 0 or self.game_idle_workout_hours < 1:
            raise ValueError(
                "game.edit_workout_days can't be negative; game.idle_workout_hours must be positive"
            )
        if self.scoring_volume_kg_per_point < 1:
            raise ValueError("scoring.volume_kg_per_point must be positive")
        if self.social_notification_days < 1:
            raise ValueError("social.notification_days must be positive")
        self._validate_weekly_events()
        self._validate_camps()

    def _validate_camps(self) -> None:
        """The all-time camps parse and climb (CampScale checks the order)."""
        if self.game_rank_count < 2:
            raise ValueError("game.rank_count needs a camp above Rookie")
        try:
            self.all_time_camps()
        except ValueError as error:
            raise ValueError(f"game.high_camps: {error}") from error

    def all_time_camps(self) -> CampScale:
        """The all-time climb: `rank_count` camps `rank_step` apart, then `high_camps`."""
        higher = tuple(int(p) for p in self.game_high_camps.split(",") if p.strip())
        return CampScale.linear(self.game_rank_step, self.game_rank_count, higher)

    def _validate_weekly_events(self) -> None:
        """The anchor is a Monday. The event ids are checked against their definitions when the
        api starts (dependencies.weekly_event_rotation)."""
        if date.fromisoformat(self.game_weekly_event_anchor).weekday() != 0:
            raise ValueError("game.weekly_event_anchor must be a Monday (YYYY-MM-DD)")

    def is_admin(self, email: str) -> bool:
        """Whether this account may use the backoffice."""
        return email.lower() in self.admin_emails

    @property
    def google_enabled(self) -> bool:
        """Whether Google sign-in has its client credentials."""
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def database_url(self) -> str:
        """SQLAlchemy async URL for asyncpg."""
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password, safe="")
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @staticmethod
    def get_settings() -> "Settings":
        """Factory method to create and return a Settings instance."""
        return Settings()
