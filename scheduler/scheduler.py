"""Daily scheduler for Software Engineering Radar digests."""

from __future__ import annotations

import logging
from datetime import time, timezone

from telegram.ext import Application, ContextTypes

from config.settings import normalize_language
from models.dev_content import DevContent
from services.aggregator_service import AggregatorService
from services.ranking_service import RankingService
from services.summarizer_service import SummarizerService

logger = logging.getLogger(__name__)


class DailyReportScheduler:
    """Scheduler that posts daily top developer content reports."""

    def __init__(
        self,
        application: Application,
        aggregator_service: AggregatorService,
        ranking_service: RankingService,
        summarizer_service: SummarizerService,
        chat_id: str,
        feeds: list[str],
        schedule_command: str,
        language: str,
        top_n: int,
        blog_max_items: int,
        hn_max_items: int,
        github_max_items: int,
        github_language: str,
        schedule_time_utc: str,
    ) -> None:
        self.application = application
        self.aggregator_service = aggregator_service
        self.ranking_service = ranking_service
        self.summarizer_service = summarizer_service
        self.chat_id = chat_id
        self.feeds = feeds
        self.schedule_command = schedule_command
        self.language = normalize_language(language) or "en"
        self.top_n = top_n
        self.blog_max_items = blog_max_items
        self.hn_max_items = hn_max_items
        self.github_max_items = github_max_items
        self.github_language = github_language
        self.schedule_time_utc = schedule_time_utc

    def start(self) -> None:
        if self.application.job_queue is None:
            logger.warning("JobQueue is unavailable; scheduler disabled")
            return
        hour, minute = self._parse_time(self.schedule_time_utc)
        self.application.job_queue.run_daily(
            callback=self._send_daily_report,
            time=time(hour=hour, minute=minute),
            name="daily_software_radar",
        )
        logger.info("Daily scheduler registered for %02d:%02d UTC", hour, minute)

    @staticmethod
    def _parse_time(raw: str) -> tuple[int, int]:
        try:
            hour_str, minute_str = raw.split(":", maxsplit=1)
            hour, minute = int(hour_str), int(minute_str)
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError("time out of range")
            return hour, minute
        except Exception:
            logger.warning("Invalid SCHEDULE_TIME_UTC=%s. Falling back to 08:00", raw)
            return 8, 0

    async def _send_daily_report(self, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            items = await self._fetch_by_mode(self.schedule_command)
            strategy = "popularity" if self.schedule_command == "repos" else "hybrid"
            top_items = await self.ranking_service.rank(items, strategy=strategy, top_n=self.top_n)
            if not top_items:
                await context.bot.send_message(chat_id=self.chat_id, text="No content found for daily digest.")
                return

            await context.bot.send_message(chat_id=self.chat_id, text="🔥 Software Engineering Radar")
            for idx, item in enumerate(top_items, start=1):
                await context.bot.send_message(
                    chat_id=self.chat_id,
                    text=await self._render_item(idx, item),
                )
        except Exception:
            logger.exception("Daily report failed")

    async def _fetch_by_mode(self, mode: str) -> list[DevContent]:
        if mode == "devnews":
            return await self.aggregator_service.fetch_devnews(self.feeds, max_items=self.blog_max_items)
        if mode == "repos":
            return await self.aggregator_service.fetch_repos(
                max_items=self.github_max_items,
                language=self.github_language,
            )
        return await self.aggregator_service.fetch_trending(
            feeds=self.feeds,
            blog_max_items=self.blog_max_items,
            hn_max_items=self.hn_max_items,
            github_max_items=self.github_max_items,
            github_language=self.github_language,
        )

    async def _render_item(self, idx: int, item: DevContent) -> str:
        summary = await self.summarizer_service.summarize(item, language=self.language)
        published = item.published_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        section = self._section_title(item)
        return (
            f"{idx}. {section}\n"
            f"Title: {item.title}\n"
            f"{summary}\n"
            f"Published: {published}\n"
            f"URL: {item.url}"
        )

    @staticmethod
    def _section_title(item: DevContent) -> str:
        if item.source == "github":
            return "GitHub Trending Repo"
        if item.source == "hackernews":
            return "Hacker News Discussion"
        return "Architecture Article"
