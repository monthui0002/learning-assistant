"""Async service for GitHub Trending repositories."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from models.dev_content import DevContent
from services.cache_service import CacheBackend, dumps_json, loads_json


class GitHubService:
    """Fetches and normalizes GitHub Trending repositories."""

    def __init__(self, cache: CacheBackend, cache_ttl_seconds: int = 1800) -> None:
        self.cache = cache
        self.cache_ttl_seconds = cache_ttl_seconds

    async def fetch_trending(self, max_items: int = 20, language: str = "") -> list[DevContent]:
        language_key = language.lower().strip()
        cache_key = f"github:trending:{language_key}:{max_items}"
        cached = await asyncio.to_thread(self.cache.get, cache_key)
        if cached:
            payload = loads_json(cached)
            return [DevContent.from_dict(item) for item in payload]

        query_suffix = f"?since=daily&spoken_language_code=en&l={language_key}" if language_key else "?since=daily"
        url = f"https://github.com/trending{query_suffix}"
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url, follow_redirects=True)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        rows = soup.select("article.Box-row")
        items: list[DevContent] = []
        for row in rows[: max(1, max_items)]:
            title_node = row.select_one("h2 a")
            if title_node is None:
                continue

            raw_name = " ".join(title_node.get_text(" ", strip=True).split())
            repo_name = raw_name.replace(" / ", "/").replace(" ", "")
            repo_url = f"https://github.com/{repo_name}"

            description_node = row.select_one("p")
            stars_today_node = row.select_one("span.d-inline-block.float-sm-right")
            stars_node = row.select_one("a[href$='/stargazers']")
            lang_node = row.select_one("span[itemprop='programmingLanguage']")
            topics = ["github", "repository", "open-source"]
            if lang_node:
                topics.append(lang_node.get_text(strip=True).lower())

            stars_today = self._parse_number(stars_today_node.get_text(" ", strip=True) if stars_today_node else "")
            stars_total = self._parse_number(stars_node.get_text(" ", strip=True) if stars_node else "")

            items.append(
                DevContent(
                    title=repo_name,
                    url=repo_url,
                    source="github",
                    summary=(description_node.get_text(" ", strip=True) if description_node else "").strip(),
                    tags=topics,
                    popularity=float(stars_today or stars_total),
                    published_at=datetime.now(timezone.utc),
                    meta={"stars_today": stars_today, "stars_total": stars_total},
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
    def _parse_number(raw: str) -> int:
        cleaned = raw.lower().replace(",", "").replace("stars today", "").strip()
        if not cleaned:
            return 0
        if cleaned.endswith("k"):
            return int(float(cleaned[:-1]) * 1000)
        try:
            return int(cleaned)
        except ValueError:
            return 0
