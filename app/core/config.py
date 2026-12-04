from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="VMD_",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "local"
    log_level: str = "INFO"
    json_logs: bool = True

    database_url: str = "postgresql+asyncpg://dev:dev_local_pw@localhost:5432/vmd"
    auto_create_schema: bool = False
    auto_create_schemas: bool = False
    api_keys: dict[str, str] = Field(
        default_factory=lambda: {
            "dev-reader-key": "reader",
            "dev-steward-key": "steward",
            "dev-admin-key": "admin",
        }
    )

    enforce_vin_check_digit: bool = True
    source_priority: dict[str, int] = Field(
        default_factory=lambda: {
            "MANUAL": 100,
            "CDH": 50,
            "IG_DOM": 40,
            "VDWH": 10,
        }
    )

    anthropic_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("VMD_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY"),
    )
    claude_model: str = "claude-sonnet-5-5"
    claude_max_tokens: int = 1024
    claude_timeout_s: float = 30.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
