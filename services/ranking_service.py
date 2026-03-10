"""Ranking strategies for normalized developer content."""

from __future__ import annotations

from datetime import datetime, timezone

from models.dev_content import DevContent

RELEVANCE_KEYWORDS = {
    "architecture",
    "distributed",
    "scalability",
    "microservices",
    "platform",
    "devops",
    "kubernetes",
    "database",
    "api",
    "latency",
    "observability",
    "security",
    "llm",
    "ai",
    "agent",
    "data",
    "analytics",
    "backend",
    "cloud",
}


class RankingService:
    """Applies ranking methods and returns top items."""

    async def rank(self, items: list[DevContent], strategy: str = "hybrid", top_n: int = 8) -> list[DevContent]:
        """Rank content by selected strategy and return top_n items."""
        if not items:
            return []

        strategy = strategy.lower().strip()
        if strategy == "latest":
            ranked = sorted(items, key=lambda x: x.published_at, reverse=True)
        elif strategy == "popularity":
            ranked = self._rank_by_popularity(items)
        elif strategy in {"relevance", "impact"}:
            ranked = self._rank_by_relevance(items)
        elif strategy == "hybrid":
            ranked = self._rank_hybrid(items)
        else:
            raise ValueError(f"Unsupported ranking strategy: {strategy}")

        return ranked[: max(1, top_n)]

    def _rank_by_popularity(self, items: list[DevContent]) -> list[DevContent]:
        max_pop = max(item.popularity for item in items) or 1.0
        for item in items:
            item.score = round(min(item.popularity / max_pop, 1.0), 4)
        return sorted(items, key=lambda x: x.score, reverse=True)

    def _rank_by_relevance(self, items: list[DevContent]) -> list[DevContent]:
        for item in items:
            item.relevance = self._relevance_score(item)
            item.score = round(item.relevance, 4)
        return sorted(items, key=lambda x: x.score, reverse=True)

    def _rank_hybrid(self, items: list[DevContent]) -> list[DevContent]:
        max_pop = max(item.popularity for item in items) or 1.0
        now = datetime.now(timezone.utc)
        for item in items:
            age_hours = max((now - item.published_at).total_seconds() / 3600.0, 0.0)
            popularity_score = min(item.popularity / max_pop, 1.0)
            recency_score = max(1.0 - (age_hours / 72.0), 0.0)
            relevance_score = self._relevance_score(item)
            item.relevance = relevance_score
            item.score = round(
                (0.4 * popularity_score) + (0.3 * recency_score) + (0.3 * relevance_score),
                4,
            )
        return sorted(items, key=lambda x: x.score, reverse=True)

    @staticmethod
    def _relevance_score(item: DevContent) -> float:
        text = f"{item.title} {item.summary} {' '.join(item.tags)}".lower()
        hits = sum(1 for keyword in RELEVANCE_KEYWORDS if keyword in text)
        return min(hits / 6.0, 1.0)
