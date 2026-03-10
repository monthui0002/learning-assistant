"""Async service for Hacker News top stories."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import httpx

from models.dev_content import DevContent
from services.cache_service import CacheBackend, dumps_json, loads_json

HN_BASE = "https://hacker-news.firebaseio.com/v0"


class HNService:
    """Fetches and normalizes top engineering discussions from HN."""

    def __init__(self, cache: CacheBackend, cache_ttl_seconds: int = 900) -> None:
        self.cache = cache
        self.cache_ttl_seconds = cache_ttl_seconds

    async def fetch_top_stories(self, max_items: int = 20) -> list[DevContent]:
        cache_key = f"hn:top:{max_items}"
        cached = await asyncio.to_thread(self.cache.get, cache_key)
        if cached:
            payload = loads_json(cached)
            return [DevContent.from_dict(item) for item in payload]

        async with httpx.AsyncClient(timeout=15) as client:
            ids_resp = await client.get(f"{HN_BASE}/topstories.json")
            ids_resp.raise_for_status()
            top_ids = ids_resp.json()[: max(1, max_items)]

            tasks = [self._fetch_item(client, story_id) for story_id in top_ids]
            raw_items = await asyncio.gather(*tasks, return_exceptions=True)

        items: list[DevContent] = []
        for raw in raw_items:
            if isinstance(raw, Exception) or raw is None:
                continue
            if raw.get("type") != "story":
                continue
            ts = int(raw.get("time", 0) or 0)
            published_at = datetime.fromtimestamp(ts, tz=timezone.utc) if ts else datetime.now(timezone.utc)
            items.append(
                DevContent(
                    title=(raw.get("title") or "Untitled").strip(),
                    url=(raw.get("url") or f"https://news.ycombinator.com/item?id={raw.get('id')}").strip(),
                    source="hackernews",
                    summary=(raw.get("text") or "").strip(),
                    tags=["community", "discussion", "engineering"],
                    popularity=float(raw.get("score", 0) or 0),
                    published_at=published_at,
                    meta={
                        "comments": int(raw.get("descendants", 0) or 0),
                        "author": raw.get("by", ""),
                    },
                )
            )

        await asyncio.to_thread(
            self.cache.set,
            cache_key,
            dumps_json([item.to_dict() for item in items]),
            self.cache_ttl_seconds,
        )
        return items

    @staticmethod
    async def _fetch_item(client: httpx.AsyncClient, story_id: int) -> dict | None:
        resp = await client.get(f"{HN_BASE}/item/{story_id}.json")
        resp.raise_for_status()
        return resp.json()
