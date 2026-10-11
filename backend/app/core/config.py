from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_PATH = (BACKEND_DIR / "data" / "ai_stylist.db").as_posix()
DEFAULT_UPLOAD_DIRECTORY = BACKEND_DIR / "data" / "uploads"


class Settings(BaseSettings):
    app_name: str = "AI Stylist API"
    app_version: str = "0.1.0"
    api_v1_prefix: str = "/api/v1"
    database_url: str = f"sqlite:///{DEFAULT_DATABASE_PATH}"
    upload_directory: Path = DEFAULT_UPLOAD_DIRECTORY
    max_image_size_bytes: int = 10 * 1024 * 1024
    openai_api_key: SecretStr | None = Field(default=None, repr=False, exclude=True)
    openai_model: str = Field(default="gpt-6-luna", min_length=1)
    openai_timeout_seconds: float = Field(default=30, ge=1, le=60)

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_prefix="AI_STYLIST_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
