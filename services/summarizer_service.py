"""LLM summarizer service for developer content."""

from __future__ import annotations

import hashlib
import logging

from openai import AsyncOpenAI

from models.dev_content import DevContent
from services.cache_service import InMemoryCache

logger = logging.getLogger(__name__)


class SummarizerService:
    """Uses OpenAI API to create concise developer-oriented summaries and takeaways."""

    def __init__(self, api_key: str, model: str, cache_ttl_seconds: int = 300) -> None:
        self.client = AsyncOpenAI(api_key=api_key) if api_key else None
        self.model = model
        self._cache = InMemoryCache()
        self._cache_ttl_seconds = cache_ttl_seconds

    async def summarize(self, item: DevContent, language: str = "en") -> str:
        """Generate a short summary + key takeaway for software engineers."""
        cache_key = self._make_cache_key("summary", item, language)
        cached = self._cache.get(cache_key)
        if cached:
            return cached
        language_label = "Vietnamese" if language == "vi" else "English"
        if self.client is None:
            summary = self._fallback_summary(item, language=language)
            self._cache.set(cache_key, summary, self._cache_ttl_seconds)
            return summary

        prompt = (
            f"You are summarizing developer content. Write in {language_label}.\n"
            "Output exactly:\n"
            "Title: <short, clear title in the same language as the summary>\n"
            "Summary: <2-3 concise sentences>\n"
            "Takeaway: <1 practical key takeaway for software engineers>\n\n"
            f"Title: {item.title}\n"
            f"Source: {item.source}\n"
            f"URL: {item.url}\n"
            f"Description: {item.summary}"
        )

        try:
            response = await self.client.responses.create(
                model=self.model,
                input=prompt,
                temperature=0.2,
                max_output_tokens=180,
            )
            summary = response.output_text.strip()
            summary = summary or self._fallback_summary(item, language=language)
            self._cache.set(cache_key, summary, self._cache_ttl_seconds)
            return summary
        except Exception:
            logger.exception("OpenAI summarization failed for content: %s", item.title)
            summary = self._fallback_summary(item, language=language)
            self._cache.set(cache_key, summary, self._cache_ttl_seconds)
            return summary

    async def detail(self, item: DevContent, language: str = "en") -> str:
        """Generate a longer AI-assisted detail message for an item."""
        cache_key = self._make_cache_key("detail", item, language)
        cached = self._cache.get(cache_key)
        if cached:
            return cached

        language_label = "Vietnamese" if language == "vi" else "English"
        if self.client is None:
            detail = self._fallback_detail(item, language=language)
            self._cache.set(cache_key, detail, self._cache_ttl_seconds)
            return detail

    async def study_questions(self, item: DevContent, language: str = "en") -> str:
        """Generate short study questions to guide learning."""
        cache_key = self._make_cache_key("questions", item, language)
        cached = self._cache.get(cache_key)
        if cached:
            return cached

        language_label = "Vietnamese" if language == "vi" else "English"
        if self.client is None:
            questions = self._fallback_questions(item, language=language)
            self._cache.set(cache_key, questions, self._cache_ttl_seconds)
            return questions

        prompt = (
            f"You are creating study prompts for developers. Write in {language_label}.\n"
            "Output exactly:\n"
            "Questions:\n"
            "- <question 1>\n"
            "- <question 2>\n"
            "- <question 3>\n\n"
            f"Title: {item.title}\n"
            f"Source: {item.source}\n"
            f"URL: {item.url}\n"
            f"Description: {item.summary}"
        )

        try:
            response = await self.client.responses.create(
                model=self.model,
                input=prompt,
                temperature=0.2,
                max_output_tokens=160,
            )
            questions = response.output_text.strip()
            questions = questions or self._fallback_questions(item, language=language)
            self._cache.set(cache_key, questions, self._cache_ttl_seconds)
            return questions
        except Exception:
            logger.exception("OpenAI study question generation failed for content: %s", item.title)
            questions = self._fallback_questions(item, language=language)
            self._cache.set(cache_key, questions, self._cache_ttl_seconds)
            return questions

        prompt = (
            f"You are expanding developer content. Write in {language_label}.\n"
            "Output exactly:\n"
            "Title: <short, clear title in the same language as the summary>\n"
            "Summary: <2-3 concise sentences>\n"
            "Takeaway: <1 practical key takeaway for software engineers>\n"
            "Details:\n"
            "- <3-5 concrete bullet points with more detail or context>\n\n"
            f"Title: {item.title}\n"
            f"Source: {item.source}\n"
            f"URL: {item.url}\n"
            f"Description: {item.summary}"
        )

        try:
            response = await self.client.responses.create(
                model=self.model,
                input=prompt,
                temperature=0.2,
                max_output_tokens=280,
            )
            detail = response.output_text.strip()
            detail = detail or self._fallback_detail(item, language=language)
            self._cache.set(cache_key, detail, self._cache_ttl_seconds)
            return detail
        except Exception:
            logger.exception("OpenAI detail generation failed for content: %s", item.title)
            detail = self._fallback_detail(item, language=language)
            self._cache.set(cache_key, detail, self._cache_ttl_seconds)
            return detail

    @staticmethod
    def _fallback_summary(item: DevContent, language: str = "en") -> str:
        words = item.summary.split()
        snippet = " ".join(words[:50]).strip() or "No description available."
        if language == "vi":
            return (
                f"Title: {item.title}\n"
                f"Summary: {snippet}\n"
                "Takeaway: Đáng xem vì liên quan trực tiếp đến thực hành kỹ thuật phần mềm."
            )
        return (
            f"Title: {item.title}\n"
            f"Summary: {snippet}\n"
            "Takeaway: Useful for practical software engineering decisions and implementation."
        )

    @staticmethod
    def _fallback_detail(item: DevContent, language: str = "en") -> str:
        words = item.summary.split()
        snippet = " ".join(words[:80]).strip() or "No description available."
        if language == "vi":
            return (
                f"Title: {item.title}\n"
                f"Summary: {snippet}\n"
                "Takeaway: Đáng xem vì liên quan trực tiếp đến thực hành kỹ thuật phần mềm.\n"
                "Details:\n"
                "- Nội dung chính tập trung vào những điểm đáng chú ý cho kỹ sư phần mềm.\n"
                "- Nêu bối cảnh và lý do vì sao chủ đề này quan trọng.\n"
                "- Gợi ý hành động hoặc điều cần lưu ý khi áp dụng."
            )
        return (
            f"Title: {item.title}\n"
            f"Summary: {snippet}\n"
            "Takeaway: Useful for practical software engineering decisions and implementation.\n"
            "Details:\n"
            "- Highlights the core ideas and why they matter for software engineers.\n"
            "- Adds context on the problem space and constraints.\n"
            "- Suggests practical considerations for applying the ideas."
        )

    @staticmethod
    def _fallback_questions(item: DevContent, language: str = "en") -> str:
        if language == "vi":
            return (
                "Questions:\n"
                f"- Vấn đề kỹ thuật chính mà '{item.title}' giải quyết là gì?\n"
                "- Những trade-off quan trọng nhất là gì và vì sao?\n"
                "- Bạn sẽ áp dụng ý tưởng này vào hệ thống hiện tại như thế nào?"
            )
        return (
            "Questions:\n"
            f"- What core engineering problem does '{item.title}' address?\n"
            "- What are the most important trade-offs, and why?\n"
            "- How would you apply these ideas to a real system you maintain?"
        )

    @staticmethod
    def _make_cache_key(kind: str, item: DevContent, language: str) -> str:
        raw = f"{kind}|{language}|{item.title}|{item.summary}|{item.url}|{item.source}"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return f"summarizer:{kind}:{digest}"
