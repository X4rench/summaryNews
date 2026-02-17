"""
News fetcher: pulls articles from The Guardian API and Google News RSS feeds.
Returns a unified list of Article dicts.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional

import aiohttp
import feedparser
from loguru import logger

from config import GUARDIAN_API_KEY

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Article:
    title: str
    url: str
    source: str
    published: Optional[datetime]
    body: str = ""          # full text if available, else snippet
    topic: str = ""         # matched topic keyword

    def __hash__(self) -> int:
        return hash(self.url)


# ---------------------------------------------------------------------------
# Topic → search keyword mapping (RU label → EN query for APIs)
# ---------------------------------------------------------------------------

TOPIC_QUERIES: dict[str, str] = {
    "технологии":       "technology",
    "наука":            "science",
    "спорт":            "sport",
    "политика":         "politics",
    "бизнес":           "business",
    "здоровье":         "health",
    "игры":             "gaming",
    "кино":             "cinema movies",
    "музыка":           "music",
    "путешествия":      "travel",
    "криптовалюта":     "cryptocurrency bitcoin",
    "ии":               "artificial intelligence AI",
    "экология":         "environment climate",
    "экономика":        "economy finance",
    "космос":           "space NASA",
}

# All available topics for the onboarding quiz
ALL_TOPICS: list[str] = list(TOPIC_QUERIES.keys())

# ---------------------------------------------------------------------------
# The Guardian API
# ---------------------------------------------------------------------------

GUARDIAN_BASE = "https://content.guardianapis.com/search"
GUARDIAN_SHOW_FIELDS = "bodyText,trailText,headline"

async def _fetch_guardian(
    session: aiohttp.ClientSession,
    query: str,
    topic_label: str,
    from_date: str,
    page_size: int = 5,
) -> list[Article]:
    if not GUARDIAN_API_KEY:
        return []

    params = {
        "q": query,
        "from-date": from_date,
        "order-by": "newest",
        "page-size": page_size,
        "show-fields": GUARDIAN_SHOW_FIELDS,
        "api-key": GUARDIAN_API_KEY,
    }
    try:
        async with session.get(GUARDIAN_BASE, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                logger.warning("Guardian API returned {} for query '{}'", resp.status, query)
                return []
            data = await resp.json()
    except Exception as exc:
        logger.error("Guardian fetch error for '{}': {}", query, exc)
        return []

    articles: list[Article] = []
    for item in data.get("response", {}).get("results", []):
        fields = item.get("fields", {})
        body = fields.get("bodyText", "") or fields.get("trailText", "")
        pub_raw = item.get("webPublicationDate")
        pub = None
        if pub_raw:
            try:
                pub = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
            except ValueError:
                pass
        articles.append(Article(
            title=fields.get("headline", item.get("webTitle", "")),
            url=item.get("webUrl", ""),
            source="The Guardian",
            published=pub,
            body=body[:2000],
            topic=topic_label,
        ))
    return articles


# ---------------------------------------------------------------------------
# Google News RSS feed
# ---------------------------------------------------------------------------

def _parse_rss_date(date_str: str | None) -> Optional[datetime]:
    if not date_str:
        return None
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(date_str).astimezone(timezone.utc)
    except Exception:
        return None


async def _fetch_rss(
    session: aiohttp.ClientSession,
    query: str,
    topic_label: str,
    max_items: int = 5,
) -> list[Article]:
    url = f"https://news.google.com/rss/search?q={aiohttp.helpers.quote(query)}&hl=en-US&gl=US&ceid=US:en"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            raw = await resp.text()
    except Exception as exc:
        logger.error("RSS fetch error for '{}': {}", query, exc)
        return []

    feed = feedparser.parse(raw)
    articles: list[Article] = []
    for entry in feed.entries[:max_items]:
        articles.append(Article(
            title=entry.get("title", ""),
            url=entry.get("link", ""),
            source="Google News",
            published=_parse_rss_date(entry.get("published")),
            body=entry.get("summary", "")[:1000],
            topic=topic_label,
        ))
    return articles


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def fetch_news_for_topics(
    topics: list[str],
    hours_back: int = 24,
) -> list[Article]:
    """
    Fetch articles for a list of topic labels (in Russian).
    Uses Guardian + RSS in parallel. Deduplicates by URL.
    """
    if not topics:
        return []

    from_date = (datetime.now(timezone.utc) - timedelta(hours=hours_back)).strftime("%Y-%m-%d")
    sem = asyncio.Semaphore(5)

    async def guarded(coro):
        async with sem:
            return await coro

    async with aiohttp.ClientSession() as session:
        tasks = []
        for topic in topics:
            query = TOPIC_QUERIES.get(topic, topic)
            tasks.append(guarded(_fetch_guardian(session, query, topic, from_date)))
            tasks.append(guarded(_fetch_rss(session, query, topic)))

        results = await asyncio.gather(*tasks, return_exceptions=True)

    seen_urls: set[str] = set()
    articles: list[Article] = []
    for batch in results:
        if isinstance(batch, Exception):
            logger.error("Fetch error: {}", batch)
            continue
        for art in batch:
            if art.url and art.url not in seen_urls:
                seen_urls.add(art.url)
                articles.append(art)

    logger.info("Fetched {} unique articles for topics: {}", len(articles), topics)
    return articles
