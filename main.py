"""Main entrypoint for the Daily Knowledge Telegram bot."""

from __future__ import annotations

import logging

from bot.commands import BotCommands
from bot.telegram_bot import build_application
from config.settings import Settings, normalize_language
from scheduler.scheduler import DailyReportScheduler
from services.aggregator_service import AggregatorService
from services.blog_service import BlogService
from services.cache_service import make_cache
from services.github_service import GitHubService
from services.hn_service import HNService
from services.ranking_service import RankingService
from services.summarizer_service import SummarizerService


def configure_logging(level: str) -> None:
    """Configure global logging format and level."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def main() -> None:
    """Application bootstrap."""
    settings = Settings()
    configure_logging(settings.log_level)

    if not settings.has_telegram:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN environment variable")

    cache = make_cache(settings.redis_url)
    blog_service = BlogService(cache=cache, cache_ttl_seconds=settings.cache_ttl_seconds)
    hn_service = HNService(cache=cache, cache_ttl_seconds=settings.cache_ttl_seconds)
    github_service = GitHubService(cache=cache, cache_ttl_seconds=settings.cache_ttl_seconds)
    aggregator_service = AggregatorService(
        blog_service=blog_service,
        hn_service=hn_service,
        github_service=github_service,
    )
    ranking_service = RankingService()
    summarizer_service = SummarizerService(api_key=settings.openai_api_key, model=settings.openai_model)

    commands = BotCommands(
        aggregator_service=aggregator_service,
        ranking_service=ranking_service,
        summarizer_service=summarizer_service,
        feeds=settings.engineering_feeds,
        default_top_n=settings.default_top_n,
        default_language=normalize_language(settings.default_language) or "en",
        blog_max_items=settings.blog_max_items,
        hn_max_items=settings.hn_max_items,
        github_max_items=settings.github_max_items,
        github_language=settings.github_trending_language,
    )
    application = build_application(settings.telegram_bot_token, commands)

    if settings.enable_scheduler:
        if not settings.telegram_daily_chat_id:
            logging.getLogger(__name__).warning(
                "ENABLE_SCHEDULER=true but TELEGRAM_DAILY_CHAT_ID is missing; scheduler disabled"
            )
        else:
            scheduler = DailyReportScheduler(
                application=application,
                aggregator_service=aggregator_service,
                ranking_service=ranking_service,
                summarizer_service=summarizer_service,
                chat_id=settings.telegram_daily_chat_id,
                feeds=settings.engineering_feeds,
                schedule_command=settings.schedule_command,
                language=settings.schedule_language,
                top_n=settings.default_top_n,
                blog_max_items=settings.blog_max_items,
                hn_max_items=settings.hn_max_items,
                github_max_items=settings.github_max_items,
                github_language=settings.github_trending_language,
                schedule_time_utc=settings.schedule_time_utc,
            )
            scheduler.start()

    application.run_polling()


if __name__ == "__main__":
    main()
