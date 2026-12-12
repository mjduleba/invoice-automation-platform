import json

import pytest
from pydantic import ValidationError

from app.core.config import APP_SECRETS_ENV_VAR, Environment, Settings


def load_settings() -> Settings:
    # Ignore any developer .env file
    return Settings(_env_file=None)


@pytest.fixture(autouse=True)
def clear_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # Start every test from a clean environment
    for name in (APP_SECRETS_ENV_VAR, "ENVIRONMENT", "DATABASE_URL", "ALLOWED_HOSTS", "SENTRY_DSN"):
        monkeypatch.delenv(name, raising=False)


def test_defaults_target_local_development() -> None:
    settings = load_settings()
    assert settings.environment is Environment.LOCAL
    assert settings.database_url.startswith("postgresql+asyncpg://")
    assert settings.sentry_dsn is None


def test_app_secrets_json_fills_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    secrets = {"DATABASE_URL": "postgresql+asyncpg://u:p@db/app_prod", "unknown_key": "ignored"}
    monkeypatch.setenv(APP_SECRETS_ENV_VAR, json.dumps(secrets))

    assert load_settings().database_url == "postgresql+asyncpg://u:p@db/app_prod"


def test_env_var_overrides_app_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(APP_SECRETS_ENV_VAR, json.dumps({"sentry_dsn": "from-json"}))
    monkeypatch.setenv("SENTRY_DSN", "from-env")

    assert load_settings().sentry_dsn == "from-env"


@pytest.mark.parametrize("raw_value", ["not json", '["a", "list"]'])
def test_invalid_app_secrets_is_rejected(monkeypatch: pytest.MonkeyPatch, raw_value: str) -> None:
    monkeypatch.setenv(APP_SECRETS_ENV_VAR, raw_value)
    with pytest.raises(ValueError, match=APP_SECRETS_ENV_VAR):
        load_settings()


def test_allowed_hosts_accepts_comma_separated_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALLOWED_HOSTS", "invoices.example.com, app.run.app ,")
    assert load_settings().allowed_hosts == ["invoices.example.com", "app.run.app"]


def test_invalid_environment_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "prod")
    with pytest.raises(ValidationError):
        load_settings()


@pytest.mark.parametrize(
    ("environment", "expected"),
    [(Environment.LOCAL, True), (Environment.STAGING, True), (Environment.PRODUCTION, False)],
)
def test_docs_enabled_only_outside_production(environment: Environment, expected: bool) -> None:
    settings = Settings(_env_file=None, environment=environment)
    assert settings.docs_enabled is expected
