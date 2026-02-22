"""Application configuration from environment."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    base_url: str = "http://localhost:8000"

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ats_calls"

    # Twilio
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_twiml_app_sid: str = ""

    # Deepgram
    deepgram_api_key: str = ""

    # Google Gemini
    google_gemini_api_key: str = ""

    # OpenAI
    openai_api_key: str = ""

    # Logging
    log_level: str = "INFO"


settings = Settings()
