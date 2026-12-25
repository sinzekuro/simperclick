from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

# The bot (bot/bot.py) credits balances in this exact file. Every SQLite path
# is resolved to one absolute location so the API and the bot can never end up
# writing to two different databases (a top-up would be invisible in the app).
DEFAULT_DB_PATH = BASE_DIR / "sms_app.db"


def _resolve_database_url(raw: str) -> str:
    """Turn relative sqlite paths into absolute ones (relative to project root)."""
    prefix, sep, rest = raw.partition(":///")
    if not sep or not prefix.startswith("sqlite"):
        return raw
    path = Path(rest)
    if path.is_absolute():
        return raw
    return f"{prefix}:///{(BASE_DIR.parent / path).resolve()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_title: str = "Virtual SMS Telegram Mini App"
    database_url: str = f"sqlite+aiosqlite:///{DEFAULT_DB_PATH}"
    initial_balance: float = 0.0
    price_markup_percent: float = 300.0
    activation_ttl_seconds: int = 20 * 60
    frontend_dist_dir: str = str(BASE_DIR.parent / "frontend" / "dist")

    sms_api_key: str = ""
    sms_provider_base_url: str = "https://hero-sms.com/stubs/handler_api.php"

    bot_token: str = ""
    channel_username: str = "@simperclick"
    admin_telegram_ids: str = "8283177982,6850811217"
    support_username: str = "maniaceveryday"
    support_hours: str = "ежедневно с 09:00 до 23:00 (МСК)"
    rub_per_usd: float = 83.46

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

    @property
    def database_file(self) -> Path:
        """Absolute path of the SQLite file the API engine talks to."""
        raw = self.database_url
        if ":///" in raw:
            return Path(raw.split(":///", 1)[1])
        return DEFAULT_DB_PATH

    @field_validator("database_url", mode="after")
    @classmethod
    def _absolute_sqlite_url(cls, value: str) -> str:
        return _resolve_database_url(value)


settings = Settings()
