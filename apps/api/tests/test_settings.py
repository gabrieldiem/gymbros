"""Settings: settings.json loading, env overrides and fail-fast validation."""

import json

import pytest

import settings as settings_module
from settings import Settings


def test_settings_json_values_are_loaded():
    loaded = Settings()
    assert loaded.game_weekly_target == 3
    assert loaded.scoring_pr == 100
    assert loaded.session_cookie_name == "gymbros_session"


def test_flatten_joins_nested_keys():
    assert Settings._flatten({"scoring": {"pr": 100}, "a": 1}) == {"scoring_pr": 100, "a": 1}


def test_env_overrides_tuning_keys_with_their_type(monkeypatch):
    monkeypatch.setenv("SCORING_PR", "120")
    monkeypatch.setenv("SESSION_COOKIE_NAME", "other")
    loaded = Settings()
    assert loaded.scoring_pr == 120
    assert loaded.session_cookie_name == "other"


def test_the_connection_pool_is_small_and_set_from_the_environment(monkeypatch):
    monkeypatch.delenv("DB_POOL_SIZE", raising=False)
    monkeypatch.delenv("DB_MAX_OVERFLOW", raising=False)
    default = Settings()
    # Postgres allows 20 connections (compose files); the api must leave room for migrations.
    assert default.db_pool_size + default.db_max_overflow <= 10
    monkeypatch.setenv("DB_POOL_SIZE", "2")
    monkeypatch.setenv("DB_MAX_OVERFLOW", "1")
    assert (Settings().db_pool_size, Settings().db_max_overflow) == (2, 1)


def test_api_docs_are_on_in_production_too_unless_turned_off(monkeypatch):
    monkeypatch.delenv("API_DOCS_ENABLED", raising=False)
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "x" * 32)
    monkeypatch.setenv("POSTGRES_PASSWORD", "x")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "x")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "x")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("DEV_LOGIN_ENABLED", "false")
    assert Settings().api_docs_enabled is True
    monkeypatch.setenv("API_DOCS_ENABLED", "false")
    assert Settings().api_docs_enabled is False


def test_unknown_settings_json_key_is_warned(tmp_path, caplog):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"scoring": {"pr": 90, "typo": 1}}))
    loaded = Settings()
    loaded._load_from_json(path)
    assert loaded.scoring_pr == 90
    assert "scoring_typo" in caplog.text


def test_invalid_app_env_fails_fast(monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    with pytest.raises(ValueError, match="APP_ENV"):
        Settings()


def test_missing_postgres_password_fails_fast(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "")
    monkeypatch.setattr(settings_module.Settings, "postgres_password", "")
    with pytest.raises(ValueError, match="POSTGRES_PASSWORD"):
        Settings()


def test_production_requires_long_session_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "short")
    with pytest.raises(ValueError, match="SESSION_SECRET"):
        Settings()


def test_database_url_escapes_credentials(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word")
    assert ":p%40ss%2Fword@" in Settings().database_url


def test_production_refuses_the_dev_login(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "x" * 32)
    monkeypatch.setenv("DEV_LOGIN_ENABLED", "true")
    with pytest.raises(ValueError, match="DEV_LOGIN_ENABLED"):
        Settings()


def test_google_needs_both_credentials(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "")
    assert Settings().google_enabled is False
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
    assert Settings().google_enabled is True


def test_public_url_loses_its_trailing_slash(monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "https://app.example.com/")
    assert Settings().public_url == "https://app.example.com"


def test_admin_emails_are_read_loosely_and_compared_without_case(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAILS", " Boss@Example.com, ,other@example.com ")
    loaded = Settings()
    assert loaded.is_admin("boss@example.com")
    assert loaded.is_admin("OTHER@example.com")
    assert not loaded.is_admin("someone@example.com")


def test_no_admins_by_default(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAILS", "")
    assert not Settings().is_admin("boss@example.com")


def test_the_weekly_event_rotation_and_its_anchor_come_from_settings_json(monkeypatch):
    loaded = Settings()
    assert loaded.game_weekly_events == "leg_day_x2,push_day_x2,pull_day_x2,cardio_x2"
    assert loaded.game_weekly_event_anchor == "2026-11-30"
    monkeypatch.setenv("GAME_WEEKLY_EVENTS", "none")
    assert Settings().game_weekly_events == "none"


@pytest.mark.parametrize("anchor", ["2026-12-01", "next monday"])
def test_the_weekly_event_anchor_must_be_a_monday(monkeypatch, anchor):
    monkeypatch.setenv("GAME_WEEKLY_EVENT_ANCHOR", anchor)
    with pytest.raises(ValueError):
        Settings()
