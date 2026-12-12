"""App settings from environment variables, `.env` and the APP_SECRETS JSON blob."""

import json
import os
from enum import StrEnum
from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import field_validator
from pydantic.fields import FieldInfo
from pydantic_settings import (
    BaseSettings,
    NoDecode,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

# Env var holding one JSON object of secrets (Secret Manager on Cloud Run)
APP_SECRETS_ENV_VAR = "APP_SECRETS"


class Environment(StrEnum):
    """Deployment environment the app runs in."""

    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class AppSecretsSource(PydanticBaseSettingsSource):
    """Settings source reading a JSON object from the APP_SECRETS env var.

    Keys match field names case-insensitively; unknown keys are ignored.
    """

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        # Unused: values are resolved in bulk by __call__
        return None, field_name, False

    def __call__(self) -> dict[str, Any]:
        """Parse APP_SECRETS into field values.

        Args:
            None.

        Raises:
            ValueError: APP_SECRETS is not a JSON object.

        Returns:
            Mapping of known field names to raw values.
        """
        raw_secrets = os.environ.get(APP_SECRETS_ENV_VAR)
        if not raw_secrets:
            return {}

        # Blob must decode to a JSON object
        try:
            parsed_secrets = json.loads(raw_secrets)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{APP_SECRETS_ENV_VAR} is not valid JSON") from exc
        if not isinstance(parsed_secrets, dict):
            raise ValueError(f"{APP_SECRETS_ENV_VAR} must be a JSON object")

        # Keep only keys that name a settings field
        field_names = set(self.settings_cls.model_fields)
        lowered_secrets = {str(key).lower(): value for key, value in parsed_secrets.items()}
        return {key: value for key, value in lowered_secrets.items() if key in field_names}


class Settings(BaseSettings):
    """Runtime configuration for the API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Environment = Environment.LOCAL
    # Async SQLAlchemy URL; local default matches docker-compose
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app_dev"
    # Hosts accepted by TrustedHostMiddleware; comma-separated in env
    allowed_hosts: Annotated[list[str], NoDecode] = ["localhost", "127.0.0.1"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Sentry stays off when unset
    sentry_dsn: str | None = None

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def split_allowed_hosts(cls, value: Any) -> Any:
        """Accept a comma-separated string for allowed hosts.

        Args:
            value: Raw value from env, JSON blob or init.

        Raises:
            None.

        Returns:
            List of trimmed host names, or the value unchanged.
        """
        if isinstance(value, str):
            return [host.strip() for host in value.split(",") if host.strip()]
        return value

    @property
    def docs_enabled(self) -> bool:
        """OpenAPI docs are served everywhere except production (until auth gates them)."""
        return self.environment is not Environment.PRODUCTION

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Order sources: init, env vars, APP_SECRETS, .env, secret files.

        Args:
            settings_cls: Settings class being built.
            init_settings: Values passed to the constructor.
            env_settings: Individual env vars.
            dotenv_settings: Values from the .env file.
            file_secret_settings: Values from secret files.

        Raises:
            None.

        Returns:
            Sources in priority order, highest first.
        """
        # Individual env vars override the JSON blob for one-off changes
        return (
            init_settings,
            env_settings,
            AppSecretsSource(settings_cls),
            dotenv_settings,
            file_secret_settings,
        )


@lru_cache
def get_settings() -> Settings:
    """Load settings once per process.

    Args:
        None.

    Raises:
        pydantic.ValidationError: A setting has an invalid value.

    Returns:
        Cached Settings instance.
    """
    return Settings()
