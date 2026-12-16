from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[3] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    demo_mode: bool = True
    demo_access_pin: str = "1080"
    web_origin: str = "http://localhost:3000"
    govt_mock_url: str = ""
    mappls_static_key: str = ""

    app_name: str = "PranaSetu Odisha Grid API"
    database_url: str = "postgresql+asyncpg://pranasetu:pranasetu_secret@localhost:5435/pranasetu"
    redis_url: str = "redis://localhost:6385/0"

    secret_key: str = "pranasetu-dev-sovereign-key-change-in-prod"
    rah_veer_signing_key: str = "pranasetu-rahveer-hmac-key-2026"

    mappls_client_id: str = ""
    mappls_client_secret: str = ""
    next_public_mappls_key: str = ""

    bhashini_api_key: str = ""
    bhashini_user_id: str = ""
    groq_api_key: str = ""
    gemini_api_key: str = ""

    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""

    abdm_client_id: str = ""
    abdm_client_secret: str = ""

    hospital_ttl_seconds: int = 21600  # 6-hour Redis TTL
    rakshak_lock_seconds: int = 900    # 15-min SETNX lock


@lru_cache
def get_settings() -> Settings:
    return Settings()
