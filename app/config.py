from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://backspace:backspace@localhost:5432/backspace"
    dry_run: bool = False
    poll_interval_seconds: int = 5
    batch_size: int = 10
    log_level: str = "INFO"

    smtp_host: str = "127.0.0.1"
    smtp_port: int = 2525
    smtp_from: str = "noreply@backspace-msu.ru"
    smtp_timeout: int = 10

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    plane_base_url: str = ""
    plane_workspace_slug: str = "backspace-ks"
    plane_project_id: str = ""
    plane_api_key: str = ""

    public_url: str = "https://backspace-msu.ru"


@lru_cache
def get_settings() -> Settings:
    return Settings()
