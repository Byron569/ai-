from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_monitor"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False
    project_root: str = "."
    models_dir: str = "models"
    configs_dir: str = "configs"
    stream_max_height: int = 480
    stream_jpeg_quality: int = 70
    event_retention_days: int = 30

    class Config:
        env_file = ".env"
        env_prefix = "AIM_"


@lru_cache
def get_settings() -> Settings:
    return Settings()
