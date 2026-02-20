from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TRAINPILOT_", env_file=".env", extra="ignore")

    environment: str = Field(default="dev")
    database_url: str = Field(default="sqlite:///./trainpilot.db")
    web_password: str = Field(default="")
    web_session_secret: str = Field(default="")
    cron_token: str = Field(default="")
    web_allowed_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")
    default_timezone: str = Field(default="America/Los_Angeles")
    default_home_lat: float = Field(default=47.6062)
    default_home_lon: float = Field(default=-122.3321)
    default_calendar_ids: str = Field(default="primary,neilr11@uw.edu")

    google_client_id: str = Field(default="")
    google_client_secret: str = Field(default="")
    google_redirect_uri: str = Field(default="http://localhost:8080/callback/google")

    strava_client_id: str = Field(default="")
    strava_client_secret: str = Field(default="")
    strava_redirect_uri: str = Field(default="http://localhost:8080/callback/strava")


settings = Settings()
