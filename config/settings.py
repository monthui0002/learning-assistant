"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


load_dotenv()


DEFAULT_ENGINEERING_FEEDS = ",".join(
    [
        "https://netflixtechblog.com/feed",
        "https://www.uber.com/blog/engineering/rss/",
        "https://blog.cloudflare.com/rss/",
        "https://stripe.com/blog/feed.rss",
        "https://www.infoq.com/feed/",
        "https://blog.bytebytego.com/feed",
    ]
)


def _csv_env(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(slots=True)
class Settings:
    """Runtime settings for the Daily Knowledge Bot."""

    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_daily_chat_id: str | None = os.getenv("TELEGRAM_DAILY_CHAT_ID")

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    cache_ttl_seconds: int = int(os.getenv("CACHE_TTL_SECONDS", "1800"))
    redis_url: str | None = os.getenv("REDIS_URL")

    default_top_n: int = int(os.getenv("DEFAULT_TOP_N", "8"))
    default_language: str = os.getenv("DEFAULT_LANGUAGE", "en").lower()
    hn_max_items: int = int(os.getenv("HN_MAX_ITEMS", "20"))
    blog_max_items: int = int(os.getenv("BLOG_MAX_ITEMS", "30"))
    github_max_items: int = int(os.getenv("GITHUB_MAX_ITEMS", "20"))
    github_trending_language: str = os.getenv("GITHUB_TRENDING_LANGUAGE", "")

    enable_scheduler: bool = os.getenv("ENABLE_SCHEDULER", "false").lower() == "true"
    schedule_time_utc: str = os.getenv("SCHEDULE_TIME_UTC", "08:00")
    schedule_command: str = os.getenv("SCHEDULE_COMMAND", "trending").lower()
    schedule_language: str = os.getenv("SCHEDULE_LANGUAGE", "en").lower()

    engineering_feeds: list[str] = field(
        default_factory=lambda: _csv_env("ENGINEERING_FEEDS", DEFAULT_ENGINEERING_FEEDS)
    )

    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    @property
    def has_telegram(self) -> bool:
        return bool(self.telegram_bot_token)


SUPPORTED_LANGUAGES: dict[str, str] = {"English": "en", "Vietnamese": "vi"}


def normalize_language(raw: str) -> str | None:
    cleaned = raw.strip().lower()
    if cleaned in SUPPORTED_LANGUAGES.values():
        return cleaned
    if cleaned in {"english", "en-us", "en-gb"}:
        return "en"
    if cleaned in {"vietnamese", "viet", "tiếng việt", "tieng viet", "vi-vn"}:
        return "vi"
    return None
