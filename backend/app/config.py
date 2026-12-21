"""App settings, read from environment variables (never hardcode secrets)."""
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str
    redis_url: str
    family_pin: str = Field(pattern=r"^\d{4}$")  # exactly 4 digits
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    # .env also contains vars this app doesn't use yet, so ignore extras.
    model_config = SettingsConfigDict(extra="ignore")


settings = Settings()