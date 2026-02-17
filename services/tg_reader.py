"""
Telethon-based Telegram channel reader.
Runs as a user client alongside the aiogram bot.

If TELEGRAM_API_ID / TELEGRAM_API_HASH are not set, this module is a no-op
so the bot can work without Telegram user credentials.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone, timedelta
from typing import Callable, Awaitable, Optional

from loguru import logger

from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_CHANNELS
from services.news_fetcher import Article

# Callback type: receives a new Article
NewArticleCallback = Callable[[Article], Awaitable[None]]


class TelegramChannelReader:
    """
    Reads messages from public Telegram channels as a user client.
    Requires TELEGRAM_API_ID, TELEGRAM_API_HASH and TELEGRAM_CHANNELS to be set.
    """

    def __init__(self, on_new_article: Optional[NewArticleCallback] = None) -> None:
        self._on_new_article = on_new_article
        self._client = None
        self._enabled = bool(TELEGRAM_API_ID and TELEGRAM_API_HASH and TELEGRAM_CHANNELS)

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def start(self) -> None:
        if not self._enabled:
            logger.info("Telegram channel reader disabled (credentials not set)")
            return

        from telethon import TelegramClient, events  # type: ignore

        self._client = TelegramClient(
            "data/tg_session",
            TELEGRAM_API_ID,
            TELEGRAM_API_HASH,
        )

        @self._client.on(events.NewMessage(chats=TELEGRAM_CHANNELS))
        async def _on_message(event):  # type: ignore
            msg = event.message
            if not msg.text:
                return
            try:
                chat_title = (await event.get_chat()).title or event.chat_id
            except Exception:
                chat_title = str(event.chat_id)

            article = Article(
                title=msg.text[:120].replace("\n", " "),
                url=f"https://t.me/{str(event.chat_id).lstrip('-100')}/{msg.id}",
                source=f"Telegram: {chat_title}",
                published=msg.date.replace(tzinfo=timezone.utc) if msg.date else None,
                body=msg.text[:2000],
                topic="telegram",
            )
            logger.debug("New Telegram article from {}: {}", chat_title, article.title[:60])
            if self._on_new_article:
                await self._on_new_article(article)

        await self._client.start()
        logger.info("Telegram channel reader started, monitoring: {}", TELEGRAM_CHANNELS)

    async def fetch_recent(self, hours_back: int = 24) -> list[Article]:
        """Fetch historical messages from channels (for digest building)."""
        if not self._enabled or self._client is None:
            return []

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        articles: list[Article] = []

        for channel in TELEGRAM_CHANNELS:
            try:
                entity = await self._client.get_entity(channel)
                async for msg in self._client.iter_messages(entity, limit=50):
                    if msg.date and msg.date.replace(tzinfo=timezone.utc) < cutoff:
                        break
                    if not msg.text:
                        continue
                    articles.append(Article(
                        title=msg.text[:120].replace("\n", " "),
                        url=f"https://t.me/{channel.lstrip('@')}/{msg.id}",
                        source=f"Telegram: {channel}",
                        published=msg.date.replace(tzinfo=timezone.utc) if msg.date else None,
                        body=msg.text[:2000],
                        topic="telegram",
                    ))
            except Exception as exc:
                logger.error("Error fetching from {}: {}", channel, exc)

        logger.info("Fetched {} messages from Telegram channels", len(articles))
        return articles

    async def stop(self) -> None:
        if self._client:
            await self._client.disconnect()
            logger.info("Telegram channel reader stopped")


# Global singleton — initialized in main.py
tg_reader: TelegramChannelReader = TelegramChannelReader()
