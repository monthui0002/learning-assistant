"""Telegram command handlers for the Daily Knowledge Bot."""

from __future__ import annotations

import logging
import secrets
from datetime import timezone

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from config.settings import SUPPORTED_LANGUAGES, normalize_language
from models.dev_content import DevContent
from services.aggregator_service import AggregatorService
from services.ranking_service import RankingService
from services.summarizer_service import SummarizerService

logger = logging.getLogger(__name__)

MODE_CALLBACK_PREFIX = "mode:"
LANG_CALLBACK_PREFIX = "lang:"
DETAIL_CALLBACK_PREFIX = "detail:"


class BotCommands:
    """Collection of command and callback handlers."""

    def __init__(
        self,
        aggregator_service: AggregatorService,
        ranking_service: RankingService,
        summarizer_service: SummarizerService,
        feeds: list[str],
        default_top_n: int,
        default_language: str,
        blog_max_items: int,
        hn_max_items: int,
        github_max_items: int,
        github_language: str,
    ) -> None:
        self.aggregator_service = aggregator_service
        self.ranking_service = ranking_service
        self.summarizer_service = summarizer_service
        self.feeds = feeds
        self.default_top_n = default_top_n
        self.default_language = normalize_language(default_language) or "en"
        self.blog_max_items = blog_max_items
        self.hn_max_items = hn_max_items
        self.github_max_items = github_max_items
        self.github_language = github_language

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        text = (
            "Daily Knowledge Bot for Software Engineers\n\n"
            "Commands:\n"
            "/trending [top_n] [language] - all sources\n"
            "/devnews [top_n] [language] - engineering blogs/newsletters\n"
            "/repos [top_n] [language] - GitHub trending repos\n"
            "/learn [topic] [top_n] [language] - learning digest and study questions\n"
            "/menu - interactive mode"
        )
        await update.effective_message.reply_text(text)

    async def menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        keyboard = [
            [
                InlineKeyboardButton("🔥 Trending", callback_data=f"{MODE_CALLBACK_PREFIX}trending"),
                InlineKeyboardButton("📰 Dev News", callback_data=f"{MODE_CALLBACK_PREFIX}devnews"),
            ],
            [
                InlineKeyboardButton("📦 Repos", callback_data=f"{MODE_CALLBACK_PREFIX}repos"),
                InlineKeyboardButton("🎓 Learn", callback_data=f"{MODE_CALLBACK_PREFIX}learn"),
            ],
        ]
        await update.effective_message.reply_text(
            "Choose digest type:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    async def trending(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        top_n, language = self._parse_common_args(context.args)
        await self._send_digest(update, context, mode="trending", top_n=top_n, language=language)

    async def devnews(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        top_n, language = self._parse_common_args(context.args)
        await self._send_digest(update, context, mode="devnews", top_n=top_n, language=language)

    async def repos(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        top_n, language = self._parse_common_args(context.args)
        await self._send_digest(update, context, mode="repos", top_n=top_n, language=language)

    async def learn(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        topic, top_n, language = self._parse_learn_args(context.args)
        await self._send_learning_digest(update, context, top_n=top_n, language=language, topic=topic)

    async def callback_router(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        if query is None:
            return

        await query.answer()
        data = query.data or ""

        if data.startswith(DETAIL_CALLBACK_PREFIX):
            token = data.replace(DETAIL_CALLBACK_PREFIX, "", 1)
            detail_items = context.user_data.get("detail_items", {})
            payload = detail_items.get(token)
            if not payload:
                await query.edit_message_text("Detail expired. Please request a fresh digest.")
                return
            item = DevContent.from_dict(payload["item"])
            language = payload.get("language", self.default_language)
            detail_text = await self.summarizer_service.detail(item, language=language)
            detail_text = self._truncate_for_telegram(f"{detail_text}\nURL: {item.url}")
            await query.edit_message_text(detail_text)
            return

        if data.startswith(MODE_CALLBACK_PREFIX):
            mode = data.replace(MODE_CALLBACK_PREFIX, "", 1)
            context.user_data["digest_mode"] = mode
            keyboard = [
                [InlineKeyboardButton(label, callback_data=f"{LANG_CALLBACK_PREFIX}{code}")]
                for label, code in SUPPORTED_LANGUAGES.items()
            ]
            await query.edit_message_text(
                text=f"Mode: {mode}\nChoose language:",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
            return

        if data.startswith(LANG_CALLBACK_PREFIX):
            mode = context.user_data.get("digest_mode", "trending")
            language = normalize_language(data.replace(LANG_CALLBACK_PREFIX, "", 1)) or self.default_language
            await query.edit_message_text(f"Preparing {mode} digest ({language})...")
            if mode == "learn":
                await self._send_learning_digest(update, context, top_n=self.default_top_n, language=language, topic="")
                return
            await self._send_digest(update, context, mode=mode, top_n=self.default_top_n, language=language)

    def _parse_common_args(self, args: list[str]) -> tuple[int, str]:
        top_n = self.default_top_n
        language = self.default_language
        if not args:
            return top_n, language

        try:
            top_n = max(1, int(args[0]))
            if len(args) > 1:
                language = normalize_language(args[1]) or language
        except ValueError:
            language = normalize_language(args[0]) or language

        return top_n, language

    def _parse_learn_args(self, args: list[str]) -> tuple[str, int, str]:
        top_n = self.default_top_n
        language = self.default_language
        remaining = list(args)

        if remaining:
            normalized = normalize_language(remaining[-1])
            if normalized:
                language = normalized
                remaining = remaining[:-1]

        if remaining:
            try:
                top_n = max(1, int(remaining[-1]))
                remaining = remaining[:-1]
            except ValueError:
                pass

        if remaining:
            try:
                top_n = max(1, int(remaining[0]))
                remaining = remaining[1:]
            except ValueError:
                pass

        topic = " ".join(remaining).strip()
        return topic, top_n, language

    async def _send_digest(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
        mode: str,
        top_n: int,
        language: str,
    ) -> None:
        message = update.effective_message
        if message is None:
            return

        try:
            items = await self._fetch_by_mode(mode)
            ranking_strategy = "popularity" if mode == "repos" else "hybrid"
            top_items = await self.ranking_service.rank(items=items, strategy=ranking_strategy, top_n=top_n)
        except Exception as exc:
            logger.exception("Digest generation failed")
            await message.reply_text(f"Failed to build digest: {exc}")
            return

        if not top_items:
            await message.reply_text("No content found right now. Try again later.")
            return

        await message.reply_text("🔥 Software Engineering Radar")
        detail_items = context.user_data.setdefault("detail_items", {})
        if len(detail_items) > 200:
            detail_items.clear()
        for idx, item in enumerate(top_items, start=1):
            summary = await self.summarizer_service.summarize(item, language=language)
            published = item.published_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            text = (
                f"{idx}. {self._section_title(item)}\n"
                f"Title: {item.title}\n"
                f"{summary}\n"
                f"Score: {item.score:.3f}\n"
                f"Published: {published}\n"
                f"URL: {item.url}"
            )
            token = self._make_detail_token(detail_items)
            detail_items[token] = {"item": item.to_dict(), "language": language}
            keyboard = InlineKeyboardMarkup(
                [[InlineKeyboardButton("Details", callback_data=f"{DETAIL_CALLBACK_PREFIX}{token}")]]
            )
            await message.reply_text(text, reply_markup=keyboard)

    async def _send_learning_digest(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
        top_n: int,
        language: str,
        topic: str,
    ) -> None:
        message = update.effective_message
        if message is None:
            return

        try:
            items = await self.aggregator_service.fetch_trending(
                feeds=self.feeds,
                blog_max_items=self.blog_max_items,
                hn_max_items=self.hn_max_items,
                github_max_items=self.github_max_items,
                github_language=self.github_language,
            )
            if topic:
                needle = topic.lower()
                items = [
                    item
                    for item in items
                    if needle in f"{item.title} {item.summary} {' '.join(item.tags)}".lower()
                ]
            ranking_strategy = "relevance" if topic else "hybrid"
            top_items = await self.ranking_service.rank(items=items, strategy=ranking_strategy, top_n=top_n)
        except Exception as exc:
            logger.exception("Learning digest generation failed")
            await message.reply_text(f"Failed to build learning digest: {exc}")
            return

        if not top_items:
            if topic:
                await message.reply_text(f"No learning items found for '{topic}'. Try a different topic.")
            else:
                await message.reply_text("No learning items found right now. Try again later.")
            return

        title = "🎓 Learning Digest"
        if topic:
            title = f"{title} — {topic}"
        await message.reply_text(title)
        if not topic:
            await message.reply_text("Tip: use /learn <topic> [top_n] [language] to focus the digest.")

        detail_items = context.user_data.setdefault("detail_items", {})
        if len(detail_items) > 200:
            detail_items.clear()

        for idx, item in enumerate(top_items, start=1):
            summary = await self.summarizer_service.summarize(item, language=language)
            questions = await self.summarizer_service.study_questions(item, language=language)
            published = item.published_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            text = (
                f"{idx}. {self._section_title(item)}\n"
                f"Title: {item.title}\n"
                f"{summary}\n"
                f"{questions}\n"
                f"Published: {published}\n"
                f"URL: {item.url}"
            )
            token = self._make_detail_token(detail_items)
            detail_items[token] = {"item": item.to_dict(), "language": language}
            keyboard = InlineKeyboardMarkup(
                [[InlineKeyboardButton("Details", callback_data=f"{DETAIL_CALLBACK_PREFIX}{token}")]]
            )
            await message.reply_text(self._truncate_for_telegram(text), reply_markup=keyboard)

    async def _fetch_by_mode(self, mode: str) -> list[DevContent]:
        if mode == "devnews":
            return await self.aggregator_service.fetch_devnews(
                feeds=self.feeds,
                max_items=self.blog_max_items,
            )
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

    @staticmethod
    def _section_title(item: DevContent) -> str:
        if item.source == "github":
            return "GitHub Trending Repo"
        if item.source == "hackernews":
            return "Hacker News Discussion"
        return "Architecture Article"

    async def error_handler(self, update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logger.exception("Unhandled Telegram error", exc_info=context.error)

    @staticmethod
    def _make_detail_token(detail_items: dict) -> str:
        while True:
            token = secrets.token_urlsafe(8)
            if token not in detail_items:
                return token

    @staticmethod
    def _truncate_for_telegram(text: str, limit: int = 3800) -> str:
        if len(text) <= limit:
            return text
        return text[: limit - 3].rstrip() + "..."
