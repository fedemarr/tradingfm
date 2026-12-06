from decimal import Decimal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")
    database_url: str = "sqlite:///./pulse.db"
    api_token: str = ""
    public_market_enabled: bool = False
    ai_enabled: bool = False
    openai_api_key: str = ""
    openai_model: str = ""
    ai_input_per_million: Decimal = Decimal("0")
    ai_output_per_million: Decimal = Decimal("0")
    ai_rate_source: str = ""
    ai_rate_date: str = ""
    ai_max_output_tokens: int = 1200
    ai_max_input_bytes: int = 12000
    monthly_reminder: bool = False
    protection_seconds: int = 30
    telegram_enabled: bool = False
    telegram_external_authorized: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    hosted_mode: bool = False
    pulse_auth_username: str = ""
    pulse_auth_password: str = ""
    pulse_allowed_hosts: str = ""


settings = Settings()
