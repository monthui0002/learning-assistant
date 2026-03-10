"""Async service for fetching engineering blog/newsletter RSS feeds."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import feedparser
import httpx

from models.dev_content import DevContent
from services.cache_service import CacheBackend, dumps_json, loads_json

logger = logging.getLogger(__name__)


class BlogService:
    """Collects and normalizes RSS feed entries from engineering sources."""

    def __init__(self, cache: CacheBackend, cache_ttl_seconds: int = 1800) -> None:
        self.cache = cache
        self.cache_ttl_seconds = cache_ttl_seconds

    async def fetch(self, feeds: list[str], max_items: int = 30) -> list[DevContent]:
        if not feeds:
            return []

        cache_key = f"blogs:{','.join(sorted(feeds))}:{max_items}"
        cached = await asyncio.to_thread(self.cache.get, cache_key)
        if cached:
            payload = loads_json(cached)
            return [DevContent.from_dict(item) for item in payload]

        async with httpx.AsyncClient(timeout=15) as client:
            tasks = [self._fetch_single_feed(client, feed_url) for feed_url in feeds]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        items: list[DevContent] = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning("RSS fetch failed: %s", result)
                continue
            items.extend(result)

        items = sorted(items, key=lambda x: x.published_at, reverse=True)[: max(1, max_items)]
        await asyncio.to_thread(
            self.cache.set,
            cache_key,
            dumps_json([item.to_dict() for item in items]),
            self.cache_ttl_seconds,
        )
        return items

    async def _fetch_single_feed(self, client: httpx.AsyncClient, feed_url: str) -> list[DevContent]:
        response = await client.get(feed_url, follow_redirects=True)
        response.raise_for_status()
        parsed = feedparser.parse(response.text)
        source_name = parsed.feed.get("title", feed_url)

        output: list[DevContent] = []
        for entry in parsed.entries:
            published_at = self._parse_entry_date(entry)
            summary = (entry.get("summary") or "").strip()
            output.append(
                DevContent(
                    title=(entry.get("title") or "Untitled").strip(),
                    url=(entry.get("link") or "").strip(),
                    source=f"blog:{source_name}",
                    summary=summary,
                    tags=["blog", "engineering"],
                    popularity=1.0,
                    published_at=published_at,
                )
            )
        return output

    @staticmethod
    def _parse_entry_date(entry: dict) -> datetime:
        parsed_time = entry.get("published_parsed") or entry.get("updated_parsed")
        if parsed_time:
            return datetime(*parsed_time[:6], tzinfo=timezone.utc)
        return datetime.now(timezone.utc)
