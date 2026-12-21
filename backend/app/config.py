from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_title: str = "Virtual SMS Telegram Mini App"
    database_url: str = f"sqlite+aiosqlite:///{BASE_DIR / 'sms_app.db'}"
    initial_balance: float = 10.0
    price_markup_percent: float = 300.0
    activation_ttl_seconds: int = 20 * 60
    frontend_dist_dir: str = str(BASE_DIR.parent / "frontend" / "dist")

    sms_api_key: str = ""
    sms_provider_base_url: str = "https://hero-sms.com/stubs/handler_api.php"
    sms_mock_delay: int = 8

    bot_token: str = ""
    channel_username: str = "@simperclick"
    admin_telegram_ids: str = "8283177982,6850811217"

    cors_origins: str = "*"

    @property
    def price_markup_multiplier(self) -> float:
        """Retail multiplier: 300% markup -> 1 + 300/100 = 4.0."""
        return round(1.0 + (self.price_markup_percent / 100.0), 6)

    @property
    def admin_id_list(self) -> list[int]:
        return [
            int(value.strip())
            for value in self.admin_telegram_ids.split(",")
            if value.strip().isdigit()
        ]

    @property
    def channel_url(self) -> str:
        return f"https://t.me/{self.channel_username.strip().lstrip('@')}"

    @property
    def sms_mock_mode(self) -> bool:
        return not bool(self.sms_api_key.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def static_dir(self) -> Path:
        candidate = Path(self.frontend_dist_dir)
        if not candidate.is_absolute():
            candidate = BASE_DIR.parent / candidate
        return candidate.resolve()


settings = Settings()
