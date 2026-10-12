from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DEFAULT_MODEL: str = "medgemma1.5:latest"
    OLLAMA_HOST: str = "http://localhost:11434"
    SUPPORTED_CONTENT_TYPES: set[str] = {"image/png", "image/jpeg" , "image/jfif"}
    MAX_IMAGE_BYTES: int = Field(default=25 * 1024 * 1024, gt=0)


def get_settings() -> Settings:
    return Settings()