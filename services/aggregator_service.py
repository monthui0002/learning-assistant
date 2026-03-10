"""Aggregation service for multi-source developer content."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

from models.dev_content import DevContent
from services.blog_service import BlogService
from services.github_service import GitHubService
from services.hn_service import HNService


class AggregatorService:
    """Combines multiple content sources into a unified stream."""

    def __init__(self, blog_service: BlogService, hn_service: HNService, github_service: GitHubService) -> None:
        self.blog_service = blog_service
        self.hn_service = hn_service
        self.github_service = github_service

    async def fetch_trending(
        self,
        feeds: list[str],
        blog_max_items: int,
        hn_max_items: int,
        github_max_items: int,
        github_language: str = "",
    ) -> list[DevContent]:
        blogs_task = self.blog_service.fetch(feeds=feeds, max_items=blog_max_items)
        hn_task = self.hn_service.fetch_top_stories(max_items=hn_max_items)
        github_task = self.github_service.fetch_trending(max_items=github_max_items, language=github_language)

        blogs, hn_items, repos = await asyncio.gather(blogs_task, hn_task, github_task)
        return self._dedupe_and_sort([*blogs, *hn_items, *repos])

    async def fetch_devnews(self, feeds: list[str], max_items: int) -> list[DevContent]:
        items = await self.blog_service.fetch(feeds=feeds, max_items=max_items)
        return self._dedupe_and_sort(items)

    async def fetch_repos(self, max_items: int, language: str = "") -> list[DevContent]:
        items = await self.github_service.fetch_trending(max_items=max_items, language=language)
        return self._dedupe_and_sort(items)

    async def fetch_discussions(self, max_items: int) -> list[DevContent]:
        items = await self.hn_service.fetch_top_stories(max_items=max_items)
        return self._dedupe_and_sort(items)

    @staticmethod
    def _dedupe_and_sort(items: Iterable[DevContent]) -> list[DevContent]:
        seen: set[str] = set()
        output: list[DevContent] = []
        for item in items:
            key = item.url.strip().lower()
            if not key or key in seen:
                continue
            seen.add(key)
            output.append(item)
        return sorted(output, key=lambda x: x.published_at, reverse=True)
