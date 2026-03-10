# Daily Knowledge Bot for Software Engineers

Telegram bot that collects high-quality engineering content from multiple sources, ranks it, summarizes it with OpenAI, and sends digest updates.

## Features

- Multi-source content ingestion:
  - Engineering blog/newsletter RSS feeds
  - Hacker News top stories
  - GitHub Trending repositories
- Unified content model (`DevContent`)
- Hybrid ranking (`0.4 popularity + 0.3 recency + 0.3 relevance`)
- LLM summaries with practical takeaway for engineers
- Telegram commands:
  - `/trending`
  - `/devnews`
  - `/repos`
  - `/menu`
- Optional scheduled daily digest
- Redis cache with in-memory fallback
- Async/non-blocking services

## Architecture

```text
project-root/
  bot/
    commands.py
    telegram_bot.py
  services/
    blog_service.py
    hn_service.py
    github_service.py
    aggregator_service.py
    ranking_service.py
    summarizer_service.py
    cache_service.py
  models/
    dev_content.py
  scheduler/
    scheduler.py
  config/
    settings.py
  main.py
  requirements.txt
  .env.example
```

## Installation

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Environment Variables

Required:

- `TELEGRAM_BOT_TOKEN`
- `OPENAI_API_KEY` (optional if you accept fallback summaries only)

Optional:

- `OPENAI_MODEL` (default: `gpt-4o-mini`)
- `DEFAULT_TOP_N` (default: `8`)
- `DEFAULT_LANGUAGE` (`en` or `vi`)
- `HN_MAX_ITEMS` (default: `20`)
- `BLOG_MAX_ITEMS` (default: `30`)
- `GITHUB_MAX_ITEMS` (default: `20`)
- `GITHUB_TRENDING_LANGUAGE` (empty means all languages)
- `ENGINEERING_FEEDS` (comma-separated RSS URLs)
- `CACHE_TTL_SECONDS` (default: `1800`)
- `REDIS_URL`
- `ENABLE_SCHEDULER` (`true` / `false`)
- `TELEGRAM_DAILY_CHAT_ID`
- `SCHEDULE_TIME_UTC` (default: `08:00`)
- `SCHEDULE_COMMAND` (`trending`, `devnews`, `repos`)
- `SCHEDULE_LANGUAGE` (`en` or `vi`)
- `LOG_LEVEL`

## Run

```bash
python main.py
```

## Command Examples

```text
/trending
/trending 10 vi
/devnews 8 en
/repos 12
/menu
```

## Daily Scheduler Output

```text
🔥 Software Engineering Radar

1. Architecture Article
   Title: ...
   Summary: ...
   Takeaway: ...

2. GitHub Trending Repo
   Title: owner/repo
   Summary: ...
   Takeaway: ...

3. Hacker News Discussion
   Title: ...
   Summary: ...
   Takeaway: ...
```
