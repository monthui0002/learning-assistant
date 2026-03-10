"""Unified data model for developer-focused content."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


@dataclass(slots=True)
class DevContent:
    """Normalized content item collected from external developer sources."""

    title: str
    url: str
    source: str
    summary: str = ""
    score: float = 0.0
    tags: list[str] = field(default_factory=list)
    popularity: float = 0.0
    relevance: float = 0.0
    published_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    meta: dict[str, str | int | float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["published_at"] = self.published_at.isoformat()
        return payload

    @classmethod
    def from_dict(cls, data: dict) -> "DevContent":
        payload = dict(data)
        payload["published_at"] = datetime.fromisoformat(payload["published_at"])
        return cls(**payload)
