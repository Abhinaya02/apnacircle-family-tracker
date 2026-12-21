"""App settings, read from environment variables (never hardcode secrets)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Compose injects DATABASE_URL and REDIS_URL into the container.
    database_url: str
    redis_url: str

    # .env also contains vars this app doesn't use yet, so ignore extras.
    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()